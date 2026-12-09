import json
import os
import subprocess
import sys
import unittest

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
sys.path.insert(0, HOOKS)
import jira_guard as guard  # noqa: E402


def bash(command):
    result = guard.check({"tool_name": "Bash", "tool_input": {"command": command}})
    return result["hookSpecificOutput"]["permissionDecision"] if result else None


class GuardTest(unittest.TestCase):
    def test_log_work_asks_only_when_it_writes(self):
        self.assertIsNone(bash('dev-cli --jira-tool log-work --issue core:APP-1 --time 1h --comment "x"'))
        self.assertIsNone(bash("dev-cli --jira-tool log-work --plan /tmp/p.json --out -"))
        self.assertIsNone(bash("dev-cli --jira-tool log-work --suggest --out -"))
        result = guard.check({"tool_name": "Bash", "tool_input": {
            "command": "dev-cli --jira-tool log-work --plan-id 17 --confirm a1b2c3"}})
        out = result["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("#17", out["permissionDecisionReason"])
        self.assertEqual(bash('dev-cli --jira-tool log-work --issue core:APP-1 --time 1h30m --confirm abc123'), "ask")

    def test_create_task_asks_only_when_it_creates(self):
        self.assertIsNone(bash("dev-cli --jira-tool create-task --plan /tmp/t.json --out -"))
        self.assertIsNone(bash("dev-cli --jira-tool create-task --drafts 3,4 --out -"))
        self.assertIsNone(bash('dev-cli --jira-tool create-task --find-parent "refund" --out -'))
        self.assertIsNone(bash("dev-cli --jira-tool create-task --fields APP --type Sub-task --out -"))
        result = guard.check({"tool_name": "Bash", "tool_input": {
            "command": "dev-cli --jira-tool create-task --drafts 3,4 --confirm a1b2c3"}})
        out = result["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("#3, #4", out["permissionDecisionReason"])
        self.assertEqual(bash("curl -X POST https://j/rest/api/2/issue -d @issue.json"), "deny")

    def test_subagents_only_read(self):
        def as_agent(agent, command):
            result = guard.check({"tool_name": "Bash", "agent_type": agent, "tool_input": {"command": command}})
            return result["hookSpecificOutput"]["permissionDecision"] if result else None

        for agent in ("jira-work:jira-reader", "jira-work:jira-parent-finder", "work-evidence"):
            self.assertIsNone(as_agent(agent, "dev-cli --jira-tool my-work --out -"))
            self.assertIsNone(as_agent(agent, 'dev-cli --jira-tool create-task --find-parent "refund" --out -'))
            self.assertIsNone(as_agent(agent, "dev-cli --jira-tool log-work --suggest --date 2026-11-27 --out -"))
            self.assertIsNone(as_agent(agent, "git -C /repo log --all --since=2026-11-23 --format=%h"))
            for command in ("dev-cli --jira-tool create-task --plan /tmp/t.json --out -",
                            "dev-cli --jira-tool create-task --drafts 1,2 --confirm abc123",
                            "dev-cli --jira-tool log-work --plan /tmp/p.json",
                            "dev-cli --jira-tool log-work --suggest --date 2026-11-27 --refresh --out -",
                            "dev-cli --jira-tool changes --mark-seen",
                            "dev-cli --jira-tool exclude --issue APP-1",
                            "dev-cli --jira-tool sync",
                            "dev-cli --jira-tool leave --add 2026-12-24",
                            "git -C /repo fetch origin",
                            "git -C /repo checkout main"):
                self.assertEqual(as_agent(agent, command), "deny", command)
        # the main conversation and other agents are not limited by this rule
        self.assertIsNone(bash("dev-cli --jira-tool create-task --plan /tmp/t.json --out -"))
        self.assertIsNone(as_agent("general-purpose", "dev-cli --jira-tool sync"))

    def test_hand_made_writes_to_jira_are_denied(self):
        self.assertEqual(bash("curl -X POST https://jira.example.com/rest/api/2/issue/A-1/worklog -d @w.json"), "deny")
        self.assertEqual(bash("curl --request PUT https://j/rest/api/2/issue/A-1 --data '{}'"), "deny")
        self.assertEqual(bash('python3 -c "import requests; requests.post(\'https://j/rest/api/2/issue\')"'), "deny")
        self.assertEqual(bash("http DELETE https://j/rest/agile/1.0/sprint/3"), "deny")
        self.assertIsNone(bash("curl -s https://j/rest/api/2/serverInfo"))           # reading is not this hook's business

    def test_secrets_stay_out(self):
        self.assertEqual(bash("grep JIRA_SITE_CORE_TOKEN ~/.dev-cli/.env"), "deny")
        self.assertEqual(bash("echo $JIRA_TOKEN"), "deny")
        self.assertEqual(bash("cat ~/.dev-cli/.env"), "deny")
        self.assertIsNone(bash("dev-cli --jira-tool sites --out -"))
        read = guard.check({"tool_name": "Read", "tool_input": {"file_path": "/home/me/.dev-cli/.env"}})
        self.assertEqual(read["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIsNone(guard.check({"tool_name": "Read", "tool_input": {"file_path": "/home/me/notes.md"}}))
        grep = guard.check({"tool_name": "Grep", "tool_input": {"pattern": "JIRA_SITE_X_PASSWORD", "path": "/home"}})
        self.assertEqual(grep["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_the_script_speaks_hook_json(self):
        event = {"tool_name": "Bash", "tool_input": {"command": "dev-cli --jira-tool log-work --plan-id 2 --confirm x"}}
        out = subprocess.run([sys.executable, os.path.join(HOOKS, "jira_guard.py")], input=json.dumps(event),
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "ask")
        quiet = subprocess.run([sys.executable, os.path.join(HOOKS, "jira_guard.py")], input="not json",
                               capture_output=True, text=True, check=True).stdout
        self.assertEqual(quiet, "")



class CodePageTest(unittest.TestCase):
    """On Windows the hook's stdin / stdout use the console code page; Claude Code sends UTF-8."""

    def test_a_vietnamese_comment_still_reaches_the_guard(self):
        event = {"tool_name": "Bash", "tool_input": {
            "command": 'dev-cli --jira-tool log-work --issue core:APP-1 --time 1h --comment "Sửa lỗi ví" --confirm abc123'}}
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        done = subprocess.run([sys.executable, os.path.join(HOOKS, "jira_guard.py")], env=env, capture_output=True,
                              input=json.dumps(event, ensure_ascii=False).encode("utf-8"), timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr.decode("utf-8", "replace"))
        out = json.loads(done.stdout.decode("utf-8"))["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")

if __name__ == "__main__":
    unittest.main()
