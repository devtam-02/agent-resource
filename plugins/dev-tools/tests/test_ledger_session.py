import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
sys.path.insert(0, HOOKS)
import ledger_session as hook  # noqa: E402

QUESTION = "ledger: this session changed the repository (1 commit, 2 files) and wrote nothing to its ledger."


def event(**values):
    return {"session_id": "0b1c2d3e-aaaa-bbbb-cccc-000000000001", "cwd": os.getcwd(), **values}


class Answers:
    """Stands in for dev-cli: records the calls, answers what the test chose."""

    def __init__(self, text="", code=0, error=None):
        self.text, self.code, self.error, self.calls = text, code, error, []

    def __call__(self, args, **options):
        self.calls.append((args, options))
        if self.error:
            raise self.error
        return subprocess.CompletedProcess(args, self.code, stdout=self.text, stderr="boom")


class LedgerSessionHookTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        patches = (mock.patch.dict(os.environ, {"DEV_CLI_HOME": self.home.name}),
                   mock.patch.object(hook.shutil, "which", return_value="/bin/dev-cli"))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def answers(self, *args, **kwargs):
        answers = Answers(*args, **kwargs)
        patch = mock.patch.object(hook.subprocess, "run", answers)
        patch.start()
        self.addCleanup(patch.stop)
        return answers

    def log(self):
        path = os.path.join(self.home.name, "state", "ledger-hook.log")
        if not os.path.isfile(path):
            return ""
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    # ---- stop --------------------------------------------------------------------------------------------

    def test_stop_goes_on_with_the_question_dev_cli_printed(self):
        answers = self.answers(QUESTION + "\n")
        result = hook.stop(event())
        self.assertEqual(result, {"decision": "block", "reason": QUESTION})
        args, options = answers.calls[0]
        self.assertEqual(args, ["/bin/dev-cli", "--ledger", "session-check", "--session",
                                "0b1c2d3e-aaaa-bbbb-cccc-000000000001"])
        self.assertEqual(options["cwd"], os.getcwd())
        self.assertEqual(options["timeout"], hook.TIMEOUT_SECONDS)

    def test_stop_says_nothing_when_dev_cli_prints_nothing(self):
        self.answers("  \n")
        self.assertIsNone(hook.stop(event()))

    def test_stop_never_asks_twice_in_a_row_nor_a_subagent(self):
        answers = self.answers(QUESTION)
        self.assertIsNone(hook.stop(event(stop_hook_active=True)))
        self.assertIsNone(hook.stop(event(agent_type="Explore")))
        self.assertIsNone(hook.stop(event(agent_id="a1")))
        self.assertEqual(answers.calls, [])

    def test_stop_needs_a_session_id_dev_cli_would_take(self):
        answers = self.answers(QUESTION)
        for session in ("", "../x", "a b", "x" * 101, None):
            self.assertIsNone(hook.stop(event(session_id=session)), session)
        self.assertEqual(answers.calls, [])

    def test_a_failure_of_dev_cli_is_no_opinion_and_one_line_in_the_log(self):
        self.answers(QUESTION, code=4)
        self.assertIsNone(hook.stop(event()))
        self.assertIn("session-check: exit 4: boom", self.log())

    def test_a_timeout_or_a_missing_program_is_no_opinion(self):
        self.answers(error=subprocess.TimeoutExpired("dev-cli", 12))
        self.assertIsNone(hook.stop(event()))
        self.assertIn("TimeoutExpired", self.log())
        with mock.patch.object(hook.shutil, "which", return_value=None):
            self.assertIsNone(hook.stop(event()))
            self.assertIsNone(hook.start(event()))
        self.assertIn("dev-cli is not on PATH", self.log())

    def test_a_folder_that_is_gone_does_not_break_the_call(self):
        answers = self.answers("")
        self.assertIsNone(hook.stop(event(cwd=os.path.join(self.home.name, "gone"))))
        self.assertIsNone(answers.calls[0][1]["cwd"])

    def test_a_long_answer_is_cut(self):
        self.answers("x" * 9000)
        self.assertEqual(len(hook.stop(event())["reason"]), hook.REASON_MAX)
        self.assertEqual(len(hook.start(event())["hookSpecificOutput"]["additionalContext"]), hook.CONTEXT_MAX)

    # ---- start -------------------------------------------------------------------------------------------

    def test_start_tells_dev_cli_and_adds_what_it_printed(self):
        answers = self.answers("## Lessons\n- [L-1] Use UTC\n")
        result = hook.start(event(source="startup"))
        self.assertEqual(result, {"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                         "additionalContext": "## Lessons\n- [L-1] Use UTC"}})
        self.assertEqual(answers.calls[0][0][1:3], ["--ledger", "session-start"])

    def test_start_adds_nothing_when_dev_cli_prints_nothing(self):
        answers = self.answers("")
        self.assertIsNone(hook.start(event()))
        self.assertEqual(len(answers.calls), 1)
        self.assertIsNone(hook.start(event(agent_type="Explore")))
        self.assertEqual(len(answers.calls), 1)

    # ---- main --------------------------------------------------------------------------------------------

    def run_main(self, mode, text):
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(text)), mock.patch.object(sys, "stdout", out):
            self.assertEqual(hook.main(["ledger_session.py", mode]), 0)
        return out.getvalue()

    def test_main_prints_json_or_nothing(self):
        self.answers("Bài học: dùng UTC")
        printed = self.run_main("stop", json.dumps(event()))
        self.assertTrue(printed.isascii())
        self.assertEqual(json.loads(printed), {"decision": "block", "reason": "Bài học: dùng UTC"})
        self.assertEqual(json.loads(self.run_main("start", json.dumps(event())))["hookSpecificOutput"]
                         ["additionalContext"], "Bài học: dùng UTC")
        for mode, text in (("stop", "nope"), ("stop", "[1]"), ("other", json.dumps(event())), ("", "{}")):
            self.assertEqual(self.run_main(mode, text), "", (mode, text))

    def test_main_survives_a_bug(self):
        with mock.patch.object(hook, "stop", side_effect=RuntimeError("bug")):
            self.assertEqual(self.run_main("stop", json.dumps(event())), "")
        self.assertIn("stop: RuntimeError: bug", self.log())

    def test_the_plugin_declares_both_hooks(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as handle:
            hooks = json.load(handle)["hooks"]
        for name, mode in (("SessionStart", "start"), ("Stop", "stop")):
            commands = [item["command"] for group in hooks[name] for item in group["hooks"]]
            self.assertEqual(commands, ['python3 "${CLAUDE_PLUGIN_ROOT}/hooks/ledger_session.py" ' + mode])


if __name__ == "__main__":
    unittest.main()
