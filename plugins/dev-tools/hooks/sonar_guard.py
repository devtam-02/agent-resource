#!/usr/bin/env python3
"""PreToolUse hook (Bash): nothing is pushed to SonarQube, and no token goes on a command line, without the user.

- sonar.py scan ... --yes                          -> ask (the dry run without --yes only prints the plan)
- a direct analysis: mvn/mvnw ... sonar:sonar or sonar-maven-plugin, gradle/gradlew ... sonar|sonarqube,
  sonar-scanner                                     -> ask: it replaces what everyone sees on the server
- a token on the command line (-Dsonar.token=, -Dsonar.login=, sonar.password)         -> deny
- a call to a SonarQube Web API that changes something (issue transitions, assign, comments, project
  create/delete/rename, hotspot status, gate selection, settings, user tokens, task cancel)   -> deny

The decision is printed as hook JSON on stdout; nothing printed means "no opinion".
"""

import json
import re
import sys

SCAN_SCRIPT_RE = re.compile(r"\bsonar\.py\b[^|;&\n]*\bscan\b")
MAVEN_RE = re.compile(r"(?:^|[;&|(\s/])(?:mvn|mvnw)\b[^|;&\n]*(?:\bsonar:sonar\b|sonar-maven-plugin)")
GRADLE_RE = re.compile(r"(?:^|[;&|(\s/])(?:gradle|gradlew)\b[^|;&\n]*\s(?::?sonar|:?sonarqube)(?=\s|$|;|&|\|)")
SCANNER_RE = re.compile(r"(?:^|[;&|(\s/])sonar-scanner(?:\.sh|\.bat)?(?=\s|$|;|&|\|)")
TOKEN_ARG_RE = re.compile(r"-Dsonar\.(?:token|login|password)\s*=|\bsonar\.password\b", re.I)
WRITE_API_RE = re.compile(
    r"/api/(?:issues/(?:do_transition|assign|add_comment|edit_comment|delete_comment|set_\w+|bulk_change)"
    r"|projects/(?:create|delete|bulk_delete|update_key|update_visibility)"
    r"|hotspots/(?:change_status|assign|add_comment)"
    r"|qualitygates/(?:select|deselect|create|destroy|set_as_default|create_condition|update_condition|delete_condition)"
    r"|qualityprofiles/(?:add_project|remove_project|activate_rule|deactivate_rule|set_default)"
    r"|settings/(?:set|reset)|user_tokens/(?:generate|revoke)|ce/(?:cancel|cancel_all)"
    r"|project_branches/(?:delete|rename)|permissions/\w+|users/\w+|webhooks/(?:create|delete|update))", re.I)


def decision(kind, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


def check(command):
    if not command or "sonar" not in command.lower():
        return None
    if TOKEN_ARG_RE.search(command):
        return decision("deny", "Không đưa token SonarQube lên dòng lệnh (lộ trong ps và log): "
                                "dùng `sonar.py scan`, token đi qua biến môi trường.")
    if WRITE_API_RE.search(command):
        return decision("deny", "Lệnh này gọi API SonarQube có ghi (đổi trạng thái issue, xóa project, token...): "
                                "skill sonar chỉ đọc và chạy phân tích; việc này người dùng tự làm trên giao diện.")
    if SCAN_SCRIPT_RE.search(command):
        if re.search(r"(?:^|\s)--yes\b", command):
            return decision("ask", "Chạy phân tích SonarQube và đẩy kết quả lên server (thay kết quả mọi người "
                                   "đang thấy). Chỉ đồng ý khi kế hoạch vừa in ra đúng project, nhánh và lệnh.")
        return None
    if MAVEN_RE.search(command) or GRADLE_RE.search(command) or SCANNER_RE.search(command):
        return decision("ask", "Lệnh phân tích SonarQube trực tiếp: đẩy kết quả lên server. Nên dùng "
                               "`sonar.py scan` (in kế hoạch trước, token không nằm trên dòng lệnh).")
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
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    if payload.get("tool_name") != "Bash":
        return 0
    result = check(str(payload.get("tool_input", {}).get("command", "")))
    if result:
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
