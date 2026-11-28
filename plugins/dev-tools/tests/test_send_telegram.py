"""send_telegram.py against a fake dev-cli that records its arguments: nothing reaches Telegram."""

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "telegram" / "scripts" / "send_telegram.py"

FAKE_DEV_CLI = """#!/bin/sh
printf '%s\\n' "$@" > "$(dirname "$0")/args"
case "$*" in *--message*) cat > "$(dirname "$0")/stdin" ;; esac
exit "${FAKE_EXIT:-0}"
"""


class SendTelegramTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "home").mkdir()
        fake = self.tmp / "dev-cli"
        fake.write_text(FAKE_DEV_CLI)
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        self.file = self.tmp / "report.md"
        self.file.write_text("hello\n")
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "DEV_CLI_HOME": str(self.tmp / "home"),
            "TELEGRAM_SEND_DEV_CLI": str(fake),
            "TELEGRAM_BOT_TOKEN": "x",
        }

    def run_script(self, *args, stdin=None, **env):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, text=True,
                              capture_output=True, env={**self.env, **env})

    def dev_cli_args(self):
        return (self.tmp / "args").read_text().split("\n")[:-1]

    def test_send_needs_yes(self):
        done = self.run_script("send", str(self.file))
        self.assertEqual(done.returncode, 2)
        self.assertFalse((self.tmp / "args").exists())

    def test_send_to_saved_group(self):
        done = self.run_script("send", str(self.file), "--yes", TELEGRAM_CHAT_ID="-100999888777")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.dev_cli_args(),
                         ["--send-telegram", "-f", "--path", str(self.file.resolve())])
        self.assertIn("sent.", done.stdout)

    def test_group_and_topic(self):
        done = self.run_script("send", str(self.file), "--yes", "--group", " -1001234567890 ",
                               "--topic", "7")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.dev_cli_args()[-4:], ["--group", "-1001234567890", "--topic", "7"])
        self.assertIn("(--group), topic 7", done.stdout)

    def test_group_username_for_a_message(self):
        done = self.run_script("message", "--yes", "--stdin", "--group", "@team_room",
                               stdin="Deploy xong\n")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.dev_cli_args(),
                         ["--send-telegram", "--message", "-", "-f", "--group", "@team_room"])
        self.assertEqual((self.tmp / "stdin").read_text(), "Deploy xong")

    def test_bad_group_is_refused_before_dev_cli(self):
        for bad in ("abc", "0", "@ab", "-100x"):
            done = self.run_script("send", str(self.file), "--yes", "--group", bad)
            self.assertEqual(done.returncode, 2, bad)
        self.assertFalse((self.tmp / "args").exists())

    def test_saved_topic_is_not_shown_with_group(self):
        done = self.run_script("check", str(self.file), "--group", "@team_room",
                               TELEGRAM_CHAT_ID="-100999888777", TELEGRAM_TOPIC_ID="5")
        self.assertIn("@tea…oom (--group)", done.stdout)
        self.assertNotIn("topic 5", done.stdout)
        done = self.run_script("check", str(self.file),
                               TELEGRAM_CHAT_ID="-100999888777", TELEGRAM_TOPIC_ID="5")
        self.assertIn("topic 5", done.stdout)

    def test_doctor_without_saved_group(self):
        done = self.run_script("doctor")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("needs --group", done.stdout)
        done = self.run_script("doctor", TELEGRAM_BOT_TOKEN="")
        self.assertEqual(done.returncode, 3)

    def test_dev_cli_failure_is_passed_through(self):
        done = self.run_script("send", str(self.file), "--yes", "--group", "@team_room", FAKE_EXIT="6")
        self.assertEqual(done.returncode, 6)
        self.assertIn("not confirmed as sent", done.stderr)


if __name__ == "__main__":
    unittest.main()
