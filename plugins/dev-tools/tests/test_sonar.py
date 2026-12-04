"""sonar.py against a local stub SonarQube and a fake mvn: nothing leaves the machine, the token is never shown."""

import base64
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "skills" / "sonar" / "scripts" / "sonar.py"
sys.path.insert(0, str(HERE.parent / "hooks"))
import sonar_guard as guard  # noqa: E402

TOKEN = "squ_testtoken0123456789abcdef"
KEY = "com.example:shop-api"

POM = """<?xml version="1.0"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <parent><groupId>com.example</groupId><artifactId>parent</artifactId></parent>
  <artifactId>shop-api</artifactId>
</project>
"""

FAKE_MVN = """#!/bin/sh
printf '%s\\n' "$@" > "$PWD/mvn-args"
env | grep -c 'squ_testtoken' > "$PWD/mvn-env-has-token"
echo "[INFO] sending token $SONAR_TOKEN by mistake"
mkdir -p target/sonar
printf 'projectKey=com.example:shop-api\\nceTaskId=TASK1\\ndashboardUrl=http://x/dashboard\\n' > target/sonar/report-task.txt
exit "${FAKE_EXIT:-0}"
"""

ISSUES = [
    {"key": "i1", "rule": "java:S2259", "severity": "MAJOR", "type": "BUG", "line": 12,
     "component": f"{KEY}:src/main/java/A.java", "message": "A \"NullPointerException\" could be thrown"},
    {"key": "i2", "rule": "java:S2259", "severity": "MAJOR", "type": "BUG", "line": 40,
     "component": f"{KEY}:src/main/java/A.java", "message": "Same again\x1b[31m"},
    {"key": "i3", "rule": "java:S1192", "severity": "CRITICAL", "type": "CODE_SMELL", "line": 3,
     "component": f"{KEY}:src/main/java/B.java", "message": "Define a constant | pipe"},
]


class Stub(BaseHTTPRequestHandler):
    calls = []
    edition = "developer"
    token_ok = True

    def log_message(self, *args):
        pass

    def do_POST(self):
        Stub.calls.append(("POST", self.path))
        self.send_response(405)
        self.end_headers()

    def do_GET(self):
        url = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        Stub.calls.append(("GET", url.path, q, self.headers.get("Authorization", "")))
        expected = "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode()
        if self.headers.get("Authorization") != expected or not Stub.token_ok:
            if url.path not in ("/api/server/version", "/api/authentication/validate"):
                return self.reply(401, {"errors": [{"msg": "Unauthorized"}]})
        p = url.path
        if p == "/api/server/version":
            return self.reply(200, "10.6.0.1", text=True)
        if p == "/api/authentication/validate":
            return self.reply(200, {"valid": Stub.token_ok})
        if p == "/api/users/current":
            return self.reply(200, {"login": "dev"})
        if p == "/api/navigation/global":
            return self.reply(200, {"edition": Stub.edition})
        if p == "/api/components/show":
            return self.reply(200 if q.get("component") == KEY else 404, {"component": {"key": KEY}})
        if p == "/api/components/search":
            return self.reply(200, {"components": [{"key": KEY}]})
        if p == "/api/project_branches/list":
            return self.reply(200, {"branches": [{"name": "main", "isMain": True,
                                                  "status": {"qualityGateStatus": "ERROR"}}]})
        if p == "/api/qualitygates/project_status":
            return self.reply(200, {"projectStatus": {"status": "ERROR", "conditions": [
                {"status": "ERROR", "metricKey": "new_coverage", "comparator": "LT", "errorThreshold": "80",
                 "actualValue": "12.5"}, {"status": "OK", "metricKey": "new_bugs"}]}})
        if p == "/api/measures/component":
            return self.reply(200, {"component": {"measures": [{"metric": "coverage", "value": "41.0"},
                                                               {"metric": "new_coverage", "period": {"value": "12.5"}}]}})
        if p == "/api/issues/search":
            page = int(q.get("p", 1))
            chunk = ISSUES[:2] if page == 1 else ISSUES[2:]
            return self.reply(200, {"paging": {"total": 3}, "issues": chunk if q.get("ps") == "500" and page <= 2
                                    else [], "rules": [{"key": "java:S2259", "name": "Null pointers"},
                                                       {"key": "java:S1192", "name": "String literals"}],
                                    "components": []})
        if p == "/api/hotspots/search":
            return self.reply(200, {"paging": {"total": 1}, "hotspots": [
                {"component": f"{KEY}:src/main/java/C.java", "line": 7, "vulnerabilityProbability": "HIGH",
                 "securityCategory": "sql-injection", "message": "Make sure this query is safe"}]})
        if p == "/api/rules/show":
            return self.reply(200, {"rule": {"htmlDesc": "<p>Do <b>not</b> dereference null.</p>"}})
        if p == "/api/ce/task":
            return self.reply(200, {"task": {"status": "SUCCESS"}})
        return self.reply(404, {"errors": [{"msg": "nope"}]})

    def reply(self, code, body, text=False):
        data = (body if text else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain" if text else "application/json")
        self.end_headers()
        self.wfile.write(data)


class SonarScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Stub.calls, Stub.edition, Stub.token_ok = [], "developer", True
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "home").mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "pom.xml").write_text(POM)
        fake = self.tmp / "mvn"
        fake.write_text(FAKE_MVN)
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        self.env = {"PATH": os.environ.get("PATH", ""), "DEV_CLI_HOME": str(self.tmp / "home"),
                    "SONAR_URL": self.url, "SONAR_TOKEN": TOKEN, "SONAR_MAVEN": str(fake)}

    def run_script(self, *args, **env):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], text=True, capture_output=True,
                                env={**self.env, **env}, cwd=self.repo)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)
        return result

    def test_doctor(self):
        r = self.run_script("doctor")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SONAR_TOKEN: set (env)", r.stdout)
        self.assertIn("developer edition", r.stdout)
        self.assertIn("valid (user dev)", r.stdout)

    def test_not_configured(self):
        r = self.run_script("doctor", SONAR_TOKEN="")
        self.assertEqual(r.returncode, 3)
        self.assertIn("dev-cli --sonar --config", r.stderr)

    def test_refused_token(self):
        r = self.run_script("gate", "--project", KEY, SONAR_TOKEN="squ_wrong")
        self.assertEqual(r.returncode, 3)

    def test_find_reads_the_pom(self):
        r = self.run_script("find", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout[r.stdout.index("{"):])
        self.assertEqual(data["project"], KEY)
        self.assertEqual(data["branches"][0]["gate"], "ERROR")

    def test_gate_shows_failing_conditions(self):
        r = self.run_script("gate", "--project", KEY, "--branch", "feature/x")
        self.assertIn("ERROR", r.stdout)
        self.assertIn("new_coverage = 12.5", r.stdout)
        self.assertNotIn("new_bugs", r.stdout)
        self.assertEqual([c[2].get("branch") for c in Stub.calls if c[1].endswith("project_status")], ["feature/x"])

    def test_issues_are_grouped_and_paginated(self):
        r = self.run_script("issues", "--project", KEY, "--new-code")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("open issues", r.stdout)
        self.assertIn("2  MAJOR    java:S2259", r.stdout)
        self.assertIn("src/main/java/A.java", r.stdout)
        pages = [c[2]["p"] for c in Stub.calls if c[1] == "/api/issues/search"]
        self.assertEqual(pages, ["1", "2"])
        self.assertTrue(all(c[2].get("inNewCodePeriod") == "true" for c in Stub.calls
                            if c[1] == "/api/issues/search"))

    def test_report_writes_markdown_and_json(self):
        out = self.tmp / "reports"
        r = self.run_script("report", "--project", KEY, "--out", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        md = next(out.glob("*.md")).read_text()
        self.assertIn("Quality gate: **ERROR**", md)
        self.assertIn("`java:S2259`", md)
        self.assertIn("Do not dereference null.", md)
        self.assertIn("Define a constant \\| pipe", md)
        self.assertNotIn("\x1b", md)
        self.assertIn("sql-injection", md)
        data = json.loads(next(out.glob("*.json")).read_text())
        self.assertEqual(data["issuesTotal"], 3)
        self.assertEqual(data["rules"][0]["rule"], "java:S1192")      # CRITICAL first
        self.assertEqual({"GET"}, {c[0] for c in Stub.calls})

    def test_scan_without_yes_only_prints_the_plan(self):
        r = self.run_script("scan")
        self.assertEqual(r.returncode, 2)
        self.assertIn("REPLACES the main-branch results", r.stdout)
        self.assertIn("not run", r.stdout)
        self.assertFalse((self.repo / "mvn-args").exists())

    def test_scan_runs_maven_with_the_token_in_the_environment_only(self):
        r = self.run_script("scan", "--yes", "--poll", "0.01", "--log-dir", str(self.tmp))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        args = (self.repo / "mvn-args").read_text()
        self.assertIn("org.sonarsource.scanner.maven:sonar-maven-plugin:sonar", args)
        self.assertIn(f"-Dsonar.projectKey={KEY}", args)
        self.assertNotIn(TOKEN, args)
        self.assertNotEqual((self.repo / "mvn-env-has-token").read_text().strip(), "0")
        log = next(self.tmp.glob("sonar-scan-*.log")).read_text()
        self.assertNotIn(TOKEN, log)
        self.assertIn("<token>", log)
        self.assertIn("quality gate", r.stdout)

    def test_scan_failure_is_reported(self):
        r = self.run_script("scan", "--yes", "--log-dir", str(self.tmp), FAKE_EXIT="1")
        self.assertEqual(r.returncode, 6)
        self.assertIn("analysis failed", r.stderr)

    def test_branch_on_community_is_refused(self):
        Stub.edition = "community"
        r = self.run_script("scan", "--branch", "feature/x", "--yes")
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.repo / "mvn-args").exists())


def decide(command):
    result = guard.check(command)
    return result["hookSpecificOutput"]["permissionDecision"] if result else None


class SonarGuardTest(unittest.TestCase):
    S = "python3 /x/skills/sonar/scripts/sonar.py"

    def test_reading_is_free(self):
        for cmd in (f"{self.S} doctor", f"{self.S} report --project k --out /tmp/r", f"{self.S} scan --path .",
                    "mvn -B verify", "git log --grep sonar"):
            self.assertIsNone(decide(cmd), cmd)

    def test_analysis_asks(self):
        self.assertEqual(decide(f"{self.S} scan --path . --yes"), "ask")
        self.assertEqual(decide("mvn -B verify sonar:sonar -Dsonar.projectKey=k"), "ask")
        self.assertEqual(decide("./mvnw org.sonarsource.scanner.maven:sonar-maven-plugin:sonar"), "ask")
        self.assertEqual(decide("./gradlew build sonar"), "ask")
        self.assertEqual(decide("cd app && sonar-scanner"), "ask")

    def test_token_on_the_command_line_is_denied(self):
        self.assertEqual(decide("mvn sonar:sonar -Dsonar.token=squ_x"), "deny")
        self.assertEqual(decide("sonar-scanner -Dsonar.login=abc"), "deny")

    def test_write_api_is_denied(self):
        self.assertEqual(decide("curl -u t: -X POST https://sonar.example/api/issues/do_transition?issue=1"), "deny")
        self.assertEqual(decide("curl https://sonar.example/api/projects/delete -d project=k"), "deny")
        self.assertIsNone(decide("curl https://sonar.example/api/issues/search?componentKeys=k"))


if __name__ == "__main__":
    unittest.main()
