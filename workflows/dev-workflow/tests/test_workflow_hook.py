import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
sys.path.insert(0, HOOKS)
import workflow_hook as hook  # noqa: E402

TASK = "2026-12-01-fix-bug"


def kind(result):
    return result["hookSpecificOutput"]["permissionDecision"] if result else None


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        os.environ["DEV_CLI_HOME"] = str(self.home)
        self.task = self.tmp / "vault" / "dev-workflow" / "shop" / TASK
        self.task.mkdir(parents=True)
        (self.task / "00-task.md").write_text(f"---\nworkflow: dev-workflow\ntask: {TASK}\n---\n# x\n")
        (self.task / "1-report.md").write_text("---\ndoc: report\n---\n# r\n")
        (self.task.parent / "_project.md").write_text("---\nworkflow: dev-workflow\nproject: shop\n---\n")
        self.calls = []
        patcher = mock.patch.object(hook, "dev_cli", side_effect=lambda *a: self.calls.append(a) or (0, ""))
        patcher.start()
        self.addCleanup(patcher.stop)

    def unseen(self, file_name):
        state = {"projects": {"dev-workflow/shop": {"unseen": {
            f"{TASK}/report": {"file": file_name, "sections": ["3. Symptoms"], "by": "user"}}}}}
        (self.home / "workflows").mkdir(parents=True, exist_ok=True)
        (self.home / "workflows" / "state.json").write_text(json.dumps(state))


class PreTest(Base):
    def write(self, path, agent=None):
        event = {"tool_name": "Edit", "tool_input": {"file_path": str(path)}}
        if agent:
            event["agent_type"] = agent
        return hook.pre(event)

    def test_files_outside_a_task_are_not_ours(self):
        self.assertIsNone(self.write(self.tmp / "notes.md"))
        self.assertIsNone(self.write(self.tmp / "vault" / "reports" / "x.md"))

    def test_dev_cli_files_are_never_written_by_hand(self):
        for name in ("00-task.md", "3-log.md"):
            self.assertEqual(kind(self.write(self.task / name)), "deny")

    def test_subagents_never_write_into_the_task(self):
        self.assertEqual(kind(self.write(self.task / "1-report.md", agent="dev-workflow:workflow-scout")), "deny")
        self.assertEqual(kind(self.write(self.task / "assets" / "q.sql", agent="Explore")), "deny")

    def test_the_main_agent_writes_after_a_refresh(self):
        self.assertIsNone(self.write(self.task / "1-report.md"))
        self.assertEqual(self.calls, [("refresh", f"shop/{TASK}")])

    def test_unseen_user_changes_block_the_agent(self):
        self.unseen("1-report.md")
        result = self.write(self.task / "1-report.md")
        self.assertEqual(kind(result), "deny")
        self.assertIn("--doc 1-report.md --seen", result["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNone(self.write(self.task / "2-plan.md"))

    def test_subagents_run_only_reading_workflow_commands(self):
        def bash(command, agent="dev-workflow:ticket-writer"):
            return kind(hook.pre({"tool_name": "Bash", "tool_input": {"command": command}, "agent_type": agent}))

        self.assertIsNone(bash("dev-cli --workflow standards dev-workflow ticket"))
        self.assertIsNone(bash("dev-cli --workflow history --doc plan"))
        self.assertEqual(bash("dev-cli --workflow log --kind note --text x"), "deny")
        self.assertEqual(bash("cd x && dev-cli --workflow step next --yes"), "deny")
        self.assertIsNone(hook.pre({"tool_name": "Bash", "tool_input": {"command": "dev-cli --workflow step next"}}))

    def test_a_new_task_always_asks_the_user(self):
        command = ('dev-cli --workflow new dev-workflow --type bug --title "Duplicate send bug" '
                   '--from shop/2026-12-05-0930-fix-bug --use')
        result = hook.pre({"tool_name": "Bash", "tool_input": {"command": command}})
        self.assertEqual(kind(result), "ask")
        reason = result["hookSpecificOutput"]["permissionDecisionReason"]
        for part in ("type: bug", "name: Duplicate send bug", "follows from: shop/2026-12-05-0930-fix-bug", "_1, _2",
                     "(--use)"):
            self.assertIn(part, reason)
        plain = hook.pre({"tool_name": "Bash", "tool_input": {"command": "dev-cli --workflow new w --type=bug --title x"}})
        self.assertIn("the current task stays as it is", plain["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertEqual(kind(hook.pre({"tool_name": "Bash", "tool_input": {"command": command},
                                        "agent_type": "Explore"})), "deny")

    def test_task_folders_with_a_time_and_a_counter_are_ours(self):
        for name in ("2026-12-05-0930-fix-bug", "2026-12-05-0930_2-follow-up-work"):
            folder = self.tmp / "vault" / "dev-workflow" / "shop" / name
            folder.mkdir(parents=True)
            (folder / "00-task.md").write_text(f"---\nworkflow: dev-workflow\ntask: {name}\n---\n# x\n")
            self.assertEqual(kind(self.write(folder / "3-log.md")), "deny")

    def test_task_folders_deeper_in_the_vault_are_ours(self):
        # WORKFLOWS_VAULT_DIR=07-AI-Workspace/workflows, the vault being the work/ folder of its repository
        folder = self.tmp / "repo" / "work" / "07-AI-Workspace" / "workflows" / "dev-workflow" / "shop" / TASK
        folder.mkdir(parents=True)
        (folder / "00-task.md").write_text(f"---\nworkflow: dev-workflow\ntask: {TASK}\n---\n# x\n")
        (folder / "1-report.md").write_text("---\ndoc: report\n---\n# r\n")
        self.assertEqual(kind(self.write(folder / "00-task.md")), "deny")
        self.assertEqual(kind(self.write(folder / "3-log.md")), "deny")
        self.assertEqual(kind(self.write(folder / "1-report.md", agent="Explore")), "deny")
        self.assertIsNone(self.write(folder / "1-report.md"))


class PostTest(Base):
    def repo(self, active=True):
        repo = self.tmp / "code"
        repo.mkdir()
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@x")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", "x"], check=True, env=env)
        if active:
            (repo / ".dev-cli" / "workflow").mkdir(parents=True)
            (repo / ".dev-cli" / "workflow" / "active.json").write_text(json.dumps({"task": TASK}))
        return repo

    def test_a_commit_is_logged_with_the_hash_git_printed(self):
        repo = self.repo()
        hook.post({"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git commit -m 'x'"},
                   "tool_response": {"stdout": "[feat/x 1a2b3c4] x\n 1 file changed"}})
        self.assertEqual(self.calls, [("log", "--commit", "1a2b3c4", "--repo", str(repo.resolve()), "--quiet")])

    def test_without_the_hash_a_recent_head_is_used(self):
        repo = self.repo()
        hook.post({"tool_name": "Bash", "cwd": str(self.tmp), "tool_input": {"command": f"git -C {repo} commit -am x"},
                   "tool_response": {"stdout": "ok"}})
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.calls[0][2]), 40)

    def test_no_active_task_or_no_commit_means_nothing(self):
        repo = self.repo(active=False)
        hook.post({"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git commit -m x"},
                   "tool_response": {"stdout": "[main abc1234] x"}})
        hook.post({"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git status"}})
        hook.post({"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git commit --dry-run"}})
        self.assertEqual(self.calls, [])

    def test_the_agents_writes_are_recorded_as_the_agents(self):
        hook.post({"tool_name": "Write", "tool_input": {"file_path": str(self.task / "1-report.md")}})
        hook.post({"tool_name": "Write", "tool_input": {"file_path": str(self.task / "1-report.md")},
                   "agent_type": "Explore"})
        hook.post({"tool_name": "Edit", "tool_input": {"file_path": str(self.tmp / "other.md")}})
        self.assertEqual(self.calls, [("seen", f"shop/{TASK}", "--doc", "1-report.md")])


class StartTest(Base):
    def test_one_line_only_when_the_repository_has_a_task(self):
        repo = self.tmp / "code"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        self.assertIsNone(hook.start({"cwd": str(repo)}))
        (repo / ".dev-cli" / "workflow").mkdir(parents=True)
        (repo / ".dev-cli" / "workflow" / "active.json").write_text(
            json.dumps({"workflow": "dev-workflow", "project": "shop", "task": TASK}))
        text = hook.start({"cwd": str(repo)})["hookSpecificOutput"]["additionalContext"]
        self.assertIn(f"shop/{TASK}", text)
        self.assertIn("/dev-workflow:run", text)

    def test_the_script_speaks_hook_json_and_never_fails(self):
        script = os.path.join(HOOKS, "workflow_hook.py")
        event = {"tool_name": "Edit", "tool_input": {"file_path": str(self.task / "3-log.md")}}
        done = subprocess.run([sys.executable, script, "pre"], input=json.dumps(event), capture_output=True,
                              text=True, check=True)
        self.assertEqual(json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        done = subprocess.run([sys.executable, script, "post"], input="not json", capture_output=True, text=True)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout, "")



class WindowsPaths(unittest.TestCase):
    def test_drive_paths_are_absolute(self):
        base = Path(tempfile.mkdtemp())
        self.assertEqual(hook._join(base, "C:/work/shop"), Path("C:/work/shop"))
        self.assertEqual(hook._join(base, "C:\\work\\shop"), Path("C:\\work\\shop"))
        self.assertEqual(hook._join(base, "/srv/shop"), Path("/srv/shop"))
        self.assertEqual(hook._join(base, "shop"), (base / "shop").resolve())

    def test_git_bash_drive_paths_on_windows(self):
        with mock.patch.object(hook.os, "name", "nt"):
            self.assertEqual(str(hook._join(Path("."), "/c/work/shop")).replace("\\", "/"), "C:/work/shop")

    def test_git_dash_c_with_a_drive_path(self):
        self.assertEqual(hook._repo_dir("git -C 'C:/work/shop' commit -m x", "/tmp"), Path("C:/work/shop"))


class Utf8Stdin(unittest.TestCase):
    def test_a_vietnamese_command_is_read_whatever_the_code_page(self):
        import io
        raw = json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo tiếng Việt"}},
                         ensure_ascii=False).encode("utf-8")
        stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="cp1252")
        with mock.patch.object(hook.sys, "stdin", stdin), \
                mock.patch.object(hook.sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252")):
            hook._utf8_stdio()
            self.assertEqual(json.load(hook.sys.stdin)["tool_input"]["command"], "echo tiếng Việt")

if __name__ == "__main__":
    unittest.main()
