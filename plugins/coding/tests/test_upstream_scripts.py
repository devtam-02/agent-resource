"""Runs the shell and node tests kept from upstream, one unittest per script.

The scripts sit beside this file in the folders they have upstream
(``claude-code/``, ``brainstorm-server/``...), so each still finds the plugin
two levels above itself. A script passes when it exits 0.

- A missing tool (``bash``, ``node``, ``git``, Graphviz ``dot``, the npm
  package ``ws``) skips the test with the reason.
- A test that starts the brainstorm server on localhost runs only when
  ``CODING_SERVER_TESTS=1``: nobody starts a server by running the default
  suite. An agent sets the switch only after the user agreed, in that
  conversation, to a server being started on their machine. Those tests
  need ``ws`` for three files: ``npm ci`` in ``brainstorm-server/`` (or
  ``NODE_PATH`` pointing at a folder that has it).
- Every script runs inside a container (a job object on Windows, a process
  group elsewhere). A process still alive when the script has ended is
  stopped, and the test fails naming how many were left.
"""

import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

from coding_scripts import BASH, DOT, GIT, NODE, process_runs, run_contained

TESTS = Path(__file__).resolve().parent
SERVER_SWITCH = "CODING_SERVER_TESTS"


class ContainerTest(unittest.TestCase):
    """The promise the server tests rely on: nothing a script started outlives it."""

    def test_a_clean_run_reports_nothing_left(self):
        code, output, left = run_contained([sys.executable, "-c", "print('done')"])
        self.assertEqual((code, output.strip(), left), (0, "done", 0))

    def test_a_process_left_behind_is_counted_and_stopped(self):
        sleeper = "import time; time.sleep(120)"
        parent = ("import subprocess, sys; "
                  "p = subprocess.Popen([sys.executable, '-c', %r]); print(p.pid)" % sleeper)
        started = time.monotonic()
        code, output, left = run_contained([sys.executable, "-c", parent])
        self.assertEqual(code, 0)
        # One on POSIX, two under a Windows venv (its python.exe is a launcher).
        self.assertGreaterEqual(left, 1)
        self.assertLess(time.monotonic() - started, 60, "did not wait for the sleeper")
        pid = int(output.strip())
        for _ in range(50):
            if not process_runs(pid):
                break
            time.sleep(0.1)
        self.assertFalse(process_runs(pid), "the process left behind still runs")

    def test_a_run_past_its_time_is_stopped(self):
        code, _, _ = run_contained([sys.executable, "-c", "import time; time.sleep(120)"], timeout=1)
        self.assertIsNone(code)


# --- the scripts ---------------------------------------------------------

def has_ws():
    """Can node load the npm package ``ws`` from the server tests' folder?"""
    if not NODE:
        return False
    done = subprocess.run([NODE, "-e", "require.resolve('ws')"], cwd=TESTS / "brainstorm-server",
                          stdin=subprocess.DEVNULL, capture_output=True)
    return done.returncode == 0


def missing(needs):
    """The reason this machine cannot run a script that needs ``needs``, or ``None``."""
    reasons = {
        "bash": (BASH, "bash not found (on Windows: the one of Git for Windows)"),
        "node": (NODE, "node not found"),
        "git": (GIT, "git not found"),
        "dot": (DOT, "Graphviz (dot) not found"),
    }
    for need in needs:
        if need == "ws":
            if not has_ws():
                return "npm package ws not found: run `npm ci` in plugins/coding/tests/brainstorm-server"
        elif not reasons[need][0]:
            return reasons[need][1]
    return None


class ScriptCase(unittest.TestCase):
    """Base: run one script of this folder and expect exit code 0."""

    def run_script(self, relative, needs=(), timeout=300):
        script = TESTS / relative
        self.assertTrue(script.is_file(), "%s is missing" % relative)
        runner = "node" if script.suffix == ".js" else "bash"
        reason = missing((runner,) + tuple(needs))
        if reason:
            self.skipTest(reason)
        program = NODE if runner == "node" else BASH
        code, output, left = run_contained([program, script.name], cwd=script.parent, timeout=timeout)
        tail = "\n".join(output.splitlines()[-40:])
        self.assertIsNotNone(code, "%s ran past %d seconds and was stopped\n%s" % (relative, timeout, tail))
        self.assertEqual(code, 0, "%s failed\n%s" % (relative, tail))
        self.assertEqual(left, 0, "%s left %d process(es) running; they were stopped" % (relative, left))


class OfflineScriptsTest(ScriptCase):
    """Scripts that read files and run the helper scripts; nothing listens on a port."""

    def test_executing_plans_scripts(self):
        self.run_script("claude-code/test-executing-plans-scripts.sh", needs=("git",))

    def test_sdd_workspace(self):
        self.run_script("claude-code/test-sdd-workspace.sh", needs=("git",))

    def test_worktree_path_policy(self):
        self.run_script("claude-code/test-worktree-path-policy.sh")

    def test_worktree_finishing_mechanics(self):
        self.run_script("claude-code/test-worktree-finishing-mechanics.sh", needs=("git",))

    def test_sdd_helper_paths(self):
        self.run_script("sdd-helper-paths/test-sdd-helper-paths.sh")

    def test_no_dev_files_in_skills(self):
        self.run_script("skill-layout/test-no-dev-files-in-skills.sh")

    def test_skill_size(self):
        self.run_script("skill-size/test-skill-size.sh")

    def test_find_polluter(self):
        self.run_script("systematic-debugging/test-find-polluter.sh")

    def test_render_graphs(self):
        self.run_script("writing-skills/test-render-graphs.sh", needs=("node", "dot"))

    def test_ws_protocol(self):
        self.run_script("brainstorm-server/ws-protocol.test.js")

    def test_helper(self):
        self.run_script("brainstorm-server/helper.test.js")

    def test_browser_launcher(self):
        self.run_script("brainstorm-server/browser-launcher.test.js")

    def test_start_server(self):
        # Runs start-server.sh with a stand-in for node: no server is started.
        self.run_script("brainstorm-server/start-server.test.sh")


@unittest.skipUnless(os.environ.get(SERVER_SWITCH) == "1",
                     "starts the brainstorm server on localhost: set %s=1 to run "
                     "(an agent asks the user first)" % SERVER_SWITCH)
class ServerScriptsTest(ScriptCase):
    """Scripts that start the brainstorm server on localhost and stop it again."""

    def test_auth(self):
        self.run_script("brainstorm-server/auth.test.js", needs=("ws",))

    def test_server(self):
        self.run_script("brainstorm-server/server.test.js", needs=("ws",))

    def test_lifecycle(self):
        self.run_script("brainstorm-server/lifecycle.test.js", needs=("ws", "bash"))

    def test_branding(self):
        self.run_script("brainstorm-server/branding.test.js")

    def test_stop_server(self):
        self.run_script("brainstorm-server/stop-server.test.sh", needs=("node",))

    def test_windows_lifecycle(self):
        self.run_script("brainstorm-server/windows-lifecycle.test.sh", needs=("node",), timeout=600)


if __name__ == "__main__":
    unittest.main()
