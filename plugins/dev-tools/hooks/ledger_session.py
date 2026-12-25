#!/usr/bin/env python3
"""SessionStart and Stop hooks: a session that changed code leaves something in the ledger, or says why not.

start (SessionStart)
  ``dev-cli --ledger session-start --session <id>`` in the session's folder. dev-cli remembers where the
  repository stands (only when it has a ledger) and prints what the agent should have before it works: the
  lessons in force. What it prints becomes context of the session; nothing printed, nothing added.

stop (Stop)
  ``dev-cli --ledger session-check --session <id>``. dev-cli prints a question when the repository changed
  since the start and neither an entry nor a skip was written; it asks once in a session. The question
  becomes the reason the turn goes on: the agent adds an entry, runs ``dev-cli --ledger skip --reason ...``,
  or stops again. Never for a subagent, never when the turn already goes on because of a Stop hook.

All the judgement is dev-cli's; this file only passes the session id and the answer. A failure (no dev-cli,
a timeout, a bad answer) is one line in ``<dev-cli home>/state/ledger-hook.log`` and no opinion: a hook must
not stand in the user's way.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
TIMEOUT_SECONDS = 12
#: A context that grows with every session must stay small whatever dev-cli answers.
CONTEXT_MAX = 4000
REASON_MAX = 2000


def dev_cli_home():
    configured = os.environ.get("DEV_CLI_HOME", "").strip()
    return Path(configured).expanduser() if configured else Path.home() / ".dev-cli"


def note(text):
    try:
        path = dev_cli_home() / "state" / "ledger-hook.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass


def dev_cli(action, session, cwd):
    """stdout of ``dev-cli --ledger <action> --session <id>``, or "" on any failure. Never raises."""
    exe = shutil.which("dev-cli")
    if exe is None:
        note("dev-cli is not on PATH")
        return ""
    try:
        done = subprocess.run([exe, "--ledger", action, "--session", session], cwd=cwd or None,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=TIMEOUT_SECONDS, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, GIT_TERMINAL_PROMPT="0", PYTHONIOENCODING="utf-8"))
    except (OSError, subprocess.TimeoutExpired) as error:
        note(f"{action}: {type(error).__name__}")
        return ""
    if done.returncode != 0:
        note(f"{action}: exit {done.returncode}: {(done.stderr or '').strip()[:300]}")
        return ""
    return (done.stdout or "").strip()


def session_of(event):
    session = str(event.get("session_id") or "")
    return session if SESSION_RE.match(session) else ""


def folder_of(event):
    cwd = str(event.get("cwd") or "")
    return cwd if cwd and os.path.isdir(cwd) else ""


def is_subagent(event):
    return bool(event.get("agent_id") or event.get("agent_type") or event.get("agent_name"))


def start(event):
    session = session_of(event)
    if not session or is_subagent(event):
        return None
    text = dev_cli("session-start", session, folder_of(event))
    if not text:
        return None
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text[:CONTEXT_MAX]}}


def stop(event):
    session = session_of(event)
    if not session or is_subagent(event) or event.get("stop_hook_active"):
        return None
    text = dev_cli("session-check", session, folder_of(event))
    if not text:
        return None
    return {"decision": "block", "reason": text[:REASON_MAX]}


def main(argv):
    mode = argv[1] if len(argv) > 1 else ""
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(event, dict):
        return 0
    try:
        result = start(event) if mode == "start" else stop(event) if mode == "stop" else None
    except Exception as error:  # a broken hook must not break the session
        note(f"{mode}: {type(error).__name__}: {error}")
        return 0
    if result:
        sys.stdout.write(json.dumps(result))   # ASCII: the console encoding of a hook is not ours to choose
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
