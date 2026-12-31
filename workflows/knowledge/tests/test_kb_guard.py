import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
import kb_guard as guard  # noqa: E402


def decide(tool, agent=None, **data):
    event = {"tool_name": tool, "tool_input": data}
    if agent:
        event["agent_type"] = agent
    result = guard.check(event)
    return result["hookSpecificOutput"]["permissionDecision"] if result else None


def reason(tool, **data):
    return guard.check({"tool_name": tool, "tool_input": data})["hookSpecificOutput"]["permissionDecisionReason"]


class EditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.work = self.tmp / "repo" / "work"
        (self.work / ".obsidian").mkdir(parents=True)
        self.personal = self.tmp / "repo" / "personal"
        (self.personal / "08-System").mkdir(parents=True)          # no .obsidian yet: the skeleton is enough

    def test_published_notes_are_never_written_directly(self):
        for vault in (self.work, self.personal):
            for path in ("04-Knowledge/database/mariadb-deadlock.md", "02-Projects/shop/Overview.md",
                         "02-Projects/shop/Decisions/retry.md", "03-Areas/team.md", "05-Resources/x.md",
                         "06-Archives/old.md"):
                for tool in ("Edit", "Write", "MultiEdit"):
                    self.assertEqual(decide(tool, file_path=str(vault / path)), "deny", path)
        self.assertIn("create-draft", reason("Edit", file_path=str(self.work / "04-Knowledge/a.md")))
        self.assertIn("--revise", reason("Edit", file_path=str(self.work / "04-Knowledge/a.md")))

    def test_configuration_log_and_templates_are_dev_clis(self):
        for path in ("08-System/kb.json", "08-System/approvals.jsonl", "02-Projects/shop/kb-project.json",
                     "08-System/Templates/Concept.md"):
            self.assertEqual(decide("Write", file_path=str(self.work / path)), "deny", path)

    def test_drafts_are_the_main_conversations_to_edit(self):
        draft = str(self.work / "07-AI-Workspace/Pending-Review/bloom-filter.md")
        self.assertIsNone(decide("Edit", file_path=draft))
        self.assertIsNone(decide("Write", file_path=draft))
        self.assertEqual(decide("Edit", agent="Explore", file_path=draft), "deny")
        self.assertEqual(decide("Write", agent="obsidian-vault:vault-reader", file_path=draft), "deny")

    def test_what_is_not_this_hooks_business(self):
        for path in ("00-Inbox/quick.md", "01-Daily/2026-12-05.md", "learning/old-note.md",
                     "07-AI-Workspace/workflows/dev-workflow/shop/x/1-report.md",
                     "07-AI-Workspace/code-changes/api/x.md", "04-Knowledge/diagram.png",
                     "02-Projects/shop/attachments/a.pdf"):
            self.assertIsNone(decide("Write", file_path=str(self.work / path)), path)

    def test_a_folder_of_the_same_name_outside_a_vault_is_not_a_knowledge_base(self):
        plain = self.tmp / "code" / "docs" / "04-Knowledge" / "x.md"
        self.assertIsNone(decide("Write", file_path=str(plain)))
        self.assertIsNone(decide("Edit", file_path="/repo/src/app/Service.java"))
        self.assertIsNone(decide("Edit", file_path=""))

    def test_the_first_layout_folder_names_the_vault(self):
        # a project folder that happens to be called like a layout folder, inside a real vault
        path = self.work / "02-Projects" / "shop" / "04-Knowledge" / "x.md"
        self.assertEqual(decide("Write", file_path=str(path)), "deny")
        self.assertEqual(guard.place(str(path)), (str(self.work), "02-Projects/shop/04-Knowledge/x.md"))


class BashTest(unittest.TestCase):
    def test_reading_actions_pass_for_everyone(self):
        for command in ("dev-cli --kb search mariadb deadlock --json", "dev-cli --kb read bloom-filter --section Fix",
                        "dev-cli --kb list --status review", "dev-cli --kb validate --all", "dev-cli --kb status",
                        "dev-cli --kb related orders", "dev-cli --kb config", "dev-cli --kb project shop",
                        "dev-cli --kb sync-templates", "dev-cli --kb init-vaults", "cd x && dev-cli --kb vault-info",
                        "dev-cli --workflow onboard knowledge --project shop --vault work",
                        "dev-cli --workflow doctor knowledge", "dev-cli --workflow list"):
            self.assertIsNone(decide("Bash", command=command), command)
            self.assertIsNone(decide("Bash", agent="Explore", command=command), command)

    def test_the_main_conversation_drafts_freely(self):
        for command in ('dev-cli --kb create-draft --vault work --type concept --title "Bloom filter" --body /tmp/b.md',
                        "dev-cli --kb create-draft --vault work --revise bloom-filter",
                        "dev-cli --kb update-draft bloom-filter --vault work --domain database",
                        "dev-cli --kb move-to-review bloom-filter --vault work",
                        "dev-cli --kb publish bloom-filter --vault work",
                        "dev-cli --kb reject bloom-filter --vault work --delete --reason x"):
            self.assertIsNone(decide("Bash", command=command), command)

    def test_the_users_decisions_go_through_the_prompt(self):
        for command in ("dev-cli --kb publish bloom-filter --vault work --confirm A1B2C3",
                        "dev-cli --kb publish bloom-filter --vault work --confirm=A1B2C3",
                        'dev-cli --kb reject bloom-filter --vault work --reason "thiếu nguồn"',
                        "dev-cli --kb reject bloom-filter --vault work --reason x --delete --confirm A1B2C3",
                        "dev-cli --kb init-vaults --confirm A1B2C3",
                        "dev-cli --kb sync-templates --overwrite --confirm A1B2C3",
                        "dev-cli --kb config --vault work --capture off",
                        "dev-cli --kb project shop --vault work --capture on"):
            self.assertEqual(decide("Bash", command=command), "ask", command)
        self.assertIn("confirmation code", reason("Bash", command="dev-cli --kb publish x --vault work --confirm A1"))
        self.assertIn("REPLACE", reason("Bash", command="dev-cli --kb sync-templates --overwrite --confirm A1"))
        self.assertIn("capture = on for the project",reason("Bash", command="dev-cli --kb project shop --vault work "
                                                                           "--capture on"))

    def test_onboarding_a_project_is_the_users_decision(self):
        command = "dev-cli --workflow onboard knowledge --project shop --vault work --capture on --yes"
        self.assertEqual(decide("Bash", command=command), "ask")
        self.assertIn("ONBOARD", reason("Bash", command=command))
        self.assertEqual(decide("Bash", agent="Explore", command=command), "deny")
        self.assertEqual(decide("Bash", command="dev-cli --workflow onboard knowledge --yes --project shop "
                                                "--vault work"), "ask")
        # another workflow's onboarding is not this hook's business
        self.assertIsNone(decide("Bash", command="dev-cli --workflow onboard dev-workflow --project shop "
                                                 "--repo . --yes"))

    def test_subagents_read_the_audit_and_the_day_but_open_no_job(self):
        for command in ("dev-cli --kb audit --vault work --json", "dev-cli --kb changed --since yesterday --json"):
            self.assertIsNone(decide("Bash", agent="knowledge:knowledge-auditor", command=command), command)
        self.assertEqual(decide("Bash", agent="knowledge:knowledge-auditor",
                                command='dev-cli --kb job start --kind audit --subject x'), "deny")

    def test_eval_measures_the_search_and_reads_only(self):
        command = "dev-cli --kb eval --questions q.json --misses --json"
        self.assertIsNone(decide("Bash", command=command))
        self.assertIsNone(decide("Bash", agent="knowledge:knowledge-auditor", command=command))

    def test_vectors_reads_unless_it_builds(self):
        for command in ("dev-cli --kb vectors", "dev-cli --kb vectors --json"):
            self.assertIsNone(decide("Bash", command=command), command)
            self.assertIsNone(decide("Bash", agent="knowledge:knowledge-auditor", command=command), command)
        for command, mine in (("dev-cli --kb vectors --build", None),
                              ("dev-cli --kb vectors --build --download --model bge-m3", "ask")):
            self.assertEqual(decide("Bash", command=command), mine, command)       # a download: the user says yes
            self.assertEqual(decide("Bash", agent="knowledge:knowledge-auditor", command=command), "deny", command)

    def test_recall_reads_only_and_passes_for_everyone(self):
        for command in ('dev-cli recall "deadlock khi hai consumer cùng ghi"', "dev-cli recall kafka retry --top 3 --json",
                        'dev-cli recall "vì sao publish cần mã" --project shop --vault work'):
            self.assertIsNone(decide("Bash", command=command), command)
            self.assertIsNone(decide("Bash", agent="dev-workflow:workflow-scout", command=command), command)

    def test_a_write_after_a_recall_is_still_a_write(self):
        for command in ('dev-cli recall "x" && dev-cli --kb publish x --vault work',
                        'dev-cli recall "$(dev-cli --kb create-draft --vault work --type concept --title x)"'):
            self.assertEqual(decide("Bash", agent="dev-workflow:workflow-scout", command=command), "deny", command)
        self.assertEqual(decide("Bash", command='dev-cli recall x; dev-cli --kb publish x --vault work --confirm A1B2C3'),
                         "ask")

    def test_subagents_never_write_through_dev_cli(self):
        for command in ('dev-cli --kb create-draft --vault work --type concept --title x',
                        "dev-cli --kb update-draft x --vault work --tag a",
                        "dev-cli --kb move-to-review x --vault work",
                        "dev-cli --kb publish x --vault work",
                        "dev-cli --kb publish x --vault work --confirm A1B2C3",
                        "dev-cli --kb reject x --vault work --reason y",
                        "dev-cli --kb project shop --vault work --capture on",
                        "dev-cli --kb config --vault work --domain database",
                        "dev-cli --kb sync-templates --confirm A1B2C3",
                        "dev-cli --kb init-vaults --confirm A1B2C3"):
            self.assertEqual(decide("Bash", agent="dev-workflow:workflow-scout", command=command), "deny", command)

    def test_shell_writes_into_the_published_folders_are_denied(self):
        for command in ("echo x >> work/04-Knowledge/database/a.md",
                        "cat /tmp/a.md > 02-Projects/shop/Overview.md",
                        "sed -i 's/a/b/' ~/vault/work/04-Knowledge/a.md",
                        "tee work/08-System/kb.json < /tmp/x",
                        "rm work/06-Archives/old.md",
                        "mv /tmp/a.md work/03-Areas/a.md",
                        "cp /tmp/t.md personal/08-System/Templates/Concept.md",
                        "echo '{}' >> work/08-System/approvals.jsonl",
                        'python3 "$V" write "04-Knowledge/database/a" --file /tmp/a.md',
                        "python3 scripts/vault.py append 02-Projects/shop/Overview --text x",
                        "python3 scripts/vault.py prop 04-Knowledge/a --set status=published"):
            self.assertEqual(decide("Bash", command=command), "deny", command)

    def test_reading_and_other_writes_pass(self):
        for command in ("cat work/04-Knowledge/database/a.md", "grep -rn deadlock work/04-Knowledge/ > /tmp/found.txt",
                        "ls work/02-Projects/ | tee /tmp/list.txt", "rm -rf /tmp/x && cat work/04-Knowledge/a.md",
                        'python3 "$V" read 04-Knowledge/database/a --outline',
                        'python3 "$V" write "00-Inbox/2026-12-05 họp" --file /tmp/n.md',
                        'python3 "$V" append "01-Daily/2026-12-05" --text x',
                        "echo x >> work/07-AI-Workspace/Pending-Review/a.md", "git status", "git commit -m 'kb'"):
            self.assertIsNone(decide("Bash", command=command), command)


class MainTest(unittest.TestCase):
    def test_main_prints_json_or_nothing(self):
        event = {"tool_name": "Bash", "tool_input": {"command": "dev-cli --kb publish x --vault work --confirm A1"}}
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))), mock.patch.object(sys, "stdout", out):
            self.assertEqual(guard.main(), 0)
        self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "ask")
        for raw in ("nope", "[]", json.dumps({"tool_name": "Read", "tool_input": {"file_path": "/x/04-Knowledge/a.md"}})):
            out = io.StringIO()
            with mock.patch.object(sys, "stdin", io.StringIO(raw)), mock.patch.object(sys, "stdout", out):
                self.assertEqual(guard.main(), 0)
            self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
