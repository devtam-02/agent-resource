#!/usr/bin/env python3
"""PreToolUse hook: the ledger changes only through `dev-cli --ledger`, and lessons only with the user.

- Bash `dev-cli --ledger promote|retire ... --confirm CODE` -> ask: Claude Code shows the lesson; the user
  approves once more (the dry run without --confirm writes nothing and is let through).
- Bash `dev-cli --ledger add ... --global` -> ask: a write to the global ledger is pulled, committed and
  pushed to a public repository in the same command (promote / retire --global --confirm say so too).
- Bash `dev-cli --ledger push` -> ask: the global ledger lives in a public repository.
- Edit / Write / MultiEdit / NotebookEdit of a ledger file, and Bash commands that write one (>, >>, tee,
  sed -i, cp, mv, rm, truncate, dd) -> deny. A ledger file is `<...>/ledger/<skill>/{ledger,lessons,knowledge,
  knowledge.prev,skips}.md`: the project ledger (.dev-cli/ledger/), the installed global copy (~/.dev-cli/ledger/)
  and its source in agent-resource (ledger/); and every note under the vault's `dev-ledger/` (the project,
  whole-project and personal ledgers in Obsidian). People edit them with their own editor (Obsidian), outside
  Claude Code.
- Bash `dev-cli --ledger migrate|move ... --confirm CODE` -> ask: the ledger of a repository moves.
- Bash `vault.py write|append|prop ... dev-ledger/...` (obsidian-vault) -> deny: same rule as an Edit.
- Bash `dev-cli --ledger skip|session-start|session-check` from a subagent -> deny: what a session kept, or
  why nothing, is the main conversation's to say.

Prints hook JSON on stdout; nothing printed means "no opinion". There is no switch to turn it off.
"""

import json
import re
import sys

LEDGER_FILE_RE = re.compile(
    r"(^|[/\\])ledger[/\\][a-z0-9][a-z0-9-]{0,63}[/\\](ledger|lessons|knowledge|knowledge\.prev|skips)\.md$"
    r"|(^|[/\\])dev-ledger[/\\](.+[/\\])?[^/\\]+\.md$")
LEDGER_PATH_IN_COMMAND_RE = re.compile(
    r"(\.dev-cli/ledger\b|dev-ledger/|(?:^|[\s'\"=/])ledger/[a-z0-9][a-z0-9-]{0,63}/"
    r"(ledger|lessons|knowledge|knowledge\.prev|skips)\.md)")
SHELL_WRITE_RE = re.compile(
    r">>?\s*['\"]?[^\s'\";&|]*ledger/|\btee\b[^|;&]*ledger/|\bsed\b[^|;&]*\s-i[^|;&]*ledger/|"
    r"\b(cp|mv|rm|truncate|dd|install|rsync|ln)\b[^|;&]*ledger/|\bpython3?\b[^|;&]*-c[^|;&]*ledger/[^|;&]*"
    r"(write|open\([^)]*['\"][wa])", re.I)
DEV_CLI_LEDGER_RE = re.compile(r"\bdev-cli\b[^|;&]*--ledger\s+(?P<action>[a-z-]+)(?P<rest>[^|;&]*)")
SESSION_ACTIONS = ("skip", "session-start", "session-check")
GLOBAL_FLAG_RE = re.compile(r"\s--global(\s|$)")
#: obsidian-vault's script (``python3 "$V" write <note>``, ``vault.py append <note>``) aimed at dev-ledger/.
VAULT_WRITE_RE = re.compile(r"\bpython3?\b[^|;&]*\s(write|append|prop)\s+['\"]?[^\s'\"]*dev-ledger/")


def decision(kind, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


def check_edit(path):
    if path and LEDGER_FILE_RE.search(path.replace("\\", "/")):
        return decision("deny", "The ledger changes only through `dev-cli --ledger` (add, knowledge, promote, retire); "
                                "do not edit a ledger file by hand. The user edits it with an editor outside Claude Code.")
    return None


def check_bash(command, agent=""):
    match = DEV_CLI_LEDGER_RE.search(command)
    if match:
        action = match.group("action")
        if agent and action in SESSION_ACTIONS:
            return decision("deny", f"Subagent {agent} does not run `dev-cli --ledger {action}`: what the session kept, "
                                    "or why nothing, is for the main conversation to record.")
        if action == "add" and GLOBAL_FLAG_RE.search(match.group("rest")):
            return decision("ask", "Write an entry to the global ledger: this command pulls the newest version, commits "
                                   "and then PUSHES to agent-resource (a PUBLIC repo). Approve only if you asked for "
                                   "it, and the content holds no project, service or server name and no private data.")
        if action in ("promote", "retire") and re.search(r"\s--confirm[\s=]", command):
            text = re.search(r"--text[\s=]+(\"[^\"]*\"|'[^']*'|\S+)", command)
            scope = ("global (agent-resource, PUBLIC; the command will commit and push to git)" if "--global" in command
                     else "project")
            what = f" «{text.group(1).strip(chr(34) + chr(39))}»" if text else ""
            return decision("ask", f"Write a lesson to the {scope} ledger: {action}{what}. Approve only if you yourself "
                                   f"typed the confirmation code for exactly this change.")
        if action in ("migrate", "move") and re.search(r"\s--confirm[\s=]", command):
            target = re.search(r"--in-project[\s=]+(\S+)", command)
            where = f" into project {target.group(1)}" if target else " into the Obsidian vault"
            return decision("ask", f"Move the repo's ledger{where} ({action}). Approve only if you yourself typed the "
                                   f"confirmation code for exactly this.")
        if action == "push":
            return decision("ask", "Push the global ledger to agent-resource (a PUBLIC repo). Approve only if you "
                                   "asked for the push.")
        return None
    if VAULT_WRITE_RE.search(command):
        return decision("deny", "The ledger in the vault (dev-ledger/) changes only through `dev-cli --ledger ...`; do "
                                "not write it with obsidian-vault. The user edits it in Obsidian.")
    if LEDGER_PATH_IN_COMMAND_RE.search(command) and SHELL_WRITE_RE.search(command):
        return decision("deny", "Do not write into a ledger file with a shell command: use `dev-cli --ledger ...`.")
    return None


def check(event):
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    if tool == "Bash":
        return check_bash(data.get("command") or "",
                          str(event.get("agent_type") or event.get("agent_name") or ""))
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return check_edit(data.get("file_path") or data.get("notebook_path") or "")
    return None


def _utf8_stdio():
    """Claude Code talks UTF-8 on stdin / stdout. On Windows the streams default to the console's code page:
    a Vietnamese command then fails to decode, and a hook that fails lets the tool call through."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main():
    _utf8_stdio()
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    result = check(event) if isinstance(event, dict) else None
    if result:
        json.dump(result, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
