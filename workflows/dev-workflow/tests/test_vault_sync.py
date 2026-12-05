"""vault_sync.py: Git Vault Sync first; when it fails (not a conflict), git commit + push of the vault."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import vault_sync  # noqa: E402

VAULT_PY = HERE.parents[2] / "plugins" / "obsidian-vault" / "scripts" / "vault.py"


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(VAULT_PY.exists(), "obsidian-vault plugin not next to this workflow")
class VaultSyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.vault = self.tmp / "vault"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(self.vault)], check=True, capture_output=True)
        for repo in (self.vault,):
            git(repo, "config", "user.email", "t@example.invalid")
            git(repo, "config", "user.name", "t")
            git(repo, "checkout", "-q", "-b", "main")
        (self.vault / "a.md").write_text("a\n")
        git(self.vault, "add", "a.md")
        git(self.vault, "commit", "-q", "-m", "init")
        git(self.vault, "push", "-q", "-u", "origin", "main")
        env = {"OBSIDIAN_VAULT_PY": str(VAULT_PY), "OBSIDIAN_VAULT": str(self.vault),
               "OBSIDIAN_CLI": "/nonexistent/obsidian", "DEV_CLI_HOME": str(self.tmp / "home")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def remote_log(self):
        return git(self.remote, "log", "--format=%s", "main")

    def test_obsidian_missing_falls_back_to_commit_and_push(self):
        (self.vault / "dev-workflow").mkdir()
        (self.vault / "dev-workflow" / "note.md").write_text("x\n")
        (self.vault / "a.md").write_text("changed\n")
        self.assertEqual(vault_sync.main([]), 0)
        self.assertIn("dev-workflow fallback", self.remote_log().splitlines()[0])
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")

    def test_secret_looking_files_and_plugin_settings_are_never_staged(self):
        plugin = self.vault / ".obsidian" / "plugins" / "git-vault-sync"
        plugin.mkdir(parents=True)
        (plugin / "data.json").write_text("{}")
        (self.vault / ".env").write_text("X=1\n")
        (self.vault / "b.md").write_text("b\n")
        self.assertEqual(vault_sync.main([]), 0)
        files = git(self.vault, "show", "--name-only", "--format=", "HEAD").splitlines()
        self.assertEqual(files, ["b.md"])

    def test_nothing_to_sync(self):
        self.assertEqual(vault_sync.main([]), 0)
        self.assertEqual(self.remote_log(), "init")

    def test_conflict_is_left_alone(self):
        v = vault_sync.load_vault_module(str(VAULT_PY))
        with mock.patch.object(v, "conflicts", return_value=["a.md"]), \
                mock.patch.object(vault_sync, "load_vault_module", return_value=v):
            (self.vault / "c.md").write_text("c\n")
            self.assertEqual(vault_sync.main([]), 7)
        self.assertEqual(self.remote_log(), "init")

    def test_remote_ahead_is_rebased_then_pushed(self):
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(other)], check=True, capture_output=True)
        git(other, "config", "user.email", "o@example.invalid")
        git(other, "config", "user.name", "o")
        (other / "o.md").write_text("o\n")
        git(other, "add", "o.md")
        git(other, "commit", "-q", "-m", "other machine")
        git(other, "push", "-q")
        (self.vault / "d.md").write_text("d\n")
        self.assertEqual(vault_sync.main([]), 0)
        subjects = self.remote_log().splitlines()
        self.assertIn("dev-workflow fallback", subjects[0])
        self.assertEqual(subjects[1], "other machine")

    def test_same_lines_changed_on_both_sides_changes_nothing_and_gives_the_options(self):
        other = self.tmp / "other2"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(other)], check=True, capture_output=True)
        git(other, "config", "user.email", "o@example.invalid")
        git(other, "config", "user.name", "o")
        (other / "a.md").write_text("remote\n")
        git(other, "commit", "-qam", "other machine")
        git(other, "push", "-q")
        (self.vault / "a.md").write_text("local\n")
        head = git(self.vault, "rev-parse", "HEAD")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(vault_sync.main([]), 7)
        for word in ("a.md", "both", "local", "remote", "later", "resolve"):
            self.assertIn(word, out.getvalue())
        self.assertEqual(git(self.vault, "rev-parse", "HEAD"), head)
        self.assertEqual((self.vault / "a.md").read_text(), "local\n")
        self.assertEqual(self.remote_log().splitlines()[0], "other machine")

    def test_no_fallback_flag_only_reports(self):
        (self.vault / "e.md").write_text("e\n")
        self.assertNotEqual(vault_sync.main(["--no-fallback"]), 0)
        self.assertEqual(self.remote_log(), "init")



@unittest.skipUnless(VAULT_PY.exists(), "obsidian-vault plugin not next to this workflow")
class TwoVaultsOneRepositoryTest(unittest.TestCase):
    """<repo>/work is the vault (OBSIDIAN_VAULT); <repo>/personal is another vault of the same repository."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.repo = self.tmp / "repo"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(self.repo)], check=True, capture_output=True)
        git(self.repo, "config", "user.email", "t@example.invalid")
        git(self.repo, "config", "user.name", "t")
        git(self.repo, "checkout", "-q", "-b", "main")
        for name in ("work", "personal"):
            (self.repo / name / ".obsidian").mkdir(parents=True)
            (self.repo / name / "a.md").write_text("a\n")
        git(self.repo, "add", "work/a.md", "personal/a.md")
        git(self.repo, "commit", "-q", "-m", "init")
        git(self.repo, "push", "-q", "-u", "origin", "main")
        env = {"OBSIDIAN_VAULT_PY": str(VAULT_PY), "OBSIDIAN_VAULT": str(self.repo / "work"),
               "OBSIDIAN_CLI": "/nonexistent/obsidian", "DEV_CLI_HOME": str(self.tmp / "home")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def remote_files(self):
        return git(self.remote, "show", "--name-only", "--format=", "main").splitlines()

    def test_fallback_commits_both_vaults_and_never_the_token_file(self):
        plugin = self.repo / "work" / ".obsidian" / "plugins" / "git-vault-sync"
        plugin.mkdir(parents=True)
        (plugin / "data.json").write_text("{}")
        (self.repo / "work" / "07-AI-Workspace").mkdir()
        (self.repo / "work" / "07-AI-Workspace" / "note.md").write_text("x\n")
        (self.repo / "personal" / "b.md").write_text("b\n")
        (self.repo / "README.md").write_text("two vaults\n")
        self.assertEqual(vault_sync.main([]), 0)
        self.assertEqual(sorted(self.remote_files()), ["README.md", "personal/b.md", "work/07-AI-Workspace/note.md"])
        self.assertEqual(git(self.repo, "status", "--porcelain", "-uall"),
                         "?? work/.obsidian/plugins/git-vault-sync/data.json")

    def test_after_the_plugin_synced_one_vault_the_rest_of_the_repository_is_committed(self):
        (self.repo / "work" / "a.md").write_text("changed\n")
        (self.repo / "personal" / "a.md").write_text("changed\n")
        v = vault_sync.load_vault_module(str(VAULT_PY))

        def plugin_sync(root, timeout, **_):
            git(self.repo, "add", "work/a.md")
            git(self.repo, "commit", "-q", "-m", "plugin")
            git(self.repo, "push", "-q")
            return "synced: commit mới"

        out = io.StringIO()
        with mock.patch.object(v, "sync", side_effect=plugin_sync), \
                mock.patch.object(vault_sync, "load_vault_module", return_value=v), contextlib.redirect_stdout(out):
            self.assertEqual(vault_sync.main([]), 0)
        self.assertIn("thay đổi ngoài vault", out.getvalue())
        self.assertEqual(self.remote_files(), ["personal/a.md"])
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
