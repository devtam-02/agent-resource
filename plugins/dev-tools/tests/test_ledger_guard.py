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

    def test_a_write_to_the_global_ledger_asks_because_it_is_pushed(self):
        for command in ("printf 'x\\n- pitfall: y' | dev-cli --ledger add --global --skill common --ref T-1 --entry -",
                        "dev-cli --ledger add --skill code --ref T-1 --entry /tmp/e.md --global"):
            result = guard.check({"tool_name": "Bash", "tool_input": {"command": command}})
            self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask", command)
            self.assertIn("PUBLIC", result["hookSpecificOutput"]["permissionDecisionReason"])
        # the project, whole-project and personal ledgers stay on the machine or in the vault: no question
        for command in ("dev-cli --ledger add --skill code --ref T-1 --entry /tmp/e.md",
                        "dev-cli --ledger add --shared --skill code --ref T-1 --entry /tmp/e.md",
                        "dev-cli --ledger add --skill code --ref T-1 --entry /tmp/e.md && git config --global -l",
                        "dev-cli --ledger status --global", "dev-cli --ledger brief --skill code",
                        'dev-cli --ledger promote --global --skill common --text-only --text "Use UTC"'):
            self.assertIsNone(decide("Bash", command=command), command)
        result = guard.check({"tool_name": "Bash", "tool_input": {
            "command": "dev-cli --ledger retire --global --skill common --lesson L-abcdef --reason x --confirm AB12"}})
        self.assertIn("push", result["hookSpecificOutput"]["permissionDecisionReason"])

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

    def test_the_ledger_deeper_in_a_vault_is_guarded_too(self):
        # LEDGER_VAULT_DIR=08-System/dev-ledger, the vault being the work/ folder of its repository
        for path in ("/repo/work/08-System/dev-ledger/shop/order-service/code/ledger.md",
                     "/repo/work/08-System/dev-ledger/_index.md"):
            self.assertEqual(decide("Write", file_path=path), "deny", path)
            self.assertEqual(decide("Edit", file_path=path), "deny", path)
        self.assertEqual(decide("Bash", command="echo x >> work/08-System/dev-ledger/shop/api/code/ledger.md"), "deny")
        self.assertEqual(decide("Bash", command='python3 "$V" append 08-System/dev-ledger/shop/api/code/ledger.md'),
                         "deny")
        self.assertIsNone(decide("Write", file_path="/repo/work/08-System/Templates/Concept.md"))

    def test_the_vault_ledger_is_guarded_too(self):
        for path in ("/vault/dev-ledger/shop/order-service/code/ledger.md",
                     "/vault/dev-ledger/shop/_project/code/lessons.md",
                     "/vault/dev-ledger/_personal/common/lessons.md",
                     "/vaults/personal/08-System/dev-ledger/_personal/code/lessons.md",   # LEDGER_PERSONAL_VAULT
                     "/vault/dev-ledger/_repos/x/_repo.md", "/vault/dev-ledger/_index.md"):
            self.assertEqual(decide("Write", file_path=path), "deny", path)
        self.assertIsNone(decide("Write", file_path="/vault/dev-workflow/shop/_project.md"))
        for command in ("echo x >> ~/vault/dev-ledger/shop/api/code/ledger.md",
                        "rm -rf /vault/dev-ledger/_repos/api",
                        'python3 "$V" write dev-ledger/shop/api/code/lessons.md --text x',
                        'python3 scripts/vault.py append dev-ledger/_personal/common/lessons.md --text x'):
            self.assertEqual(decide("Bash", command=command), "deny", command)
        for command in ('python3 "$V" read dev-ledger/shop/api/project-onboard/knowledge.md',
                        "cat /vault/dev-ledger/_index.md", "dev-cli --ledger migrate",
                        "dev-cli --ledger move --in-project shop",
                        "printf 'x' | dev-cli --ledger add --shared --skill code --ref T-1 --entry -"):
            self.assertIsNone(decide("Bash", command=command), command)

    def test_migrate_and_move_ask_with_a_code(self):
        self.assertEqual(decide("Bash", command="dev-cli --ledger migrate --confirm AB12CD"), "ask")
        result = guard.check({"tool_name": "Bash", "tool_input": {
            "command": "dev-cli --ledger move --in-project shop --confirm=AB12CD"}})
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("shop", result["hookSpecificOutput"]["permissionDecisionReason"])

    def test_the_list_of_sessions_that_kept_nothing_is_a_ledger_file(self):
        for path in ("/repo/.dev-cli/ledger/code/skips.md", "F:/vault/dev-ledger/shop/api/code/skips.md"):
            self.assertEqual(decide("Edit", file_path=path), "deny", path)
            self.assertEqual(decide("Write", file_path=path), "deny", path)
        self.assertEqual(decide("Bash", command="echo '- x' >> agent-resource/ledger/code/skips.md"), "deny")
        self.assertIsNone(decide("Write", file_path="/repo/docs/skips.md"))
        # a skip and the two session commands write through dev-cli: no question, the reason is in the file
        for command in ('dev-cli --ledger skip --skill code --reason "formatting only"',
                        "dev-cli --ledger session-start --session abc-1",
                        "dev-cli --ledger session-check --session abc-1"):
            self.assertIsNone(decide("Bash", command=command), command)
            # ... in the main conversation only: a subagent does not answer for the session
            result = guard.check({"tool_name": "Bash", "tool_input": {"command": command}, "agent_type": "Explore"})
            self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "deny", command)
        result = guard.check({"tool_name": "Bash", "agent_type": "Explore",
                              "tool_input": {"command": "dev-cli --ledger brief --skill code --out /tmp/b.md"}})
        self.assertIsNone(result)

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
