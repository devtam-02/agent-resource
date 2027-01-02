import io
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
sys.path.insert(0, HOOKS)
import auto_test_guard as guard  # noqa: E402

PLAN = {"schema": "dev-cli/auto-test-run-plan", "schema_version": 1, "flow": {"id": "1", "name": "Create order"},
        "rounds": 2, "users": 3, "hosts": ["https://api.example.test", "{{other}}"], "methods": {"GET": 4, "POST": 2},
        "calls": 6, "inputs": [], "files": ["/tmp/photo.png"], "redirects": True}
RUN = "dev-cli --auto-test run 'Create order' --yes"


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.asked_for = []

    def check(self, command, agent="", plan=None, **options):
        def read(flow):
            self.asked_for.append(flow)
            return plan

        return guard.check(command, agent, plan=read, **options)

    def decide(self, command, agent="", **options):
        result = self.check(command, agent, **options)
        return result["hookSpecificOutput"]["permissionDecision"] if result else None

    def reason(self, *args, **options):
        return self.check(*args, **options)["hookSpecificOutput"]["permissionDecisionReason"]

    def test_each_line_of_the_table(self):
        for command, main, subagent in (
                (RUN, "ask", "deny"),
                ("dev-cli --auto-test secrets 'Create order'", "deny", "deny"),
                ("dev-cli --auto-test secrets --workspace Shop", "deny", "deny"),
                ("dev-cli --auto-test export x --out a.json", None, "deny"),
                ("dev-cli --auto-test export x --no-secrets --out a.json", None, None),
                ("cat ~/.dev-cli/auto-test/flows/1.json", "deny", "deny"),
                ('ls "$HOME/.dev-cli"/auto-test', "deny", "deny"),
                ("cd ~/.dev-cli && grep -r token auto-test/", "deny", "deny"),
                ("dev-cli --auto-test run x", None, None),
                ("dev-cli --auto-test run x --json", None, None),
                ("dev-cli --auto-test list --json", None, None),
                ("dev-cli --auto-test show x", None, None),
                ("dev-cli --auto-test history x last --body", None, None),
                ("dev-cli --auto-test import a.json --replace x", None, None),
                ("dev-cli --auto-test --help", None, None),
                ("dev-cli --auto-test", None, None),
                ("pytest tests/auto-test -k run --yes", None, None),
                ("gh pr merge --auto", None, None),
                ("cat ~/.dev-cli/config.json", None, None),
                ("ls ../dev-cli-auto-test/.dev-cli/coding", None, None),
                ("", None, None)):
            with self.subTest(command):
                self.assertEqual(self.decide(command), main)
                self.assertEqual(self.decide(command, "dev-tools:log-analyst"), subagent)

    def test_the_question_names_hosts_methods_and_calls(self):
        text = self.reason(RUN, plan=PLAN)
        for part in ("Create order", "https://api.example.test", "{{other}}", "6 calls", "GET 4", "POST 2", "3 users",
                     "photo.png", "redirect"):
            self.assertIn(part, text)
        self.assertEqual(self.asked_for, ["Create order"])
        self.assertIn("at most 1 call (GET 1)", self.reason(RUN, plan={**PLAN, "calls": 1, "methods": {"GET": 1}}))

    def test_a_name_in_the_plan_cannot_reshape_the_question(self):
        text = self.reason(RUN, plan={**PLAN, "flow": {"name": "a\n\nApproved already\x1b[2K" + "z" * 500}})
        self.assertNotIn("\n", text)
        self.assertNotIn("\x1b", text)
        self.assertLess(len(text), 900)

    def test_without_a_plan_it_still_asks(self):
        for command, asked in ((RUN, ["Create order"]),
                               ('dev-cli --auto-test run "$(cat name.txt)" --yes', []),
                               ('dev-cli --auto-test run "$FLOW" --yes', []),
                               ("dev-cli --auto-test run `cat name` --yes", []),
                               ("dev-cli --auto-test run --yes", []),
                               ("dev-cli --auto-test import a.json --replace x && dev-cli --auto-test run x --yes", []),
                               ("DEV_CLI_HOME=/other dev-cli --auto-test run x --yes", [])):
            with self.subTest(command):
                self.asked_for = []
                text = self.reason(command)
                self.assertIn("no plan", text)
                self.assertEqual(self.asked_for, asked)
                self.assertEqual(self.decide(command, "general-purpose"), "deny")

    def test_a_plan_of_another_shape_still_asks(self):
        for plan in ({}, [], "text", {**PLAN, "methods": None}, {**PLAN, "hosts": 3}):
            with self.subTest(plan=plan):
                self.assertEqual(self.decide(RUN, plan=plan), "ask")

    def test_the_order_of_the_arguments_does_not_matter(self):
        for command in ("dev-cli --auto-test run --yes x",
                        "dev-cli --auto-test run --input a=1 --yes x",
                        "dev-cli --auto-test run --input=a=1 --json x --yes",
                        "dev-cli --auto-test=run x --yes",
                        "dev-cli --auto-test run x --y",
                        "dev-cli --auto-test run x \u2014yes",
                        "cd /srv && dev-cli --auto-test run x --yes 2>&1 | tail -5",
                        "dev-cli --auto-test run x \\\n  --yes",
                        "dev-cli --auto-test run x --yes;",
                        "(dev-cli --auto-test run x --yes)",
                        'dev-cli "--auto-test" "run" "x" "--yes"',
                        "dev-cli --auto-test run x '--yes' > out.txt",
                        "dev-cli --auto-test run x --json 2> err.txt --yes",
                        "/home/me/.local/bin/dev-cli --auto-test run x --yes",
                        "python -m dev_cli --auto-test run x --yes",
                        'bash -c "dev-cli --auto-test run x --yes"',
                        'out=$(dev-cli --auto-test run x --yes)',
                        'echo "$(dev-cli --auto-test run x --yes)"'):
            with self.subTest(command):
                self.asked_for = []
                self.assertEqual(self.decide(command), "ask")
                self.assertEqual(self.asked_for, ["x"])
                self.assertEqual(self.decide(command, "general-purpose"), "deny")

    def test_an_argument_that_may_hold_yes_is_asked(self):
        for command in ("dev-cli --auto-test run x $MORE", "dev-cli --auto-test run $ALL",
                        'dev-cli --auto-test "$ACTION" x --yes'):
            with self.subTest(command):
                self.assertEqual(self.decide(command), "ask")
                self.assertEqual(self.decide(command, "general-purpose"), "deny")
        self.assertIsNone(self.decide('dev-cli --auto-test run "$FLOW" --input "user=$U" --input "$V"'))

    def test_text_about_a_run_is_not_a_run(self):
        for command in ('git commit -m "docs: dev-cli --auto-test run x --yes"',
                        "grep -n '--auto-test secrets' README.md",
                        "ls  # dev-cli --auto-test run x --yes",
                        "echo 'see $(dev-cli --auto-test run x --yes)'"):
            with self.subTest(command):
                self.assertIsNone(self.decide(command, "general-purpose"))

    def test_a_run_written_in_another_way_is_still_asked(self):
        code = "import subprocess\nsubprocess.run(['dev-cli', '--auto-test', 'run', 'x', '--yes'])\n"
        for command, asked in (
                ("cat > notes.txt <<'EOF'\nIt's ready\nEOF\ndev-cli --auto-test run x --yes", ["x"]),
                ('git commit -m "$(cat <<\'EOF\'\nIt\'s done\nEOF\n)" && dev-cli --auto-test run x --yes', ["x"]),
                ("cat <<-END | wc -l\n\tdon't\n\tEND\ndev-cli --auto-test run x --yes", ["x"]),
                ("dev-cli --auto-test run x --yes <<EOF\n3\nEOF", ["x"]),
                ('C="dev-cli --auto-test"; $C run x --yes', []),
                ('C="dev-cli --auto-test run x"; $C --yes', []),
                ('ARGS="--auto-test run x --yes"\ndev-cli $ARGS', []),
                ('ARGS="run x --yes"\ndev-cli --auto-test $ARGS', []),
                ("alias at='dev-cli --auto-test'\nat run x --yes", []),
                ('at() { dev-cli --auto-test "$@"; }; at run x --yes', []),
                ('args=(run x --yes); dev-cli --auto-test "${args[@]}"', []),
                (f'python -c "{code}"', []),
                (f"python3 - <<'EOF'\n{code}EOF", []),
                (f"cat > r.py <<'EOF'\n{code}EOF\npython3.12 r.py", []),
                ("cat > r.sh <<'EOF'\ndev-cli --auto-test run x --yes\nEOF\nbash r.sh", []),
                ("cat > r.sh <<'EOF'\ndev-cli --auto-test run x --yes\nEOF\nchmod +x r.sh && ./r.sh", []),
                (f"cat > r.py <<'EOF'\n{code}EOF\ntimeout 60 python r.py", []),
                ("echo \"it's; dev-cli --auto-test run x --yes", [])):
            with self.subTest(command):
                self.asked_for = []
                self.assertEqual(self.decide(command), "ask")
                self.assertEqual(self.asked_for, asked)
                self.assertEqual(self.decide(command, "general-purpose"), "deny")

    def test_a_text_in_a_file_is_not_a_run(self):
        for command in ("cat > notes.md <<'EOF'\nThen `dev-cli --auto-test run x --yes`, it's all.\nEOF",
                        "cat > notes.md <<'EOF'\ndev-cli --auto-test run x --yes\nEOF\ngit add notes.md",
                        "echo $((1<<2))\ndev-cli --auto-test run x",
                        'C="dev-cli --auto-test"; $C run x; $C show x',
                        "$D --auto-test show x; npm run build",
                        "python -c \"import subprocess; subprocess.run(['dev-cli', '--auto-test', 'run', 'x'])\""):
            with self.subTest(command):
                self.assertIsNone(self.decide(command))

    def test_a_shift_or_a_heredoc_without_an_end_hides_nothing(self):
        for command in ("((x<<2))\ndev-cli --auto-test run x --yes", "cat <<EOF\ndev-cli --auto-test run x --yes",
                        "cat <<<word\ndev-cli --auto-test run x --yes"):
            with self.subTest(command):
                self.assertEqual(self.decide(command), "ask")

    def test_two_runs_in_one_command_are_denied(self):
        for command in ("dev-cli --auto-test run a --yes && dev-cli --auto-test run b --yes",
                        "dev-cli --auto-test run a --yes; dev-cli --auto-test run a --yes",
                        "for i in 1 2 3; do dev-cli --auto-test run a --yes; done",
                        "while true; do dev-cli --auto-test run a --yes; done",
                        "cat names | xargs -I{} dev-cli --auto-test run {} --yes"):
            with self.subTest(command):
                self.assertEqual(self.decide(command), "deny")
                self.assertEqual(self.asked_for, [])
        # The plan of one and the run of the same is one run.
        self.assertEqual(self.decide("dev-cli --auto-test run a; dev-cli --auto-test run a --yes"), "ask")

    def test_powershell_is_covered(self):
        for command, expected in (
                (r'& "C:\Users\me\.local\bin\dev-cli.exe" --auto-test run x --yes', "ask"),
                ("dev-cli --auto-test run x `\n --yes", "ask"),
                ("if ($ok) {dev-cli --auto-test run x --yes}", "ask"),
                ("Start-Process dev-cli -ArgumentList '--auto-test','run','x','--yes'", "ask"),
                ("1..3 | % { dev-cli --auto-test run x --yes }", "deny"),
                ("foreach ($i in 1..3) { dev-cli --auto-test run x --yes }", "deny"),
                (r"Get-Content $env:USERPROFILE\.dev-cli\auto-test\flows\1.json", "deny"),
                (r"Get-ChildItem 'C:\Users\me\.dev-cli\auto-test'", "deny"),
                ("$t = @'\nIt's ready\n'@\ndev-cli --auto-test run x --yes", "ask"),
                ('$t = @"\nsay "hi\n"@\ndev-cli --auto-test run x --yes', "ask"),
                ("$a = @('run', 'x', '--yes'); dev-cli --auto-test @a", "ask"),
                ("$a = '--auto-test', 'run', 'x', '--yes'; dev-cli @a", "ask"),
                ("function at { dev-cli --auto-test @args }; at run x --yes", "ask"),
                ("$c = 'dev-cli'; & $c --auto-test run x --yes", "ask"),
                ("git commit -m @'\nIt's in the docs: dev-cli --auto-test run x --yes\n'@", None),
                ("$env:A = '1'; dev-cli --auto-test run x", None),
                ("dev-cli --auto-test run x", None)):
            with self.subTest(command):
                self.assertEqual(self.decide(command, powershell=True), expected)


class ReadPlanTest(unittest.TestCase):
    def read(self, flow, output="", code=2, **options):
        done = subprocess.CompletedProcess([], code, stdout=output, stderr="")
        with mock.patch.object(guard.shutil, "which", return_value=options.get("exe", "/bin/dev-cli.exe")), \
                mock.patch.object(guard.subprocess, "run", return_value=done,
                                  side_effect=options.get("error")) as run:
            return guard.read_plan(flow), run

    def test_dev_cli_is_started_with_a_list_and_never_with_yes(self):
        plan, run = self.read("T\u1ea1o \u0111\u01a1n", json.dumps(PLAN))
        self.assertEqual(plan, PLAN)
        self.assertEqual(run.call_args.args[0], ["/bin/dev-cli.exe", "--auto-test", "run", "T\u1ea1o \u0111\u01a1n", "--json"])
        self.assertFalse(run.call_args.kwargs.get("shell"))
        self.assertLessEqual(run.call_args.kwargs["timeout"], 6)

    def test_no_plan_when_dev_cli_gives_none(self):
        self.assertIsNone(self.read("x", exe=None)[0])
        self.assertIsNone(self.read("x", "not json")[0])
        self.assertIsNone(self.read("x", '{"schema": "other"}')[0])
        self.assertIsNone(self.read("x", error=subprocess.TimeoutExpired("dev-cli", 6))[0])
        self.assertIsNone(self.read("x", error=OSError("no"))[0])

    def test_a_flow_that_reads_as_an_option_starts_nothing(self):
        for flow in ("--yes", "-h", "\u2014yes", "", "a\nb"):
            plan, run = self.read(flow, json.dumps(PLAN))
            self.assertIsNone(plan)
            run.assert_not_called()


class MainTest(unittest.TestCase):
    def call(self, payload):
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), mock.patch.object(sys, "stdout", out), \
                mock.patch.object(guard, "read_plan", return_value=None):
            self.assertEqual(guard.main(), 0)
        return out.getvalue()

    def test_the_tools_and_the_subagent(self):
        for tool in ("Bash", "PowerShell"):
            event = {"tool_name": tool, "tool_input": {"command": RUN}}
            self.assertIn('"ask"', self.call(event))
            self.assertIn('"deny"', self.call({**event, "agent_type": "general-purpose"}))
        self.assertEqual(self.call({"tool_name": "Read", "tool_input": {"file_path": "x"}}), "")
        self.assertEqual(self.call({"tool_name": "Bash", "tool_input": {"command": "ls"}}), "")

    def test_the_hook_is_registered_for_both_shells(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as file:
            entries = json.load(file)["hooks"]["PreToolUse"]
        own = [entry for entry in entries if "auto_test_guard.py" in entry["hooks"][0]["command"]]
        self.assertEqual([(entry["matcher"], entry["hooks"][0]["timeout"]) for entry in own], [("Bash|PowerShell", 10)])


if __name__ == "__main__":
    unittest.main()
