#!/usr/bin/env python3
"""PreToolUse hook: the knowledge base changes only through `dev-cli --kb`, and only the user approves.

In a vault laid out as a knowledge base (folders ``00-Inbox`` ... ``08-System``):

- Edit / Write / MultiEdit / NotebookEdit of a note in the published folders (``02-Projects``, ``03-Areas``,
  ``04-Knowledge``, ``05-Resources``, ``06-Archives``) -> deny: a new note is a draft
  (`dev-cli --kb create-draft`), a change to a published note is a revising draft (`create-draft --revise`).
- The same on a configuration file (``08-System/kb.json``, ``02-Projects/<project>/kb-project.json``), the
  approval log (``08-System/approvals.jsonl``) or a template (``08-System/Templates/``) -> deny.
- A draft (``07-AI-Workspace/Pending-Review/``): the main conversation may edit it; a subagent may not.
- ``00-Inbox`` and ``01-Daily`` (the user's quick and daily notes), folders from before the layout, and the
  folders other tools own (workflows, code-changes, dev-ledger) are not this hook's business.
- Bash that writes into the published folders or those files (>, >>, tee, sed -i, cp, mv, rm, ...), and
  obsidian-vault's ``vault.py write|append|prop`` aimed at them -> deny.
- Bash `dev-cli --kb publish|reject|init-vaults|sync-templates ... --confirm CODE`, `dev-cli --kb reject`, and
  `dev-cli --kb config|project ... --capture on|off` -> ask: these are the user's decisions; Claude Code shows
  the command and the user approves once more. The dry runs (no ``--confirm``) pass.
- Bash `dev-cli --workflow onboard knowledge ... --yes` (a project gets its folder in the knowledge base) ->
  ask; a subagent -> deny. Without ``--yes`` it only prints the plan and passes.
- A subagent (``agent_type`` set) runs only the reading actions of `dev-cli --kb`.
- `dev-cli recall QUESTION` (passages from the notes, the task documents and the ledger) reads only: it passes,
  for a subagent too. Nothing is taken out of the command for it: what follows the question is still checked.

The user edits everything in Obsidian, outside Claude Code: a published note changed there goes back to
review by itself. Prints hook JSON on stdout; nothing printed means "no opinion". There is no switch to
turn it off.
"""

import json
import os
import re
import sys

LAYOUT = ("00-Inbox", "01-Daily", "02-Projects", "03-Areas", "04-Knowledge", "05-Resources", "06-Archives",
          "07-AI-Workspace", "08-System")
PUBLISHED = ("02-Projects", "03-Areas", "04-Knowledge", "05-Resources", "06-Archives")
DRAFTS = "07-AI-Workspace/Pending-Review"
OWN_FILES = ("08-System/kb.json", "08-System/approvals.jsonl")
TEMPLATES = "08-System/Templates"
PROJECT_FILE = "kb-project.json"

#: `dev-cli --kb <action>`
KB_RE = re.compile(r"\bdev-cli\b[^|;&]*?--kb\s+(?P<action>[a-z-]+)(?P<rest>[^|;&]*)")
READING = frozenset({"index", "search", "list", "read", "metadata", "related", "vault-info", "status", "validate", "audit", "changed",
                     "eval"})
#: Actions that read unless one of these options changes something.
READING_UNLESS = {"config": ("--capture", "--title", "--domain"),
                  "project": ("--capture", "--name", "--repo", "--source", "--domain"),
                  # `vectors` alone says where search by meaning stands; --build computes, and may download a model
                  "vectors": ("--build",)}
CONFIRM_RE = re.compile(r"\s--confirm[\s=]")
#: `dev-cli --workflow onboard knowledge ...`: a project joins the knowledge base
ONBOARD_RE = re.compile(r"\bdev-cli\b[^|;&]*?--workflow\s+onboard\s+knowledge\b(?P<rest>[^|;&]*)")
YES_RE = re.compile(r"\s--yes(?:\s|$)")
CAPTURE_RE = re.compile(r"\s--capture[\s=]+(on|off)\b")

_PUBLISHED_ALT = "|".join(re.escape(name) for name in PUBLISHED)
#: A path into a published folder, or one of the base's own files, anywhere in a command.
PROTECTED_IN_COMMAND = (rf"(?:{_PUBLISHED_ALT})/|08-System/(?:kb\.json|approvals\.jsonl|Templates/)")
SHELL_WRITE_RE = re.compile(
    rf">>?\s*['\"]?[^\s'\";&|]*(?:{PROTECTED_IN_COMMAND})"
    rf"|\btee\b[^|;&]*(?:{PROTECTED_IN_COMMAND})"
    rf"|\bsed\b[^|;&]*\s-i[^|;&]*(?:{PROTECTED_IN_COMMAND})"
    rf"|\b(?:cp|mv|rm|truncate|dd|install|rsync|ln|touch)\b[^|;&]*(?:{PROTECTED_IN_COMMAND})"
    rf"|\bpython3?\b[^|;&]*-c[^|;&]*(?:{PROTECTED_IN_COMMAND})[^|;&]*(?:write|open\([^)]*['\"][wa])")
#: obsidian-vault's script (``python3 "$V" write <note>``) aimed at a published folder or an own file.
VAULT_WRITE_RE = re.compile(
    rf"\bpython3?\b[^|;&]*\s(?:write|append|prop)\s+['\"]?(?:{PROTECTED_IN_COMMAND})")


def decision(kind, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


def agent_of(event):
    return str(event.get("agent_type") or event.get("agent_name") or "")


def place(path):
    """``(vault root, vault-relative path)`` when ``path`` is inside a knowledge-base vault, else None.

    The vault root is the folder holding the first layout folder of the path; it counts as a knowledge base
    when it has Obsidian's settings folder or the base's own ``08-System``.
    """
    parts = os.path.abspath(path).replace("\\", "/").split("/")
    for position, part in enumerate(parts):
        if part in LAYOUT and position > 0:
            root = "/".join(parts[:position]) or "/"
            if os.path.isdir(os.path.join(root, ".obsidian")) or os.path.isdir(os.path.join(root, "08-System")):
                return root, "/".join(parts[position:])
            return None
    return None


def check_edit(path, agent):
    found = place(path) if path else None
    if found is None:
        return None
    _, relative = found
    top = relative.split("/", 1)[0]
    name = relative.rsplit("/", 1)[-1]
    if relative in OWN_FILES or (top == "02-Projects" and name == PROJECT_FILE):
        return decision("deny", "File cấu hình và nhật ký phê duyệt của knowledge base chỉ đổi qua "
                                "`dev-cli --kb config` / `dev-cli --kb project` / `dev-cli --kb publish`.")
    if relative.startswith(TEMPLATES + "/"):
        return decision("deny", "Template trong vault do `dev-cli --kb sync-templates` chép từ agent-resource "
                                "(workflows/knowledge/templates/). Sửa bản nguồn, hoặc người dùng tự sửa trong Obsidian.")
    if relative.startswith(DRAFTS + "/"):
        if agent:
            return decision("deny", f"Subagent ({agent}) không ghi vào knowledge base: trả nội dung về cuộc trò "
                                    "chuyện chính, nơi đó tạo nháp bằng `dev-cli --kb create-draft`.")
        return None
    if top in PUBLISHED and name.endswith(".md"):
        return decision("deny", "Ghi chú đã xuất bản không sửa trực tiếp. Ghi chú mới: `dev-cli --kb create-draft "
                                "--vault <vault> --type <loại> --title ...`; sửa ghi chú đang có: `dev-cli --kb "
                                "create-draft --vault <vault> --revise <ghi chú>`. Người dùng duyệt rồi mới xuất bản "
                                "(hoặc tự sửa trong Obsidian).")
    return None


def _writes(action, rest):
    if action in READING:
        return False
    options = READING_UNLESS.get(action)
    if options is not None:
        return any(re.search(rf"\s{re.escape(option)}(?:[\s=]|$)", rest) for option in options)
    if action in ("sync-templates", "init-vaults"):
        return bool(CONFIRM_RE.search(rest + " "))
    return True


def check_bash(command, agent):
    onboard = ONBOARD_RE.search(command)
    if onboard and YES_RE.search(onboard.group("rest") + " "):
        if agent:
            return decision("deny", f"Subagent ({agent}) không onboard project vào knowledge base: đó là quyết "
                                    "định của người dùng, do cuộc trò chuyện chính thực hiện.")
        return decision("ask", "ONBOARD một project vào knowledge base: tạo thư mục 02-Projects/<project>/, file "
                               "cấu hình và một bản nháp overview. Chỉ đồng ý nếu đây là quyết định của bạn.")
    match = KB_RE.search(command)
    if match:
        action, rest = match.group("action"), match.group("rest") + " "
        if agent and _writes(action, rest):
            return decision("deny", f"Subagent ({agent}) chỉ chạy các lệnh đọc của `dev-cli --kb` (search, list, "
                                    "read, metadata, related, validate, status) và `dev-cli recall`. Việc ghi do "
                                    "cuộc trò chuyện chính làm.")
        confirmed = bool(CONFIRM_RE.search(rest))
        if action == "publish" and confirmed:
            return decision("ask", "XUẤT BẢN một ghi chú vào knowledge base. Chỉ đồng ý nếu chính bạn đã đọc bản "
                                   "nháp và đã gõ mã xác nhận cho đúng bản nháp này.")
        if action == "reject":
            what = "XÓA bản nháp" if re.search(r"\s--delete\b", rest) else "Trả bản nháp về draft"
            if confirmed or not re.search(r"\s--delete\b", rest):
                return decision("ask", f"{what} (reject). Chỉ đồng ý nếu đây là quyết định của bạn.")
        if action == "init-vaults" and confirmed:
            return decision("ask", "TÁCH vault thành work/ và personal/, chuyển thư mục và viết lại link. Chỉ đồng "
                                   "ý nếu vault đã đồng bộ sạch, Obsidian đã đóng, và chính bạn đã gõ mã xác nhận.")
        if action == "sync-templates" and confirmed:
            extra = " (--overwrite: THAY cả template bạn đã sửa trong vault)" if "--overwrite" in rest else ""
            return decision("ask", f"Chép template vào 08-System/Templates/ của vault{extra}. Chỉ đồng ý nếu chính "
                                   "bạn đã gõ mã xác nhận.")
        if action == "vectors" and re.search(r"\s--download(?:[\s=]|$)", rest):
            return decision("ask", "TẢI model tìm theo nghĩa từ mạng về máy (model mặc định khoảng 240 MB, bge-m3 "
                                   "khoảng 2,2 GB) rồi tính vector cho mọi đoạn. Chỉ đồng ý nếu bạn muốn tải.")
        capture = CAPTURE_RE.search(rest)
        if action in ("config", "project") and capture:
            scope = "cả vault" if action == "config" else "project"
            return decision("ask", f"Đặt công tắc capture = {capture.group(1)} cho {scope}: workflow được (on) "
                                   "hoặc không được (off) tự chuẩn bị nháp tri thức. Chỉ đồng ý nếu đây là lựa "
                                   "chọn của bạn.")
        return None
    if VAULT_WRITE_RE.search(command):
        return decision("deny", "Không ghi vào ghi chú đã xuất bản hay file của knowledge base bằng obsidian-vault: "
                                "dùng `dev-cli --kb create-draft` (ghi chú mới) hoặc `create-draft --revise` (sửa).")
    if SHELL_WRITE_RE.search(command):
        return decision("deny", "Không ghi thẳng vào thư mục tri thức đã xuất bản hay file của knowledge base bằng "
                                "lệnh shell: dùng `dev-cli --kb ...` (create-draft, create-draft --revise, config, project).")
    return None


def check(event):
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    agent = agent_of(event)
    if tool == "Bash":
        return check_bash(data.get("command") or "", agent)
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return check_edit(data.get("file_path") or data.get("notebook_path") or "", agent)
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
