#!/usr/bin/env python3
"""Hooks of the dev-workflow workflow. One script, three events (``pre``, ``post``, ``start``).

pre (PreToolUse: Bash, Write, Edit, MultiEdit)
- A subagent (``agent_type`` set) never writes into a task folder of the vault, and never runs a
  ``dev-cli --workflow`` command that changes something. Subagents read; the main conversation writes.
- The agent never writes ``00-task.md``, ``3-log.md`` or ``_index.md`` by hand: dev-cli keeps them
  (``summary``, ``log``, ``step``...).
- The agent never writes a document the user changed and the agent has not read: ``dev-cli --workflow
  refresh`` runs first (it finds the user's changes), then the unseen list of dev-cli's state is read.
  Run ``dev-cli --workflow diff --doc <doc> --seen`` first.

post (PostToolUse)
- After ``git commit`` in a repository with an active task: ``dev-cli --workflow log --commit <hash>
  --quiet``. Nothing is printed, so it costs no tokens.
- After the agent wrote a document of a task (Write / Edit): ``dev-cli --workflow seen --doc <file>``, so
  the change is the agent's in the project's history, not the user's.

start (SessionStart)
- The current repository has an active task: one line of context naming it. Otherwise nothing.

Failures never stop the tool call (``post`` and ``start``): they go to ``<dev-cli home>/workflows/hook.log``.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DOCS = ("00-task.md", "3-log.md", "_index.md")
READ_ACTIONS = ("list", "validate", "doctor", "tasks", "template", "standards", "history")
WORKFLOW_RE = re.compile(r"\bdev-cli\b[^|;&]*--workflow(?:\s+|=)([a-z-]+)")
COMMIT_RE = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+|\s+--[a-z-]+=\S+)*\s+commit\b")
COMMIT_OUT_RE = re.compile(r"^\[[^\]\s]+(?: \(root-commit\))? ([0-9a-f]{7,40})\]", re.M)
TASK_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
RECENT_SECONDS = 120


def dev_cli_home():
    configured = os.environ.get("DEV_CLI_HOME", "").strip()
    return Path(configured).expanduser() if configured else Path.home() / ".dev-cli"


def note(text):
    try:
        path = dev_cli_home() / "workflows" / "hook.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass


def run(args, cwd=None, timeout=15):
    """Run a command quietly; returns (exit code, stdout). Never raises."""
    try:
        done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, f"{type(error).__name__}"
    if done.returncode != 0:
        note(f"{' '.join(args[:4])}...: exit {done.returncode}: {(done.stderr or '').strip()[:300]}")
    return done.returncode, done.stdout


def dev_cli(*args):
    exe = shutil.which("dev-cli")
    if exe is None:
        note("dev-cli is not on PATH")
        return 1, ""
    return run([exe, "--workflow", *args])


def decision(kind, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


def frontmatter(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    if not text.startswith("---\n"):
        return {}
    values = {}
    for line in text[4:text.find("\n---", 3)].split("\n"):
        key, sep, value = line.partition(":")
        if sep and key and not key.startswith(" "):
            values[key.strip()] = value.strip().strip('"')
    return values


def workflow_doc(file_path):
    """``{workflow, project, task, file}`` when the path is a document of a workflow task (or an index / project doc)."""
    if not file_path:
        return None
    path = Path(file_path).expanduser()
    if path.name in ("_index.md", "_project.md"):
        values = frontmatter(path)
        if values.get("workflow"):
            project = path.parent.name if path.name == "_project.md" else ""
            return {"workflow": values["workflow"], "project": project, "task": "", "file": path.name}
        return None
    for task_dir in (path.parent, path.parent.parent):
        marker = task_dir / "00-task.md"
        if TASK_DIR_RE.match(task_dir.name) and marker.is_file():
            values = frontmatter(marker)
            if values.get("workflow") and values.get("task") == task_dir.name:
                relative = path.relative_to(task_dir).as_posix()
                return {"workflow": values["workflow"], "project": task_dir.parent.name, "task": task_dir.name,
                        "file": relative}
    return None


def unseen_files(doc):
    try:
        state = json.loads((dev_cli_home() / "workflows" / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = state.get("projects", {}).get(f"{doc['workflow']}/{doc['project']}", {}).get("unseen", {})
    owner = doc["task"] or "_project"
    return [value for key, value in entries.items()
            if key.startswith(owner + "/") and value.get("file") == Path(doc["file"]).name]


def agent_of(event):
    return str(event.get("agent_type") or event.get("agent_name") or "")


# ---- pre ------------------------------------------------------------------------------------------------


def pre(event):
    tool = event.get("tool_name")
    args = event.get("tool_input") or {}
    agent = agent_of(event)
    if tool == "Bash":
        command = str(args.get("command") or "")
        match = WORKFLOW_RE.search(command)
        if agent and match and match.group(1) not in READ_ACTIONS:
            return decision("deny", f"Subagent {agent} chỉ được đọc: `dev-cli --workflow {match.group(1)}` thay đổi "
                                    "trạng thái task. Trả kết quả cho cuộc trò chuyện chính để nó ghi.")
        return None
    if tool not in ("Write", "Edit", "MultiEdit"):
        return None
    doc = workflow_doc(args.get("file_path"))
    if doc is None:
        return None
    if agent:
        return decision("deny", f"Subagent {agent} không ghi vào thư mục workflow trong vault. Trả nội dung (STATUS / "
                                "FILES / HUMAN) cho cuộc trò chuyện chính; nháp thì ghi ra thư mục tạm.")
    if doc["file"] in SCRIPT_DOCS:
        return decision("deny", f"{doc['file']} do dev-cli giữ: dùng `dev-cli --workflow summary | log | step | "
                                "repo add | refresh`, không sửa tay.")
    if doc["task"]:
        dev_cli("refresh", f"{doc['project']}/{doc['task']}")
    pending = unseen_files(doc)
    if pending:
        sections = ", ".join(pending[0].get("sections") or []) or "-"
        target = f"{doc['project']}/{doc['task']}" if doc["task"] else "<task>"
        return decision("deny", f"Người dùng đã sửa {doc['file']} ({sections}) mà agent chưa đọc. Chạy "
                                f"`dev-cli --workflow diff {target} --doc {doc['file']} --seen`, đọc phần sửa, "
                                "rồi mới ghi.")
    return None


# ---- post -----------------------------------------------------------------------------------------------


def _repo_dir(command, cwd):
    """``-C DIR`` of the git command, else a leading ``cd DIR &&``, else the event's cwd."""
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    base = Path(cwd or os.getcwd())
    for i, word in enumerate(words):
        if word == "cd" and i + 1 < len(words):
            base = (base / Path(words[i + 1]).expanduser()).resolve() if not words[i + 1].startswith("/") \
                else Path(words[i + 1])
        if word == "git":
            rest = words[i + 1:]
            for j, part in enumerate(rest):
                if part == "-C" and j + 1 < len(rest):
                    return (base / Path(rest[j + 1]).expanduser()).resolve() if not rest[j + 1].startswith("/") \
                        else Path(rest[j + 1])
                if part == "commit":
                    break
            return base
    return base


def _text(value):
    """Every string inside the tool response, one per line (stdout, stderr, output...)."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(_text(v) for v in value.values())
    if isinstance(value, list):
        return "\n".join(_text(v) for v in value)
    return ""


def _active(top):
    return (Path(top) / ".dev-cli" / "workflow" / "active.json").is_file()


def post_commit(event):
    command = str((event.get("tool_input") or {}).get("command") or "")
    if not COMMIT_RE.search(command) or "--dry-run" in command:
        return
    repo = _repo_dir(command, event.get("cwd"))
    code, top = run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"])
    top = top.strip()
    if code != 0 or not top or not _active(top):
        return
    found = COMMIT_OUT_RE.search(_text(event.get("tool_response")))
    rev = found.group(1) if found else None
    if rev is None:
        code, out = run(["git", "-C", top, "log", "-1", "--format=%H %ct"])
        parts = out.split()
        if code != 0 or len(parts) != 2 or time.time() - int(parts[1]) > RECENT_SECONDS:
            return
        rev = parts[0]
    dev_cli("log", "--commit", rev, "--repo", top, "--quiet")


def post_write(event):
    if agent_of(event):
        return
    doc = workflow_doc((event.get("tool_input") or {}).get("file_path"))
    if doc is None or not doc["task"] or doc["file"] in SCRIPT_DOCS or "/" in doc["file"]:
        return
    dev_cli("seen", f"{doc['project']}/{doc['task']}", "--doc", doc["file"])


def post(event):
    tool = event.get("tool_name")
    if tool == "Bash":
        post_commit(event)
    elif tool in ("Write", "Edit", "MultiEdit"):
        post_write(event)


# ---- start ----------------------------------------------------------------------------------------------


def start(event):
    code, top = run(["git", "-C", str(event.get("cwd") or os.getcwd()), "rev-parse", "--show-toplevel"])
    top = top.strip()
    if code != 0 or not top or not _active(top):
        return None
    try:
        active = json.loads((Path(top) / ".dev-cli" / "workflow" / "active.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    text = (f"Repo này đang có task {active.get('workflow', 'dev-workflow')} {active.get('project')}/"
            f"{active.get('task')}. Làm tiếp: /dev-workflow:run (bắt đầu bằng dev-cli --workflow show --brief).")
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}


def main(argv):
    mode = argv[1] if len(argv) > 1 else ""
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        if mode == "pre":
            result = pre(event)
        elif mode == "post":
            post(event)
            result = None
        elif mode == "start":
            result = start(event)
        else:
            result = None
    except Exception as error:  # a broken hook must not break the user's tool call
        note(f"{mode}: {type(error).__name__}: {error}")
        return 0
    if result:
        sys.stdout.write(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
