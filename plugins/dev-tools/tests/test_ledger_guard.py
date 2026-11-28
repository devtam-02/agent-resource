import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
import ledger_guard as guard  # noqa: E402


def decide(tool, **data):
    result = guard.check({"tool_name": tool, "tool_input": data})
    return result["hookSpecificOutput"]["permissionDecision"] if result else None


class LedgerGuardTest(unittest.TestCase):
    def test_promote_and_retire_ask_only_with_a_code(self):
        self.assertIsNone(decide("Bash", command='dev-cli --ledger promote --skill code --tag retry --text "Backoff"'))
        self.assertEqual(decide("Bash", command='dev-cli --ledger promote --skill code --tag retry --text "Backoff" '
                                                '--confirm 0A5521'), "ask")
        self.assertEqual(decide("Bash", command="dev-cli --ledger retire --skill code --lesson L-abcdef "
                                                "--reason x --confirm=ABC123 --global"), "ask")
        result = guard.check({"tool_name": "Bash", "tool_input": {
            "command": 'dev-cli --ledger promote --global --skill common --text-only --text "Use UTC" --confirm X1'}})
        self.assertIn("PUBLIC", result["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIn("Use UTC", result["hookSpecificOutput"]["permissionDecisionReason"])

    def test_push_asks(self):
        self.assertEqual(decide("Bash", command="dev-cli --ledger push"), "ask")

    def test_reads_and_writes_through_dev_cli_pass(self):
        for command in ("dev-cli --ledger brief --skill code --out /tmp/b.md",
                        "printf 'x\\n- pitfall: y' | dev-cli --ledger add --skill code --ref T-1 --entry -",
                        "cat .dev-cli/ledger/code/ledger.md",
                        "grep -n retry ~/.dev-cli/ledger/common/lessons.md",
                        "git commit -m 'update ledger docs'"):
            self.assertIsNone(decide("Bash", command=command), command)

    def test_shell_writes_to_ledger_files_are_denied(self):
        for command in ("echo x >> .dev-cli/ledger/code/lessons.md",
                        "sed -i 's/a/b/' ~/.dev-cli/ledger/common/lessons.md",
                        "tee -a agent-resource/ledger/common/ledger.md < x",
                        "rm -rf .dev-cli/ledger/code",
                        "cp /tmp/k.md .dev-cli/ledger/project-onboard/knowledge.md"):
            self.assertEqual(decide("Bash", command=command), "deny", command)

    def test_edit_tools_are_denied_on_ledger_files(self):
        for path in ("/repo/.dev-cli/ledger/code/ledger.md", "/home/u/.dev-cli/ledger/common/lessons.md",
                     "/src/agent-resource/ledger/review-pr/lessons.md",
                     "/repo/.dev-cli/ledger/project-onboard/knowledge.md"):
            self.assertEqual(decide("Edit", file_path=path), "deny", path)
            self.assertEqual(decide("Write", file_path=path), "deny", path)
        for path in ("/src/agent-resource/ledger/README.md", "/repo/docs/ledger.md", "/repo/src/ledger/Ledger.java"):
            self.assertIsNone(decide("Write", file_path=path), path)

    def test_main_prints_json_or_nothing(self):
        event = {"tool_name": "Write", "tool_input": {"file_path": "/r/.dev-cli/ledger/code/lessons.md"}}
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))), mock.patch.object(sys, "stdout", out):
            self.assertEqual(guard.main(), 0)
        self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "deny")
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO("nope")), mock.patch.object(sys, "stdout", out):
            self.assertEqual(guard.main(), 0)
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
