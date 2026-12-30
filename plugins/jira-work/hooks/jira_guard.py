#!/usr/bin/env python3
"""PreToolUse hook (Bash, Read, Grep): Jira is written only through dev-cli, after the user confirmed.

- dev-cli --jira-tool log-work ... --confirm CODE  -> ask: Claude Code shows what will be written and the user
  approves or not (the dry run without --confirm sends nothing and is let through).
- dev-cli --jira-tool create-task --drafts IDS --confirm CODE -> ask, the same way (drafts, --plan, --list,
  --find-parent and --fields send nothing).
- a write to a Jira REST API by hand (curl/wget/httpie/python with POST, PUT, PATCH or DELETE on .../rest/api/
  or .../rest/agile/) -> deny: logging work goes through `dev-cli --jira-tool log-work`.
- reading a Jira token or password (a command naming JIRA_*TOKEN / JIRA_*PASSWORD, or reading ~/.dev-cli/.env)
  -> deny: dev-cli reads them itself, they never belong in the conversation.

- inside a subagent of this plugin (jira-reader, jira-parent-finder, work-evidence) -> deny every command that
  changes something: log-work / create-task plans and confirmations, --refresh, changes --mark-seen,
  exclude / include / sync / watch / leave / people changes, and git commands that change a repository.
  Subagents only read; the main conversation writes (rules/jira-safety.md).

The decision is printed as hook JSON on stdout; nothing printed means "no opinion". There is no switch to
turn this off (rules/jira-safety.md).
"""

import json
import re
import shlex
import sys

LOGWORK_RE = re.compile(r"--jira-tool(?:=|\s+)log-work\b")
CREATE_RE = re.compile(r"--jira-tool(?:=|\s+)create-task\b")
REST_RE = re.compile(r"/rest/(?:api|agile)/", re.I)
WRITE_RE = re.compile(
    r"(?:-X|--request)\s*['\"]?(?:POST|PUT|PATCH|DELETE)\b|--data(?:-raw|-binary|-urlencode)?\b|\s-d\s|\s-F\s|"
    r"--form\b|--json\b|--post-data|--post-file|--method[= ](?:POST|PUT|PATCH|DELETE)|"
    r"\bhttps?\s+(?:POST|PUT|PATCH|DELETE)\b|requests\.(?:post|put|patch|delete)\s*\(|"
    r"method\s*=\s*['\"](?:POST|PUT|PATCH|DELETE)['\"]|\.(?:post|put|patch|delete)\s*\(", re.I)
SUBAGENTS = ("jira-reader", "jira-parent-finder", "work-evidence")
SUBAGENT_WRITE_RE = re.compile(
    r"--jira-tool(?:=|\s+)(?:exclude|include|sync|watch)\b|"
    r"--jira-tool(?:=|\s+)(?:log-work|create-task)\b[^|;&]*--(?:plan|plan-id|confirm)\b|"
    r"--jira-tool(?:=|\s+)(?:leave|people)\b[^|;&]*--(?:add|remove|import)\b|"
    r"--mark-seen\b|--refresh\b|--install-timer\b|--remove-timer\b|--schedule\b|--jira-tool\s+--config\b|"
    r"\bgit\b[^|;&]*\s(?:fetch|pull|push|checkout|switch|commit|reset|merge|rebase|stash|cherry-pick|tag|"
    r"branch\s+-[dDmM]|clean|restore|am|apply)\b")
SECRET_RE = re.compile(r"\bJIRA_\w*(?:TOKEN|PASSWORD)\b")
ENV_FILE_RE = re.compile(r"(?:~|\$HOME|/home/[^/\s]+|/root)/\.dev-cli/\.env\b|\.dev-cli/\.env\b")
ENV_READERS = re.compile(r"\b(cat|less|more|head|tail|grep|egrep|rg|sed|awk|cut|strings|xxd|od|base64|cp|scp|"
                         r"python3?|perl|ruby|node|source|\.)\b")


def decision(kind, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


def option(words, name):
    for i, word in enumerate(words):
        if word == name and i + 1 < len(words):
            return words[i + 1]
        if word.startswith(name + "="):
            return word.split("=", 1)[1]
    return None


def check_log_work(command):
    if not LOGWORK_RE.search(command) or "--confirm" not in command:
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    plan = option(words, "--plan-id")
    if plan:
        what = f"kế hoạch #{plan}"
    else:
        what = " ".join(part for part in (option(words, "--issue"), option(words, "--time"), option(words, "--date"))
                        if part) or "một dòng"
        comment = option(words, "--comment")
        if comment:
            what += f' — "{comment[:200]}"'
    return decision("ask", f"GHI LÊN JIRA (log work) {what}. Chỉ đồng ý khi bạn đã đọc bảng kế hoạch và tự gõ "
                           "mã xác nhận; mỗi dòng sẽ được kiểm tra trùng trên Jira trước khi ghi.")


def check_create_task(command):
    if not CREATE_RE.search(command) or "--confirm" not in command:
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    drafts = option(words, "--drafts") or "?"
    return decision("ask", f"TẠO ISSUE TRÊN JIRA từ bản nháp #{drafts.replace(',', ', #')}. Chỉ đồng ý khi bạn đã đọc "
                           "bảng bản nháp và tự gõ mã xác nhận; mỗi bản nháp sẽ được dò trùng trên Jira trước khi tạo.")


def check_bash(command):
    found = check_log_work(command) or check_create_task(command)
    if found:
        return found
    if REST_RE.search(command) and WRITE_RE.search(command):
        return decision("deny", "Không ghi thẳng lên REST API của Jira. Log work đi qua "
                                "`dev-cli --jira-tool log-work`, tạo task đi qua `dev-cli --jira-tool create-task` "
                                "(bản nháp, mã xác nhận, chống trùng); dev-cli không có lệnh sửa issue khác.")
    if SECRET_RE.search(command):
        return decision("deny", "Không đọc hay in token/mật khẩu Jira. dev-cli tự đọc chúng từ ~/.dev-cli/.env; "
                                "cấu hình bằng `dev-cli --jira-tool --config` (người dùng tự chạy).")
    if ENV_FILE_RE.search(command) and ENV_READERS.search(command):
        return decision("deny", "~/.dev-cli/.env chứa token và mật khẩu (Jira, Telegram, git): không đọc file này. "
                                "Dùng lệnh dev-cli tương ứng, hoặc nhờ người dùng tự sửa file.")
    return None


def subagent_of(event):
    """The name of this plugin's subagent running the tool, or None (main conversation, other agents)."""
    name = str(event.get("agent_type") or event.get("agent_name") or "")
    short = name.split(":", 1)[1] if name.startswith("jira-work:") else name
    return short if short in SUBAGENTS else None


def check_subagent(agent, command):
    if SUBAGENT_WRITE_RE.search(command):
        return decision("deny", f"Subagent {agent} của jira-work chỉ được đọc. Lệnh thay đổi dữ liệu (log work, tạo "
                                "task, bản nháp, đánh dấu đã xem, bỏ qua, đồng bộ, git...) chỉ chạy ở cuộc trò "
                                "chuyện chính, khi người dùng yêu cầu.")
    return None


def check(event):
    tool = event.get("tool_name")
    args = event.get("tool_input") or {}
    if tool == "Bash":
        agent = subagent_of(event)
        if agent:
            found = check_subagent(agent, args.get("command") or "")
            if found:
                return found
        return check_bash(args.get("command") or "")
    if tool in ("Read", "Grep"):
        path = str(args.get("file_path") or args.get("path") or "")
        if path.rstrip("/").endswith(".dev-cli/.env") or (tool == "Grep" and SECRET_RE.search(str(args.get("pattern") or ""))):
            return decision("deny", "~/.dev-cli/.env chứa token và mật khẩu: không đọc file này. Dùng lệnh dev-cli "
                                    "tương ứng, hoặc nhờ người dùng tự sửa file.")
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
    result = check(event)
    if result:
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
