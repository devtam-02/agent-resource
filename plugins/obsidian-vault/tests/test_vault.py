import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import plugin_settings  # noqa: E402
import vault  # noqa: E402


def git(root, *args):
    subprocess.run(["git", "-C", root, *args], check=True, capture_output=True, text=True)


class VaultTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(os.path.join(self.tmp.name, "my-vault"))
        os.makedirs(os.path.join(self.root, ".obsidian", "plugins", "git-vault-sync"))
        self.home = os.path.join(self.tmp.name, "home")
        os.makedirs(self.home)
        env = {k: v for k, v in os.environ.items() if not k.startswith("OBSIDIAN_")}
        env.update({"OBSIDIAN_VAULT": self.root, "DEV_CLI_HOME": self.home,
                    "OBSIDIAN_BACKUP_DIR": os.path.join(self.tmp.name, "backups")})
        self.env = mock.patch.dict(os.environ, env, clear=True)
        self.env.start()
        plugin_settings._SETTINGS = None
        self.note("Welcome.md", "# Welcome\n")
        self.note("work/Meeting.md", textwrap.dedent("""\
            ---
            tags:
              - meeting
            status: open
            ---
            # Meeting

            ## Agenda
            - item one

            ## Notes
            Text about #project/alpha here.
            """))
        self.note("other/Meeting.md", "# Another meeting\n")
        self.note("work/Plan.md", "Links to [[Meeting]] and [[Missing note]].\n")

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def note(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def text(self, rel):
        with open(os.path.join(self.root, *rel.split("/")), encoding="utf-8") as fh:
            return fh.read()

    def run_cli(self, *argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(sys, "stdin", io.StringIO(stdin or "")):
            code = vault.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    # -- resolve and read

    def test_resolve_by_path_and_name(self):
        self.assertTrue(vault.resolve(self.root, "work/Meeting").endswith("work/Meeting.md"))
        self.assertTrue(vault.resolve(self.root, "Welcome").endswith("Welcome.md"))
        self.assertTrue(vault.resolve(self.root, "[[Plan|the plan]]").endswith("work/Plan.md"))
        with self.assertRaises(vault.VaultError) as ctx:
            vault.resolve(self.root, "Meeting")
        self.assertEqual(ctx.exception.code, 4)
        self.assertIn("other/Meeting.md", str(ctx.exception))

    def test_system_folders_are_never_read(self):
        self.note(".obsidian/plugins/git-vault-sync/data.json", '{"token": "secret"}')
        code, out, err = self.run_cli("read", ".obsidian/plugins/git-vault-sync/data.json")
        self.assertEqual(code, 2)
        self.assertNotIn("secret", out + err)
        code, out, _ = self.run_cli("search", "secret")
        self.assertEqual(code, 4)
        self.assertNotIn("secret\"", out)

    def test_read_section_and_props(self):
        code, out, _ = self.run_cli("read", "work/Meeting", "--section", "agenda")
        self.assertEqual(code, 0)
        self.assertIn("- item one", out)
        self.assertNotIn("Text about", out)
        code, out, _ = self.run_cli("read", "work/Meeting", "--props")
        props = json.loads(out.split("\n", 1)[1])
        self.assertEqual(props, {"tags": ["meeting"], "status": "open"})

    def test_search_and_filters(self):
        code, out, _ = self.run_cli("search", "about")
        self.assertEqual(code, 0)
        self.assertIn("work/Meeting.md", out)
        code, out, _ = self.run_cli("search", "meeting", "--tag", "project")
        self.assertIn("work/Meeting.md", out)
        self.assertNotIn("other/Meeting.md", out)
        code, out, _ = self.run_cli("list", "--prop", "status=open")
        self.assertIn("work/Meeting.md", out)
        self.assertNotIn("Welcome", out)

    def test_links_and_backlinks(self):
        code, out, _ = self.run_cli("links", "work/Plan")
        self.assertIn("Missing note  (no note yet)", out)
        code, out, _ = self.run_cli("links", "Welcome")
        self.assertIn("incoming links (0)", out)

    # -- write

    def test_write_never_overwrites_without_flag(self):
        code, out, _ = self.run_cli("write", "work/New note", "--stdin", "--prop", "status=draft", stdin="# New\n")
        self.assertEqual(code, 0)
        self.assertEqual(self.text("work/New note.md"), "---\nstatus: draft\n---\n# New\n")
        code, _, err = self.run_cli("write", "work/New note", "--stdin", stdin="other")
        self.assertEqual(code, 4)
        self.assertIn("not overwritten", err)
        code, out, _ = self.run_cli("write", "work/New note", "--stdin", "--overwrite", stdin="replaced")
        self.assertEqual(code, 0)
        self.assertEqual(self.text("work/New note.md"), "replaced\n")
        backups = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(self.tmp.name, "backups")) for f in fs]
        self.assertEqual(len(backups), 1)

    def test_write_rejects_bad_names_and_escapes(self):
        for name in ("../outside", ".obsidian/x", "a/.hidden", "bad:name", "q?", ".git/config"):
            code, _, _ = self.run_cli("write", name, "--stdin", stdin="x")
            self.assertEqual(code, 2, name)
        os.symlink(self.tmp.name, os.path.join(self.root, "link"))
        code, _, err = self.run_cli("write", "link/escaped", "--stdin", stdin="x")
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "escaped.md")))

    def test_inbox_for_bare_names(self):
        os.environ["OBSIDIAN_INBOX"] = "Inbox"
        plugin_settings._SETTINGS = None
        code, out, _ = self.run_cli("write", "Idea", "--stdin", stdin="text")
        self.assertEqual(code, 0)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "Inbox", "Idea.md")))

    def test_append_to_section_keeps_lists_and_next_heading(self):
        code, _, _ = self.run_cli("append", "work/Meeting", "--section", "Agenda", "--text", "- item two")
        self.assertEqual(code, 0)
        self.assertIn("- item one\n- item two\n\n## Notes", self.text("work/Meeting.md"))
        code, _, _ = self.run_cli("append", "work/Meeting", "--text", "Closing line.")
        self.assertTrue(self.text("work/Meeting.md").endswith("here.\n\nClosing line.\n"))
        code, _, err = self.run_cli("append", "work/Meeting", "--section", "Nope", "--text", "x")
        self.assertEqual(code, 4)
        code, _, _ = self.run_cli("append", "work/Meeting", "--section", "Actions", "--text", "- [ ] call", "--create")
        self.assertIn("## Actions\n\n- [ ] call\n", self.text("work/Meeting.md"))

    def test_auto_sync_hint(self):
        code, out, _ = self.run_cli("append", "Welcome", "--text", "x")
        self.assertNotIn("auto-sync", out)
        os.environ["OBSIDIAN_AUTO_SYNC"] = "on"
        plugin_settings._SETTINGS = None
        code, out, _ = self.run_cli("append", "Welcome", "--text", "y")
        self.assertIn("auto-sync: on", out)

    def test_append_create_missing_note(self):
        code, _, _ = self.run_cli("append", "journal/2026-11-17", "--text", "first", "--create")
        self.assertEqual(code, 0)
        self.assertEqual(self.text("journal/2026-11-17.md"), "first\n")
        code, _, _ = self.run_cli("append", "journal/nothing", "--text", "x")
        self.assertEqual(code, 4)

    def test_prop_edits_keep_other_lines(self):
        code, out, _ = self.run_cli("prop", "work/Meeting", "--set", "status=done", "--add", "tags=review",
                                    "--set", "title=A: B", "--unset", "missing")
        self.assertEqual(code, 0)
        text = self.text("work/Meeting.md")
        self.assertIn("tags:\n  - meeting\n  - review\nstatus: done\ntitle: \"A: B\"\n---\n# Meeting", text)
        self.run_cli("prop", "Welcome", "--list", "aliases=Home,Start")
        self.assertTrue(self.text("Welcome.md").startswith("---\naliases:\n  - Home\n  - Start\n---\n# Welcome"))
        self.run_cli("prop", "Welcome", "--unset", "aliases")
        self.assertEqual(self.text("Welcome.md"), "# Welcome\n")

    def test_headings_in_code_fences_are_ignored(self):
        self.note("code.md", "## Real\n```\n## fake\n```\nend\n")
        start, end = vault.find_section(self.text("code.md").splitlines(), "Real")
        self.assertEqual((start, end), (0, 5))

    def test_moment_format(self):
        import datetime
        day = datetime.date(2026, 3, 7)
        self.assertEqual(vault.moment_format("YYYY-MM-DD", day), "2026-03-07")
        self.assertEqual(vault.moment_format("[Nhật ký] YYYY/M/D", day), "Nhật ký 2026/3/7")

    # -- sync

    def make_git_vault(self):
        remote = os.path.join(self.tmp.name, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "t")
        with open(os.path.join(self.root, ".obsidian", "plugins", "git-vault-sync", "data.json"), "w") as fh:
            json.dump({"excludePaths": ".obsidian/workspace.json\n.obsidian/plugins/git-vault-sync/data.json",
                       "token": "secret-token"}, fh)
        git(self.root, "add", "--", "Welcome.md", "work", "other")
        git(self.root, "commit", "-q", "-m", "init")
        git(self.root, "remote", "add", "origin", remote)
        git(self.root, "push", "-q", "-u", "origin", "main")

    def fake_cli(self, body):
        path = os.path.join(self.tmp.name, "obsidian")
        with open(path, "w") as fh:
            fh.write("#!/bin/sh\n" + body + "\n")
        os.chmod(path, 0o755)
        os.environ["OBSIDIAN_CLI"] = path
        plugin_settings._SETTINGS = None
        return path

    def test_sync_waits_for_commit_and_push(self):
        self.make_git_vault()
        self.note("work/Plan.md", "changed\n")
        self.note(".obsidian/workspace.json", "{}")
        r = self.root
        self.fake_cli(f'echo "$@" > "{self.tmp.name}/args"\n'
                      f'git -C "{r}" add -- work >/dev/null && git -C "{r}" commit -qm sync && '
                      f'git -C "{r}" push -q origin main 2>/dev/null\necho "Executed: git-vault-sync:sync"')
        code, out, err = self.run_cli("sync", "--timeout", "5")
        self.assertEqual(code, 0, err)
        self.assertIn("synced: new commit", out)
        self.assertIn("pushed to the remote", out)
        with open(os.path.join(self.tmp.name, "args")) as fh:
            self.assertEqual(fh.read().split(), ["command", "id=git-vault-sync:sync", "vault=my-vault"])

    def make_two_vaults(self):
        """One repository, two vaults: <repo>/work (OBSIDIAN_VAULT) and <repo>/personal."""
        repo = os.path.realpath(os.path.join(self.tmp.name, "repo"))
        remote = os.path.join(self.tmp.name, "remote2.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True)
        for rel, text in (("work/a.md", "a\n"), ("personal/p.md", "p\n"), (".gitignore", "**/.obsidian/workspace.json\n")):
            path = os.path.join(repo, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        os.makedirs(os.path.join(repo, "work", ".obsidian", "plugins", "git-vault-sync"))
        os.makedirs(os.path.join(repo, "personal", ".obsidian"))
        with open(os.path.join(repo, "work", ".obsidian", "plugins", "git-vault-sync", "data.json"), "w") as fh:
            json.dump({"excludePaths": "scratch/\n.obsidian/plugins/git-vault-sync/data.json", "token": "t"}, fh)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.email", "t@example.com")
        git(repo, "config", "user.name", "t")
        git(repo, "add", "--", "work/a.md", "personal/p.md", ".gitignore")
        git(repo, "commit", "-q", "-m", "init")
        git(repo, "remote", "add", "origin", remote)
        git(repo, "push", "-q", "-u", "origin", "main")
        os.environ["OBSIDIAN_VAULT"] = os.path.join(repo, "work")
        plugin_settings._SETTINGS = None
        return repo

    def test_a_vault_below_the_top_of_its_repository(self):
        repo = self.make_two_vaults()
        work = os.path.join(repo, "work")
        self.assertEqual(vault.git_root(work), repo)
        self.assertEqual(vault.vault_prefix(repo, work), "work/")
        self.assertEqual(vault.vault_prefix(repo, repo), "")
        for rel in ("work/a.md", "work/scratch/tmp.md", "personal/p.md"):
            os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
            with open(os.path.join(repo, rel), "w") as fh:
                fh.write("changed\n")
        self.assertEqual(vault.excluded_paths(repo), ["work/scratch/", "work/.obsidian/plugins/git-vault-sync/data.json"])
        self.assertEqual(sorted(p for _, p in vault.pending(repo)), ["personal/p.md", "work/a.md"])
        self.assertEqual([p for _, p in vault.pending(repo, "work/")], ["work/a.md"])
        self.assertTrue(vault.never_stage("work/.obsidian/plugins/git-vault-sync/data.json"))
        self.assertTrue(vault.never_stage(".obsidian/plugins/git-vault-sync/data.json"))
        self.assertFalse(vault.never_stage("work/notes/git-vault-sync.md"))
        code, out, _ = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("work/a.md", out)
        self.assertIn("personal/p.md", out)
        code, out, _ = self.run_cli("doctor")
        self.assertIn("git root:", out)
        # the plugin needs .git in the vault: below a git root it is never called (it would make a second
        # repository in the vault and push everything twice); the caller syncs with git instead
        called = os.path.join(self.tmp.name, "called")
        self.fake_cli(f'touch "{called}"\necho "Executed: git-vault-sync:sync"')
        code, out, err = self.run_cli("sync", "--timeout", "5")
        self.assertEqual(code, 5)
        self.assertIn("not the root of its git repository", err)
        self.assertFalse(os.path.exists(called))
        self.assertEqual(sorted(p for _, p in vault.pending(repo)), ["personal/p.md", "work/a.md"])

    def test_another_vault_with_its_own_repository(self):
        """--vault: the personal vault, the root of its own repository, next to the one of OBSIDIAN_VAULT."""
        self.make_git_vault()
        other = os.path.realpath(os.path.join(self.tmp.name, "personal-notes"))
        remote = os.path.join(self.tmp.name, "personal.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True)
        os.makedirs(os.path.join(other, ".obsidian"))
        with open(os.path.join(other, "p.md"), "w") as fh:
            fh.write("p\n")
        git(other, "init", "-q", "-b", "main")
        git(other, "config", "user.email", "t@example.com")
        git(other, "config", "user.name", "t")
        git(other, "add", "--", "p.md")
        git(other, "commit", "-q", "-m", "init")
        git(other, "remote", "add", "origin", remote)
        git(other, "push", "-q", "-u", "origin", "main")
        with open(os.path.join(other, "p.md"), "w") as fh:
            fh.write("changed\n")
        self.note("work/Plan.md", "changed in the default vault\n")
        code, out, _ = self.run_cli("status", "--vault", other)
        self.assertEqual(code, 0)
        self.assertIn("p.md", out)
        self.assertNotIn("work/Plan.md", out)
        code, out, _ = self.run_cli("pull", "--check", "--vault", other)
        self.assertEqual(code, 0)
        os.environ["OBSIDIAN_VAULT_NAME"] = "my-vault"       # names the default vault only
        self.addCleanup(os.environ.pop, "OBSIDIAN_VAULT_NAME", None)
        self.fake_cli(f'echo "$@" > "{self.tmp.name}/args"\n'
                      f'git -C "{other}" add -- p.md >/dev/null && git -C "{other}" commit -qm sync && '
                      f'git -C "{other}" push -q origin main 2>/dev/null\necho "Executed: git-vault-sync:sync"')
        code, out, err = self.run_cli("sync", "--timeout", "5", "--vault", other)
        self.assertEqual(code, 0, err)
        self.assertIn("synced: new commit", out)
        with open(os.path.join(self.tmp.name, "args")) as fh:
            self.assertEqual(fh.read().split(), ["command", "id=git-vault-sync:sync", "vault=personal-notes"])
        self.assertEqual([p for _, p in vault.pending(self.root)], ["work/Plan.md"])     # the default vault: untouched
        code, _, err = self.run_cli("status", "--vault", os.path.join(self.tmp.name, "nowhere"))
        self.assertEqual(code, 3)

    def test_sync_times_out_when_nothing_is_committed(self):
        self.make_git_vault()
        self.note("work/Plan.md", "changed\n")
        self.fake_cli('echo "Executed: git-vault-sync:sync"')
        with mock.patch.object(vault.time, "sleep"):
            code, _, err = self.run_cli("sync", "--timeout", "0")
        self.assertEqual(code, 6)
        self.assertIn("work/Plan.md", err)

    # -- a git status that fails (Obsidian's sync plugin rewrites .git/index in place while it works)

    STATUS_ERROR = "fatal: .git/index: index file smaller than expected"

    def failing_status(self, fails):
        """Every ``git status`` fails like a half-written index while ``fails()`` is true; ``self.status_calls``
        counts them all."""
        real = subprocess.run
        self.status_calls = 0

        def run(cmd, *args, **kwargs):
            if isinstance(cmd, list) and cmd[:1] == ["git"] and "status" in cmd:
                self.status_calls += 1
                if fails():
                    return subprocess.CompletedProcess(cmd, 128, "", self.STATUS_ERROR + "\n")
            return real(cmd, *args, **kwargs)
        return mock.patch.object(vault.subprocess, "run", run)

    def test_a_failed_git_status_is_tried_again(self):
        self.make_git_vault()
        self.note("work/Plan.md", "changed\n")
        with self.failing_status(lambda: self.status_calls == 1), mock.patch.object(vault.time, "sleep"):
            self.assertEqual([p for _, p in vault.pending(self.root)], ["work/Plan.md"])
        self.assertEqual(self.status_calls, 2)

    def test_a_git_status_that_keeps_failing_is_an_error_not_a_clean_vault(self):
        self.make_git_vault()
        self.note("work/Plan.md", "changed\n")
        with self.failing_status(lambda: True), mock.patch.object(vault.time, "sleep"):
            for read in (vault.pending, vault.conflicts):
                with self.assertRaises(vault.VaultError) as ctx:
                    read(self.root)
                self.assertEqual(ctx.exception.code, 6)
                self.assertIn("index file smaller than expected", str(ctx.exception))
            self.assertEqual(self.status_calls, 2 * vault.STATUS_TRIES)
            code, _, err = self.run_cli("status")
        self.assertEqual(code, 6)
        self.assertIn("cannot read the vault's git status", err)

    def test_sync_keeps_waiting_while_the_status_cannot_be_read(self):
        self.make_git_vault()
        self.note("work/Plan.md", "changed\n")
        state = {"plugin": False, "failed": 0}

        def fails():
            if not state["plugin"]:
                return False
            state["failed"] += 1
            if state["failed"] <= 3 * vault.STATUS_TRIES:      # three reads of the waiting loop, every try
                return True
            if state["failed"] == 3 * vault.STATUS_TRIES + 1:   # the plugin is done: committed and pushed
                git(self.root, "add", "--", "work")
                git(self.root, "commit", "-q", "-m", "sync")
                git(self.root, "push", "-q", "origin", "main")
            return False

        def plugin(root):
            state["plugin"] = True
            return "git-vault-sync:sync"

        with self.failing_status(fails), mock.patch.object(vault.time, "sleep"), \
                mock.patch.object(vault, "run_sync_command", plugin):
            line = vault.sync(self.root, 30, poll=0)
        self.assertIn("synced: new commit", line)
        self.assertIn("pushed to the remote", line)
        self.assertEqual(vault.pending(self.root), [])

    def test_sync_never_says_synced_when_the_status_stays_unreadable(self):
        self.make_git_vault()
        self.note("work/Plan.md", "changed\n")
        state = {"plugin": False}

        def plugin(root):
            state["plugin"] = True
            return "git-vault-sync:sync"

        with self.failing_status(lambda: state["plugin"]), mock.patch.object(vault.time, "sleep"), \
                mock.patch.object(vault, "run_sync_command", plugin):
            with self.assertRaises(vault.VaultError) as ctx:
                vault.sync(self.root, 0, poll=0)
        self.assertEqual(ctx.exception.code, 6)
        self.assertIn("cannot read the vault's git status", str(ctx.exception))
        self.assertIn("index file smaller than expected", str(ctx.exception))
        self.assertEqual([p for _, p in vault.pending(self.root)], ["work/Plan.md"])

    def test_sync_says_the_plugin_ran_when_the_last_check_cannot_be_read(self):
        self.make_git_vault()
        state = {"plugin": False}

        def plugin(root):
            state["plugin"] = True
            return "git-vault-sync:sync"

        with self.failing_status(lambda: state["plugin"]), mock.patch.object(vault.time, "sleep"), \
                mock.patch.object(vault, "run_sync_command", plugin):
            with self.assertRaises(vault.VaultError) as ctx:
                vault.sync(self.root, 0, poll=0)
        self.assertEqual(ctx.exception.code, 6)
        self.assertTrue(str(ctx.exception).startswith("ran git-vault-sync:sync"), str(ctx.exception))
        self.assertIn("could not be checked", str(ctx.exception))

    def test_a_pull_that_stops_is_put_back_even_when_the_status_cannot_be_read(self):
        self.make_git_vault()
        self.other_machine({"Welcome.md": "# Welcome\nfrom the other machine\n"})
        self.note("Welcome.md", "# Welcome\nlocal edit\n")
        git(self.root, "commit", "-q", "-am", "local")
        real = vault.preview_pull

        def preview(root, fetch=True):      # the remote changed after the check: the pull meets the conflict itself
            return dict(real(root, fetch), conflicts=[])

        with self.failing_status(lambda: vault.operation_in_progress(self.root) == "rebase"), \
                mock.patch.object(vault.time, "sleep"), mock.patch.object(vault, "preview_pull", preview):
            with self.assertRaises(vault.VaultError) as ctx:
                vault.pull(self.root)
        self.assertEqual(ctx.exception.code, 6)
        self.assertIn("put back as it was", str(ctx.exception))
        self.assertIsNone(vault.operation_in_progress(self.root))
        self.assertIn("local edit", self.read("Welcome.md"))
        self.assertNotIn("<<<<<<<", self.read("Welcome.md"))

    def test_a_git_status_that_hangs_is_not_tried_again(self):
        self.make_git_vault()
        calls = []

        def git_env(root, *args, timeout=120):
            calls.append(args)
            return 1, "", "timeout"

        with mock.patch.object(vault, "git_env", git_env), mock.patch.object(vault.time, "sleep"):
            with self.assertRaises(vault.VaultError) as ctx:
                vault.porcelain(self.root)
        self.assertEqual(ctx.exception.code, 6)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("Obsidian syncing", str(ctx.exception))

    def test_the_status_error_starts_with_a_reason_that_can_be_quoted(self):
        self.make_git_vault()
        with self.failing_status(lambda: True), mock.patch.object(vault.time, "sleep"):
            with self.assertRaises(vault.VaultError) as ctx:
                vault.porcelain(self.root)
        self.assertEqual(str(ctx.exception).split(":")[0], "cannot read the vault's git status")
        self.assertIn("index file smaller than expected", str(ctx.exception))

    def test_sync_reports_obsidian_not_running(self):
        self.make_git_vault()
        self.fake_cli('echo "Error: unable to find Obsidian. Is it running?"; exit 1')
        code, _, err = self.run_cli("sync")
        self.assertEqual(code, 5)

    def test_sync_refuses_with_conflicts(self):
        self.make_git_vault()
        with mock.patch.object(vault, "conflicts", return_value=["work/Plan.md"]):
            self.fake_cli('touch "%s/ran"; echo Executed' % self.tmp.name)
            code, _, err = self.run_cli("sync")
        self.assertEqual(code, 7)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "ran")))

    # -- pull before commit/push, conflicts

    def other_machine(self, changes, message="other machine"):
        """Another clone of the vault commits ``changes`` ({path: text}) and pushes them."""
        other = os.path.join(self.tmp.name, "other")
        if not os.path.isdir(other):
            subprocess.run(["git", "clone", "-q", os.path.join(self.tmp.name, "remote.git"), other], check=True)
            git(other, "config", "user.email", "o@example.com")
            git(other, "config", "user.name", "o")
        for rel, text in changes.items():
            path = os.path.join(other, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", message)
        git(other, "push", "-q", "origin", "main")

    def read(self, rel):
        with open(os.path.join(self.root, *rel.split("/")), encoding="utf-8") as fh:
            return fh.read()

    def head(self):
        return subprocess.run(["git", "-C", self.root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout

    def test_pull_brings_remote_commits_in_before_anything_is_committed(self):
        self.make_git_vault()
        self.other_machine({"From other.md": "x\n"})
        self.note("Welcome.md", "# Welcome\nlocal edit\n")
        code, out, _ = self.run_cli("pull")
        self.assertEqual(code, 0)
        self.assertIn("pulled 1 commit", out)
        self.assertTrue(os.path.exists(os.path.join(self.root, "From other.md")))
        self.assertIn("local edit", self.read("Welcome.md"))          # still uncommitted, untouched
        self.assertIn(" M Welcome.md", subprocess.run(["git", "-C", self.root, "status", "--porcelain"],
                                                      capture_output=True, text=True).stdout)

    def test_same_note_different_places_is_no_conflict(self):
        self.make_git_vault()
        self.other_machine({"work/Meeting.md": self.read("work/Meeting.md").replace("- item one", "- item zero")})
        self.note("work/Meeting.md", self.read("work/Meeting.md").replace("Text about", "More text about"))
        code, out, _ = self.run_cli("pull", "--check")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_cli("pull")[0], 0)
        text = self.read("work/Meeting.md")
        self.assertIn("- item zero", text)
        self.assertIn("More text about", text)

    def test_a_conflict_changes_nothing_and_lists_the_options(self):
        self.make_git_vault()
        self.other_machine({"work/Plan.md": "remote line\n"})
        self.note("work/Plan.md", "local line\n")
        before = self.head()
        code, out, _ = self.run_cli("pull", "--check")
        self.assertEqual(code, 7)
        for word in ("work/Plan.md", "both", "local", "remote", "later", "vault.py resolve"):
            self.assertIn(word, out)
        code, _, err = self.run_cli("pull")
        self.assertEqual(code, 7)
        self.assertIn("options", err)
        self.assertEqual(self.head(), before)
        self.assertEqual(self.read("work/Plan.md"), "local line\n")
        self.assertEqual(subprocess.run(["git", "-C", self.root, "stash", "list"], capture_output=True,
                                        text=True).stdout, "")

    # -- a git stash create that fails (the commit of the local state the check compares with the remote)

    def failing_stash(self, fails, error=None):
        """Every ``git stash create`` fails like a half-written index while ``fails()`` is true;
        ``self.stash_calls`` counts them all."""
        real = subprocess.run
        self.stash_calls = 0

        def run(cmd, *args, **kwargs):
            if isinstance(cmd, list) and cmd[:1] == ["git"] and "stash" in cmd and "create" in cmd:
                self.stash_calls += 1
                if fails():
                    if error is not None:
                        raise error
                    return subprocess.CompletedProcess(cmd, 128, "", self.STATUS_ERROR + "\n")
            return real(cmd, *args, **kwargs)
        return mock.patch.object(vault.subprocess, "run", run)

    def conflicting_vault(self):
        """The remote and an uncommitted change here both rewrote work/Plan.md."""
        self.make_git_vault()
        self.other_machine({"work/Plan.md": "remote line\n"})
        self.note("work/Plan.md", "local line\n")

    def test_a_failed_stash_create_is_an_error_not_a_pull_without_conflict(self):
        self.conflicting_vault()
        before = self.head()
        with self.failing_stash(lambda: True), mock.patch.object(vault.time, "sleep"):
            code, out, err = self.run_cli("pull", "--check")
            self.assertEqual(code, 6, out + err)
            self.assertNotIn("would not conflict", out)
            self.assertIn("uncommitted changes", err)
            self.assertIn(self.STATUS_ERROR, err)
            code, out, err = self.run_cli("pull")
            self.assertEqual(code, 6, out + err)
        self.assertEqual(self.stash_calls, 2 * vault.STATUS_TRIES)
        self.assertEqual(self.head(), before)
        self.assertEqual(self.read("work/Plan.md"), "local line\n")

    def test_a_failed_stash_create_is_tried_again(self):
        self.conflicting_vault()
        with self.failing_stash(lambda: self.stash_calls == 1), mock.patch.object(vault.time, "sleep"):
            code, out, _ = self.run_cli("pull", "--check")
        self.assertEqual(code, 7, out)
        self.assertIn("work/Plan.md", out)
        self.assertEqual(self.stash_calls, 2)

    def test_a_stash_create_that_does_not_answer_is_not_tried_again(self):
        self.conflicting_vault()
        timeout = subprocess.TimeoutExpired(["git", "stash", "create"], 30)
        with self.failing_stash(lambda: True, error=timeout), mock.patch.object(vault.time, "sleep"):
            code, out, err = self.run_cli("pull", "--check")
        self.assertEqual(code, 6, out + err)
        self.assertIn("did not answer", err)
        self.assertEqual(self.stash_calls, 1)

    def test_the_local_state_is_head_when_nothing_is_uncommitted(self):
        self.make_git_vault()
        self.assertEqual(vault._local_state(self.root), "HEAD")
        self.note("work/Plan.md", "local line\n")
        self.assertRegex(vault._local_state(self.root), r"^[0-9a-f]{40,64}$")

    def stash_pop_conflict(self):
        """Unmerged files with no merge in progress (a stash put back on a changed file), the remote ahead."""
        self.make_git_vault()
        self.note("work/Plan.md", "stashed line\n")
        git(self.root, "stash")
        self.note("work/Plan.md", "committed line\n")
        git(self.root, "commit", "-qam", "here")
        subprocess.run(["git", "-C", self.root, "stash", "pop"], capture_output=True)
        self.other_machine({"From other.md": "x\n"})
        self.assertEqual(vault.conflicts(self.root), ["work/Plan.md"])
        self.assertIsNone(vault.operation_in_progress(self.root))

    def test_a_check_in_a_vault_with_unmerged_files_is_a_conflict_not_a_status_that_failed(self):
        self.stash_pop_conflict()
        code, out, err = self.run_cli("pull", "--check")
        self.assertEqual(code, 7, out + err)
        self.assertIn("work/Plan.md", err)
        self.assertNotIn("Is Obsidian syncing", err)

    def test_resolve_stops_on_unmerged_files_left_without_a_merge(self):
        self.stash_pop_conflict()
        before = self.head()
        code, out, err = self.run_cli("resolve", "--keep", "both")
        self.assertEqual(code, 7, out + err)
        self.assertIn("work/Plan.md", err)
        self.assertIn("no merge", err)
        self.assertEqual(self.head(), before)
        self.assertIn("<<<<<<<", self.read("work/Plan.md"))

    def test_a_merge_check_that_does_not_answer_is_an_error_not_a_pull_without_conflict(self):
        self.conflicting_vault()
        real = subprocess.run

        def run(cmd, *args, **kwargs):
            if isinstance(cmd, list) and cmd[:1] == ["git"] and "merge-tree" in cmd:
                raise subprocess.TimeoutExpired(cmd, 30)
            return real(cmd, *args, **kwargs)
        with mock.patch.object(vault.subprocess, "run", run):
            code, out, err = self.run_cli("pull", "--check")
        self.assertEqual(code, 6, out + err)
        self.assertNotIn("would not conflict", out)
        self.assertIn("cannot check the merge beforehand", err)

    def test_the_reason_quoted_is_git_s_error_not_a_warning_before_it(self):
        self.conflicting_vault()
        real = subprocess.run
        said = "warning: in the working copy of 'q.md', LF will be replaced by CRLF\n" + self.STATUS_ERROR + "\n"

        def run(cmd, *args, **kwargs):
            if isinstance(cmd, list) and cmd[:1] == ["git"] and "stash" in cmd and "create" in cmd:
                return subprocess.CompletedProcess(cmd, 1, "", said)
            return real(cmd, *args, **kwargs)
        with mock.patch.object(vault.subprocess, "run", run), mock.patch.object(vault.time, "sleep"):
            code, out, err = self.run_cli("pull", "--check")
        self.assertEqual(code, 6, out + err)
        self.assertIn(self.STATUS_ERROR, err)
        self.assertNotIn("LF will be replaced", err)

    def test_sync_pulls_first_and_stops_on_a_conflict_without_running_the_plugin(self):
        self.make_git_vault()
        self.other_machine({"work/Plan.md": "remote line\n"})
        self.note("work/Plan.md", "local line\n")
        self.fake_cli('touch "%s/ran"; echo Executed' % self.tmp.name)
        code, _, err = self.run_cli("sync", "--timeout", "1")
        self.assertEqual(code, 7)
        self.assertIn("options", err)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "ran")))

    def test_sync_pulls_first_then_the_plugin_pushes(self):
        self.make_git_vault()
        self.other_machine({"From other.md": "x\n"})
        self.note("work/Plan.md", "changed\n")
        r = self.root
        self.fake_cli(f'git -C "{r}" add -- work >/dev/null && git -C "{r}" commit -qm sync && '
                      f'git -C "{r}" push -q origin main 2>/dev/null\necho "Executed: git-vault-sync:sync"')
        code, out, err = self.run_cli("sync", "--timeout", "5")
        self.assertEqual(code, 0, err)
        self.assertIn("pulled 1 commit", out)
        self.assertIn("pushed to the remote", out)

    def test_sync_reports_a_pull_under_the_old_and_the_new_message(self):
        self.make_git_vault()
        for line in ("pull: pulled 2 commit(s)", "pull: đã kéo 2 commit(s)"):
            with mock.patch.object(vault, "pull", return_value=line), \
                    mock.patch.object(vault, "run_sync_command", return_value="git-vault-sync:sync"):
                code, out, err = self.run_cli("sync", "--timeout", "5")
            self.assertEqual(code, 0, err)
            self.assertIn("(pulled 2 commit(s))" if "pulled" in line else "(đã kéo 2 commit(s))", out)

    def test_resolve_keep_both_merges_every_line_and_commits(self):
        self.make_git_vault()
        self.other_machine({"work/Plan.md": "remote line\n", "New.md": "new\n"})
        self.note("work/Plan.md", "local line\n")
        code, out, err = self.run_cli("resolve", "--keep", "both")
        self.assertEqual(code, 0, err)
        text = self.read("work/Plan.md")
        self.assertIn("local line", text)
        self.assertIn("remote line", text)
        self.assertNotIn("<<<<<<<", text)
        self.assertTrue(os.path.exists(os.path.join(self.root, "New.md")))
        self.assertEqual(vault.conflicts(self.root), [])
        self.assertEqual(vault.operation_in_progress(self.root), None)
        ahead, behind, _ = vault.ahead_behind(self.root)
        self.assertEqual((behind, ahead > 0), (0, True))
        self.assertIn("vault.py sync", out)

    def test_resolve_local_and_remote_keep_the_other_side_in_the_backups(self):
        self.make_git_vault()
        self.other_machine({"work/Plan.md": "remote plan\n", "Welcome.md": "remote welcome\n"})
        self.note("work/Plan.md", "local plan\n")
        self.note("Welcome.md", "local welcome\n")
        code, out, err = self.run_cli("resolve", "--keep", "local", "--set", "Welcome.md=remote")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.read("work/Plan.md"), "local plan\n")
        self.assertEqual(self.read("Welcome.md"), "remote welcome\n")
        backups = os.path.join(self.tmp.name, "backups")
        saved = {os.path.relpath(os.path.join(d, f), backups).split(os.sep, 1)[1]
                 for d, _, files in os.walk(backups) for f in files}
        self.assertEqual(saved, {os.path.join("remote", "work", "Plan.md"), os.path.join("local", "Welcome.md")})

    def test_resolve_rejects_an_unknown_choice(self):
        self.make_git_vault()
        code, _, _ = self.run_cli("resolve", "--keep", "both", "--set", "a.md=mine")
        self.assertEqual(code, 2)

    def test_status_and_doctor_never_print_the_token(self):
        self.make_git_vault()
        code, out, _ = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("uncommitted changes (without the plugin's excludePaths): 0", out)
        code, out, _ = self.run_cli("doctor")
        self.assertIn("is not in the vault's .gitignore", out)
        self.assertNotIn("secret-token", out)


if __name__ == "__main__":
    unittest.main()
