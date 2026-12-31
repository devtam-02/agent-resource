#!/usr/bin/env python3
"""Sync the user's Obsidian vaults at the end of every dev-workflow request.

Every vault is synced, one git repository after the other: the vault of ``OBSIDIAN_VAULT`` first, then the
other vaults of the knowledge base (``dev-cli --kb vault-info --json``; without dev-cli or without a knowledge
base, only the first). One line is printed for each repository. For each one:

1. The normal way: obsidian-vault's ``vault.py sync``: bring the remote's new commits in first, then Git Vault
   Sync through the Obsidian CLI, waiting for the commit and the push. Only for a vault that is the root of
   its own repository: below a git root the plugin is never called (it would make a second repository inside
   the vault and push everything twice).
2. When that fails for any reason but a conflict (Obsidian closed, no CLI, the vault not open, the plugin too
   slow, the command failed): pull the remote first (``vault.py pull``), then commit the pending changes with
   git and push them, never forced.

Pulling never makes a conflict: it is worked out first, without touching any file, and when the remote and
this machine changed the same lines nothing is done (exit 7) and the options are printed for the user to pick
(``vault.py resolve --keep both|local|remote``).

Never stages the settings of an Obsidian plugin (``.obsidian/plugins/*/data.json`` may hold a token), the sync
plugin's folder, its ``excludePaths`` or files whose name looks like a secret; never resolves a conflict; never
force-pushes.

Several vaults that are folders of one repository (``work/`` and ``personal/`` below one ``.git``) are synced
as that one repository, with git, at its top. A conflict in one repository does not stop the others.

Exit codes: 0 synced (or nothing to sync), 3 vault not configured, 6 not pushed (committed locally or
nothing committed), 7 conflict (nothing done in that repository). With several repositories: the worst one.
"""

import argparse
import datetime
import fnmatch
import glob
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

SECRET_NAMES = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*", "*credentials*",
                "*secret*", "*.token")
#: Never staged, at the top of the repository or in any vault below it (work/.obsidian/...).
NEVER_STAGE_PARTS = (".git/", ".obsidian/plugins/git-vault-sync/")
#: Settings of any Obsidian plugin: they may hold a token.
NEVER_STAGE_PATTERNS = ("*/.obsidian/plugins/*/data.json",)
LOCK_WAIT = 15
VAULT_INFO_TIMEOUT = 60
#: Start of vault.py's pull line when commits came in; the installed obsidian-vault may be the older one.
PULLED = ("pull: pulled", "pull: đã kéo")


def find_vault_py():
    explicit = os.environ.get("OBSIDIAN_VAULT_PY", "").strip()
    if explicit:
        return explicit
    claude = os.environ.get("CLAUDE_CONFIG_DIR", "").strip() or os.path.join(os.path.expanduser("~"), ".claude")
    patterns = (
        "plugins/cache/*/obsidian-vault/*/scripts/vault.py",
        "plugins/marketplaces/*/plugins/obsidian-vault/scripts/vault.py",
        "dev-cli/marketplace/plugins/obsidian-vault/scripts/vault.py",
    )
    found = [p for pattern in patterns for p in glob.glob(os.path.join(claude, pattern))]
    found = sorted(set(found), key=os.path.getmtime, reverse=True)
    return found[0] if found else ""


def load_vault_module(path):
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location("obsidian_vault_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def looks_secret(path):
    name = os.path.basename(path)
    return any(fnmatch.fnmatch(name.lower(), p) for p in SECRET_NAMES)


def never_stage(path):
    rooted = "/" + path
    return any(rooted.find("/" + part) >= 0 for part in NEVER_STAGE_PARTS) or \
        any(fnmatch.fnmatch(rooted, pattern) for pattern in NEVER_STAGE_PATTERNS)


def knowledge_vaults():
    """``[(name, folder)]`` of the knowledge base's vaults, as dev-cli knows them; [] when dev-cli is missing,
    fails or has none. ``DEV_CLI`` names another executable."""
    exe = os.environ.get("DEV_CLI", "").strip() or shutil.which("dev-cli")
    if not exe:
        return []
    try:
        done = subprocess.run([exe, "--kb", "vault-info", "--json"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=VAULT_INFO_TIMEOUT, stdin=subprocess.DEVNULL)
        data = json.loads(done.stdout) if done.returncode == 0 else {}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    found = []
    for item in data.get("vaults", []) if isinstance(data, dict) else []:
        if isinstance(item, dict) and item.get("path") and os.path.isdir(str(item["path"])):
            found.append((str(item.get("name") or os.path.basename(str(item["path"]))), str(item["path"])))
    return found


def repositories(v, root, others):
    """``[(label, repository top, the vault at that top or "")]``: the repository of ``root`` first, then those
    of the other vaults, each once. A folder in no repository stands for itself."""
    found = []
    names = {os.path.realpath(folder): name for name, folder in others}
    for folder in [root] + [folder for _, folder in others]:
        folder = os.path.realpath(folder)
        top = v.git_root(folder) if hasattr(v, "git_root") and v.is_git(folder) else folder
        label = names.get(folder) or os.path.basename(folder)
        for item in found:
            if item["top"] == top:
                item["labels"].append(label)
                item["vault"] = item["vault"] or (folder if folder == top else "")
                break
        else:
            found.append({"top": top, "labels": [label], "vault": folder if folder == top else ""})
    return [("+".join(dict.fromkeys(item["labels"])), item["top"], item["vault"]) for item in found]


def wait_for_lock(root):
    lock = os.path.join(root, ".git", "index.lock")
    deadline = time.monotonic() + LOCK_WAIT
    while os.path.exists(lock):
        if time.monotonic() >= deadline:
            return False
        time.sleep(1)
    return True


def fallback(v, root, reason):
    """Commit and push with git. ``root``: the top of the vault's repository. -> (exit code, one line)."""
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    if not v.is_git(root):
        return 6, f"chưa đồng bộ ({reason}); vault không phải git repo nên không tự commit được"
    if not wait_for_lock(root):
        return 6, f"chưa đồng bộ ({reason}); git của vault đang bận (index.lock) sau {LOCK_WAIT} giây"
    bad = v.conflicts(root)
    if bad:
        options = v.conflict_message(bad, "remote") if hasattr(v, "conflict_message") else ""
        return 7, "vault có conflict, không tự commit: " + ", ".join(bad) + ("\n" + options if options else "")
    pulled = ""
    if hasattr(v, "pull"):
        try:
            pulled = v.pull(root)
        except v.VaultError as exc:
            return exc.code, f"chưa đồng bộ ({reason}): {exc}"

    paths, skipped = [], []
    for _, path in v.pending(root):
        if never_stage(path) or looks_secret(path):
            skipped.append(path)
        else:
            paths.append(path)
    committed = ""
    if paths:
        for i in range(0, len(paths), 100):
            code, _ = v.git(root, "add", "-A", "--", *paths[i:i + 100])
            if code:
                return 6, f"chưa đồng bộ ({reason}); git add lỗi"
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        code, _ = v.git(root, "commit", "-q", "-m", f"vault sync {stamp} (dev-workflow fallback)")
        if code:
            return 6, f"chưa đồng bộ ({reason}); git commit lỗi"
        committed = v.git(root, "log", "-1", "--format=%h")[1]

    ahead, behind, upstream = v.ahead_behind(root)
    if upstream is None:
        note = f"đã commit {committed} ({len(paths)} file)" if committed else "không có gì để commit"
        return 6, f"{note} nhưng vault không có nhánh remote để đẩy ({reason})"
    v.git(root, "fetch", "-q", timeout=60)
    ahead, behind, upstream = v.ahead_behind(root)
    if behind and hasattr(v, "pull"):
        # The remote moved between the pull and the commit: the same check again, now on the commit.
        try:
            v.pull(root)
        except v.VaultError as exc:
            where = f"commit {committed} chỉ ở máy, chưa đẩy" if committed else "chưa đẩy"
            return exc.code, f"{where}: {exc}"
        ahead, behind, upstream = v.ahead_behind(root)
    elif behind:
        code, _ = v.git(root, "pull", "-q", "--rebase", "--autostash", timeout=120)
        if code or v.conflicts(root):
            v.git(root, "rebase", "--abort")
            where = f"commit {committed} chỉ ở máy" if committed else "các commit chỉ ở máy"
            return 7, f"remote có thay đổi không gộp tự động được: {where}, chưa đẩy; mở Obsidian để Git Vault Sync gộp"
        ahead, behind, upstream = v.ahead_behind(root)
    if not ahead:
        tail = f"; bỏ qua {len(skipped)} file: {', '.join(skipped[:5])}" if skipped else ""
        return 0, f"fallback: không có gì để đẩy ({reason}){tail}"
    # A repository made by an Obsidian sync plugin tracks nothing: name the remote branch then.
    target = ()
    if upstream != "@{u}" and "/" in upstream:
        remote, branch = upstream.split("/", 1)
        target = (remote, f"HEAD:refs/heads/{branch}")
    code, _ = v.git(root, "push", "-q", *target, timeout=120)
    if code:
        return 6, f"đã commit {committed or 'local'} nhưng git push lỗi ({reason}); thử lại sau hoặc mở Obsidian"
    head = v.git(root, "log", "-1", "--format=%h %s")[1]
    tail = f"; bỏ qua {len(skipped)} file: {', '.join(skipped[:5])}" if skipped else ""
    files = f"{len(paths)} file" if paths else "commit có sẵn"
    got = f"; {pulled.split(': ', 1)[1]}" if pulled.startswith(PULLED) else ""
    return 0, f"fallback: git commit + push ({files}), HEAD {head}, đã đẩy lên {upstream} (vì {reason}){got}{tail}"


def sync_one(v, top, vault, timeout, no_fallback):
    """One repository -> (exit code, line). ``vault``: the vault at its top ("" when its vaults lie below)."""
    if vault:
        try:
            return 0, v.sync(vault, timeout)
        except v.VaultError as exc:
            if exc.code == 7 or no_fallback:
                return exc.code, str(exc)
            reason = str(exc).split(":")[0][:80]
    elif no_fallback:
        return 6, "chưa đồng bộ: vault không phải gốc repo git của nó, plugin đồng bộ của Obsidian không được gọi"
    else:
        reason = "vault không phải gốc repo git của nó"
    return fallback(v, top, reason)


def worst(codes):
    for code in (7, 6):
        if code in codes:
            return code
    return next((code for code in codes if code), 0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--timeout", type=int, default=None, help="seconds to wait for Git Vault Sync (default 90)")
    parser.add_argument("--no-fallback", action="store_true", help="only try Git Vault Sync")
    parser.add_argument("--only-default", action="store_true", help="only the vault of OBSIDIAN_VAULT")
    args = parser.parse_args(argv)

    path = find_vault_py()
    if not path:
        print("không thấy obsidian-vault (scripts/vault.py): cài plugin obsidian-vault (dev-cli --agent-resource init)")
        return 3
    v = load_vault_module(path)
    try:
        root = v.vault_root()
    except v.VaultError as exc:
        print(str(exc))
        return exc.code
    timeout = args.timeout
    if timeout is None:
        raw = v.setting("OBSIDIAN_SYNC_TIMEOUT", "90")[0]
        timeout = int(raw) if str(raw).isdigit() else 90
    repos = repositories(v, root, [] if args.only_default else knowledge_vaults())
    codes = []
    for label, top, vault in repos:
        code, line = sync_one(v, top, vault, timeout, args.no_fallback)
        codes.append(code)
        print(f"{label}: {line}" if len(repos) > 1 else line)
    return worst(codes)


if __name__ == "__main__":
    sys.exit(main())
