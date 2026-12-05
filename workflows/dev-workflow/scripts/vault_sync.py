#!/usr/bin/env python3
"""Sync the Obsidian vault at the end of every dev-workflow request.

1. The normal way: obsidian-vault's ``vault.py sync``: bring the remote's new commits in first, then Git Vault
   Sync through the Obsidian CLI, waiting for the commit and the push.
2. When that fails for any reason but a conflict (Obsidian closed, no CLI, the plugin too slow, the command
   failed): pull the remote first (``vault.py pull``), then commit the vault's pending changes with git and push
   them, never forced.

Pulling never makes a conflict: it is worked out first, without touching any file, and when the remote and
this machine changed the same lines nothing is done (exit 7) and the options are printed for the user to pick
(``vault.py resolve --keep both|local|remote``).

Never stages the sync plugin's settings (``.obsidian/plugins/git-vault-sync/data.json`` holds a token), the
plugin's ``excludePaths`` or files whose name looks like a secret; never resolves a conflict; never force-pushes.

The vault may be a folder of a bigger repository (two vaults, ``work/`` and ``personal/``, in one repository):
git then works at the top of that repository, and the fallback commits every vault's changes.

Exit codes: 0 synced (or nothing to sync), 3 vault not configured, 6 not pushed (committed locally or
nothing committed), 7 conflict (nothing done).
"""

import argparse
import datetime
import fnmatch
import glob
import importlib.util
import os
import sys
import time

SECRET_NAMES = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*", "*credentials*",
                "*secret*", "*.token")
#: Never staged, at the top of the repository or in any vault below it (work/.obsidian/...).
NEVER_STAGE_PARTS = (".git/", ".obsidian/plugins/git-vault-sync/")
LOCK_WAIT = 15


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
    return any(("/" + path).find("/" + part) >= 0 for part in NEVER_STAGE_PARTS)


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
    code, _ = v.git(root, "push", "-q", timeout=120)
    if code:
        return 6, f"đã commit {committed or 'local'} nhưng git push lỗi ({reason}); thử lại sau hoặc mở Obsidian"
    head = v.git(root, "log", "-1", "--format=%h %s")[1]
    tail = f"; bỏ qua {len(skipped)} file: {', '.join(skipped[:5])}" if skipped else ""
    files = f"{len(paths)} file" if paths else "commit có sẵn"
    got = f"; {pulled.split(': ', 1)[1]}" if pulled.startswith("pull: đã kéo") else ""
    return 0, f"fallback: git commit + push ({files}), HEAD {head}, đã đẩy lên {upstream} (vì {reason}){got}{tail}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--timeout", type=int, default=None, help="seconds to wait for Git Vault Sync (default 90)")
    parser.add_argument("--no-fallback", action="store_true", help="only try Git Vault Sync")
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
    # Several vaults in one repository (work/, personal/): git works at the top of the repository.
    repo = v.git_root(root) if hasattr(v, "git_root") and v.is_git(root) else root
    try:
        print(v.sync(root, timeout))
        # The plugin commits the vault it runs in; what changed elsewhere in the repository is committed here.
        if args.no_fallback or repo == root or not v.pending(repo):
            return 0
        reason = "thay đổi ngoài vault đang mở"
    except v.VaultError as exc:
        if exc.code == 7 or args.no_fallback:
            print(str(exc))
            return exc.code
        reason = str(exc).split(":")[0][:80]
    code, line = fallback(v, repo, reason)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
