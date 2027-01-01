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
               "OBSIDIAN_CLI": "/nonexistent/obsidian", "DEV_CLI_HOME": str(self.tmp / "home"),
               "DEV_CLI": "/nonexistent/dev-cli"}       # never the real dev-cli: it knows the real vaults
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

    def test_the_fallback_reports_a_pull_under_the_old_and_the_new_message(self):
        v = vault_sync.load_vault_module(str(VAULT_PY))
        for number, (line, shown) in enumerate((("pull: pulled 2 commit(s)", "; pulled 2 commit(s)"),
                                                ("pull: đã kéo 2 commit(s)", "; đã kéo 2 commit(s)"))):
            (self.vault / f"p{number}.md").write_text("p\n")
            out = io.StringIO()
            with mock.patch.object(v, "pull", return_value=line), \
                    mock.patch.object(vault_sync, "load_vault_module", return_value=v), \
                    contextlib.redirect_stdout(out):
                self.assertEqual(vault_sync.main([]), 0, out.getvalue())
            self.assertIn(shown, out.getvalue())

    def test_no_fallback_flag_only_reports(self):
        (self.vault / "e.md").write_text("e\n")
        self.assertNotEqual(vault_sync.main(["--no-fallback"]), 0)
        self.assertEqual(self.remote_log(), "init")

    # -- a git status that fails (Obsidian's sync plugin rewrites .git/index in place while it works)

    def unreadable_status(self, fails):
        """Every ``git status`` fails like a half-written index while ``fails()`` is true."""
        real = subprocess.run

        def run(cmd, *args, **kwargs):
            if isinstance(cmd, list) and cmd[:1] == ["git"] and "status" in cmd and fails():
                return subprocess.CompletedProcess(cmd, 128, "", "fatal: .git/index: index file smaller than expected\n")
            return real(cmd, *args, **kwargs)
        return mock.patch.object(subprocess, "run", run)

    def sync_with(self, fails, **patches):
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(self.unreadable_status(fails))
            stack.enter_context(mock.patch("time.sleep"))
            for name, value in patches.items():
                stack.enter_context(mock.patch.object(vault_sync, name, value))
            stack.enter_context(contextlib.redirect_stdout(out))
            code = vault_sync.main([])
        return code, out.getvalue()

    def test_the_fallback_commits_nothing_when_the_status_cannot_be_read(self):
        (self.vault / "a.md").write_text("changed\n")
        code, out = self.sync_with(lambda: True)
        self.assertEqual(code, 6, out)
        self.assertEqual(len(out.strip().splitlines()), 1, out)
        self.assertIn("not synced", out)
        self.assertIn("cannot read the vault's git status", out)
        self.assertEqual(self.remote_log(), "init")
        self.assertEqual(git(self.vault, "log", "--format=%s"), "init")
        self.assertEqual(git(self.vault, "status", "--porcelain"), "M a.md")

    def test_a_status_that_fails_once_the_fallback_runs_stops_it_with_one_line(self):
        (self.vault / "a.md").write_text("changed\n")
        state = {"fallback": False}
        real = vault_sync.fallback

        def fallback(v, root, reason):
            state["fallback"] = True
            return real(v, root, reason)

        code, out = self.sync_with(lambda: state["fallback"], fallback=fallback)
        self.assertTrue(state["fallback"])
        self.assertEqual(code, 6, out)
        self.assertEqual(len(out.strip().splitlines()), 1, out)
        self.assertIn("the fallback stopped: cannot read the vault's git status", out)
        self.assertIn("not found", out)                     # why the fallback ran: no Obsidian command
        self.assertEqual(self.remote_log(), "init")
        self.assertEqual(git(self.vault, "log", "--format=%s"), "init")

    def test_a_pull_that_stops_the_fallback_for_the_same_reason_says_it_once(self):
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(other)], check=True, capture_output=True)
        git(other, "config", "user.email", "t@example.invalid")
        git(other, "config", "user.name", "t")
        (other / "b.md").write_text("b\n")
        git(other, "add", "b.md")
        git(other, "commit", "-q", "-m", "other machine")
        git(other, "push", "-q", "origin", "HEAD:main")
        (self.vault / "a.md").write_text("changed\n")
        real, out = subprocess.run, io.StringIO()

        def run(cmd, *args, **kwargs):
            if isinstance(cmd, list) and cmd[:1] == ["git"] and "stash" in cmd and "create" in cmd:
                return subprocess.CompletedProcess(cmd, 128, "", "fatal: .git/index: index file smaller than expected\n")
            return real(cmd, *args, **kwargs)
        with mock.patch.object(subprocess, "run", run), mock.patch("time.sleep"), contextlib.redirect_stdout(out):
            code = vault_sync.main([])
        said = out.getvalue()
        self.assertEqual(code, 6, said)
        self.assertEqual(said.count("cannot read the vault's uncommitted changes"), 1, said)
        self.assertEqual(git(self.vault, "log", "--format=%s"), "init")

    def test_the_fallback_names_the_unreadable_status_as_its_reason(self):
        (self.vault / "a.md").write_text("changed\n")
        state = {"fallback": False}
        real = vault_sync.fallback

        def fallback(v, root, reason):
            state["fallback"] = True
            return real(v, root, reason)

        code, out = self.sync_with(lambda: not state["fallback"], fallback=fallback)
        self.assertEqual(code, 0, out)
        self.assertIn("(because cannot read the vault's git status)", out)
        self.assertNotEqual(self.remote_log(), "init")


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
               "OBSIDIAN_CLI": "/nonexistent/obsidian", "DEV_CLI_HOME": str(self.tmp / "home"),
               "DEV_CLI": "/nonexistent/dev-cli"}       # never the real dev-cli: it knows the real vaults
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

    def test_the_plugin_is_never_called_for_a_vault_below_the_top_of_the_repository(self):
        (self.repo / "work" / "a.md").write_text("changed\n")
        (self.repo / "personal" / "a.md").write_text("changed\n")
        v = vault_sync.load_vault_module(str(VAULT_PY))
        out = io.StringIO()
        with mock.patch.object(v, "sync") as plugin_sync, \
                mock.patch.object(vault_sync, "load_vault_module", return_value=v), contextlib.redirect_stdout(out):
            self.assertEqual(vault_sync.main([]), 0)
        plugin_sync.assert_not_called()
        self.assertIn("not the root of its git repository", out.getvalue())
        self.assertEqual(sorted(self.remote_files()), ["personal/a.md", "work/a.md"])
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        with mock.patch.object(vault_sync, "load_vault_module", return_value=v), contextlib.redirect_stdout(out):
            (self.repo / "work" / "a.md").write_text("again\n")
            self.assertEqual(vault_sync.main(["--no-fallback"]), 6)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "M work/a.md")


@unittest.skipUnless(VAULT_PY.exists(), "obsidian-vault plugin not next to this workflow")
class OneRepositoryPerVaultTest(unittest.TestCase):
    """Two vaults, each the root of its own repository; dev-cli (a fake here) names them."""

    def make_vault(self, name):
        remote = self.tmp / f"{name}.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
        vault = self.tmp / name
        subprocess.run(["git", "clone", "-q", str(remote), str(vault)], check=True, capture_output=True)
        git(vault, "config", "user.email", "t@example.invalid")
        git(vault, "config", "user.name", "t")
        git(vault, "checkout", "-q", "-b", "main")
        (vault / ".obsidian").mkdir()
        (vault / "a.md").write_text("a\n")
        git(vault, "add", "a.md")
        git(vault, "commit", "-q", "-m", "init")
        git(vault, "push", "-q", "-u", "origin", "main")
        return vault, remote

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.work, self.work_remote = self.make_vault("work")
        self.personal, self.personal_remote = self.make_vault("personal")
        self.dev_cli = self.tmp / "dev-cli"
        self.answer({"vaults": [{"name": "work", "path": str(self.work), "default": True},
                                {"name": "personal", "path": str(self.personal)},
                                {"name": "gone", "path": str(self.tmp / "gone")}]})
        env = {"OBSIDIAN_VAULT_PY": str(VAULT_PY), "OBSIDIAN_VAULT": str(self.work),
               "OBSIDIAN_CLI": "/nonexistent/obsidian", "DEV_CLI_HOME": str(self.tmp / "home"),
               "DEV_CLI": str(self.dev_cli)}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def answer(self, data, code=0):
        import json
        (self.tmp / "vault-info.json").write_text(json.dumps(data))
        self.dev_cli.write_text(f'#!/bin/sh\necho "$@" > "{self.tmp}/dev-cli-args"\n'
                                f'cat "{self.tmp}/vault-info.json"\nexit {code}\n')
        self.dev_cli.chmod(0o755)

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = vault_sync.main(list(argv))
        return code, out.getvalue().splitlines()

    def subjects(self, remote):
        return git(remote, "log", "--format=%s", "main").splitlines()

    def test_every_vault_is_synced_in_its_own_repository_one_line_each(self):
        (self.work / "w.md").write_text("w\n")
        (self.personal / "p.md").write_text("p\n")
        other_plugin = self.personal / ".obsidian" / "plugins" / "some-sync"
        other_plugin.mkdir(parents=True)
        (other_plugin / "data.json").write_text('{"token": "x"}')
        (other_plugin / "main.js").write_text("//")
        code, lines = self.run_main()
        self.assertEqual(code, 0, lines)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("work: fallback: git commit + push (1 file)"), lines)
        self.assertTrue(lines[1].startswith("personal: fallback: git commit + push"), lines)
        self.assertEqual((self.tmp / "dev-cli-args").read_text().split(), ["--kb", "vault-info", "--json"])
        self.assertEqual(git(self.work_remote, "show", "--name-only", "--format=", "main").splitlines(), ["w.md"])
        self.assertEqual(sorted(git(self.personal_remote, "show", "--name-only", "--format=", "main").splitlines()),
                         [".obsidian/plugins/some-sync/main.js", "p.md"])
        self.assertEqual(git(self.personal, "status", "--porcelain", "-uall"),
                         "?? .obsidian/plugins/some-sync/data.json")

    def test_a_repository_that_tracks_nothing_is_still_pulled_and_pushed(self):
        """As made by an Obsidian sync plugin: origin/main exists, the branch has no tracking configuration."""
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.work_remote), str(other)], check=True, capture_output=True)
        git(other, "config", "user.email", "o@example.invalid")
        git(other, "config", "user.name", "o")
        (other / "o.md").write_text("o\n")
        git(other, "add", "o.md")
        git(other, "commit", "-q", "-m", "other machine")
        git(other, "push", "-q")
        git(self.work, "config", "--unset", "branch.main.remote")
        git(self.work, "config", "--unset", "branch.main.merge")
        (self.work / "w.md").write_text("w\n")
        code, lines = self.run_main("--only-default")
        self.assertEqual(code, 0, lines)
        self.assertIn("pushed to origin/main", lines[0])
        subjects = self.subjects(self.work_remote)
        self.assertIn("dev-workflow fallback", subjects[0])
        self.assertEqual(subjects[1], "other machine")
        self.assertTrue((self.work / "o.md").is_file())
        self.assertEqual(git(self.work, "status", "--porcelain"), "")

    def test_a_conflict_in_one_repository_does_not_stop_the_other(self):
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.work_remote), str(other)], check=True, capture_output=True)
        git(other, "config", "user.email", "o@example.invalid")
        git(other, "config", "user.name", "o")
        (other / "a.md").write_text("remote\n")
        git(other, "commit", "-qam", "other machine")
        git(other, "push", "-q")
        (self.work / "a.md").write_text("local\n")
        (self.personal / "p.md").write_text("p\n")
        code, lines = self.run_main()
        self.assertEqual(code, 7)
        self.assertTrue(lines[0].startswith("work: "), lines)
        self.assertEqual((self.work / "a.md").read_text(), "local\n")
        self.assertEqual(self.subjects(self.work_remote)[0], "other machine")
        self.assertTrue(any(line.startswith("personal: fallback: git commit + push") for line in lines), lines)
        self.assertIn("dev-workflow fallback", self.subjects(self.personal_remote)[0])

    def test_without_dev_cli_only_the_default_vault(self):
        (self.work / "w.md").write_text("w\n")
        (self.personal / "p.md").write_text("p\n")
        for broken in (lambda: self.answer({}, code=3), lambda: self.dev_cli.write_text("#!/bin/sh\necho not json\n"),
                       lambda: self.dev_cli.unlink()):
            broken()
            code, lines = self.run_main()
            self.assertEqual(code, 0, lines)
            self.assertEqual(len(lines), 1)
            self.assertFalse(lines[0].startswith("work:"), lines)
        self.assertEqual(self.subjects(self.personal_remote), ["init"])
        self.assertEqual(git(self.personal, "status", "--porcelain"), "?? p.md")

    def test_only_default_and_the_plugin_for_a_vault_at_the_top(self):
        (self.personal / "p.md").write_text("p\n")
        code, lines = self.run_main("--only-default")
        self.assertEqual((code, len(lines)), (0, 1))
        self.assertEqual(self.subjects(self.personal_remote), ["init"])
        v = vault_sync.load_vault_module(str(VAULT_PY))
        seen = []
        with mock.patch.object(v, "sync", side_effect=lambda root, timeout: seen.append(root) or "synced: x"), \
                mock.patch.object(vault_sync, "load_vault_module", return_value=v):
            code, lines = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(seen, [os.path.realpath(self.work), os.path.realpath(self.personal)])
        self.assertEqual(lines, ["work: synced: x", "personal: synced: x"])


if __name__ == "__main__":
    unittest.main()
