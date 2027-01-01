#!/usr/bin/env python3
"""Read, write and sync the notes of an Obsidian vault.

Reading and writing work on the files directly, so Obsidian does not have to be running. Sync asks the
running Obsidian app, through its command line, to run the vault's sync plugin (default Git Vault Sync),
then waits until the changes are committed and pushed.

Settings (~/.dev-cli/.env, or the process environment):
  OBSIDIAN_VAULT          vault folder, the one holding .obsidian/. Required.
  OBSIDIAN_VAULT_NAME     vault name as Obsidian knows it. Default: the folder name
  OBSIDIAN_INBOX          folder for a new note given without a folder. Default: the vault root
  OBSIDIAN_CLI            Obsidian's command line (Settings > General > CLI). Default: obsidian
  OBSIDIAN_SYNC_COMMAND   Obsidian command id that syncs the vault. Default: git-vault-sync:sync
  OBSIDIAN_SYNC_TIMEOUT   seconds sync waits for the commit and the push. Default: 90
  OBSIDIAN_BACKUP_DIR     where --overwrite keeps the previous version. Default: ~/.cache/obsidian-vault/backups
  OBSIDIAN_AUTO_SYNC      on: write/append/prop print `auto-sync: on`, telling the agent to run sync. Default: off

  vault.py doctor | status [--vault FOLDER]
  vault.py list [FOLDER] [--recent N] [--tag T] [--prop K=V]
  vault.py search TEXT [--folder F] [--tag T] [--prop K=V] [--regex] [--case] [--limit N]
  vault.py read NOTE [--section HEADING] [--props] [--outline] [--max-lines N]
  vault.py links NOTE
  vault.py daily [--date YYYY-MM-DD]
  vault.py write NOTE (--stdin | --file F) [--prop K=V ...] [--overwrite]
  vault.py append NOTE (--stdin | --text T | --file F) [--section HEADING] [--create]
  vault.py prop NOTE [--set K=V] [--list K=A,B] [--add K=V] [--unset K]
  vault.py sync [--timeout N] [--no-wait] [--no-pull]
  vault.py pull [--check]
  vault.py resolve --keep both|local|remote [--set FILE=both|local|remote ...]

status, sync, pull and resolve take --vault FOLDER: another vault than the one of OBSIDIAN_VAULT. Each vault
is the root of its own git repository; sync never runs the Obsidian plugin for a vault below a git root.

NOTE is a path relative to the vault (folder/note.md, the .md may be left out) or a bare note name,
resolved like a wikilink. .obsidian/, .git/ and .trash/ are never read or written.

Exit codes: 0 ok, 2 usage or bad name, 3 vault not configured or not found, 4 note not found, ambiguous,
or already exists, 5 Obsidian not running or its CLI missing (nothing synced), 6 sync started but not
committed/pushed in time, the remote could not be reached, or the vault's git status or uncommitted
changes could not be read (Obsidian is writing its index: try again in a moment), 7 the vault has merge conflicts, or pulling
the remote would make some (nothing changed: `pull --check` lists them with the options, `resolve` applies the
user's choice).

Pull first: `sync` (and `pull`) fetches the remote and, when it has new commits, brings them in before the
local changes are committed and pushed. It first works out, without touching any file (`git merge-tree` of
the local state, uncommitted changes included, against the remote), whether that would conflict; when it
would, nothing is changed and the user picks one option per file: keep both versions, keep this machine's,
take the remote's, or leave it for later.
"""

import argparse
import contextlib
import datetime
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plugin_settings import dev_cli_env_path, setting  # noqa: E402

TEXT_EXT = (".md", ".txt", ".sql", ".csv", ".canvas", ".json", ".yaml", ".yml", ".xml", ".log")
SKIP_DIRS = {".obsidian", ".git", ".trash", "node_modules"}
BAD_CHARS = re.compile(r'[\\:*?"<>|#^\[\]\x00-\x1f]')
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
WIKILINK_RE = re.compile(r"(!?)\[\[([^\]|#^]*)(?:[#^][^\]|]*)?(?:\|[^\]]*)?\]\]")
MDLINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+\.md)(?:#[^)]*)?\)")
INLINE_TAG_RE = re.compile(r"(?:^|\s)#([\w/-]*[^\W\d_][\w/-]*)", re.UNICODE)
UNMERGED = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
SECRET_FILES = (".obsidian/plugins/git-vault-sync/data.json",)


class VaultError(Exception):
    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------- vault and paths

def vault_root(folder=None):
    """The vault to work in: ``folder`` (``--vault`` of sync, pull, status, resolve: another vault of the user,
    each vault being its own git repository), else the one of OBSIDIAN_VAULT."""
    if folder:
        root = os.path.realpath(os.path.expanduser(folder))
        if not os.path.isdir(root):
            raise VaultError(f"--vault is not a folder: {root}", 3)
        return root
    raw, source = setting("OBSIDIAN_VAULT")
    if not raw:
        raise VaultError(f"OBSIDIAN_VAULT is not configured (add OBSIDIAN_VAULT=<vault folder> to {dev_cli_env_path()})", 3)
    root = os.path.realpath(os.path.expanduser(raw))
    if not os.path.isdir(root):
        raise VaultError(f"OBSIDIAN_VAULT is not a folder: {root}", 3)
    return root


def is_default_vault(root):
    raw = setting("OBSIDIAN_VAULT")[0]
    return bool(raw) and os.path.realpath(os.path.expanduser(raw)) == os.path.realpath(root)


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def blocked(relpath):
    parts = relpath.replace("\\", "/").split("/")
    return any(p in SKIP_DIRS for p in parts) or ".." in parts


def inside(root, path):
    real = os.path.realpath(path)
    return real == root or real.startswith(root + os.sep)


def check_new_path(root, relpath):
    """Path of a note to create or change: inside the vault, not in a hidden system folder, portable name."""
    relpath = relpath.strip().replace("\\", "/").lstrip("/")
    if not relpath:
        raise VaultError("the note name is missing")
    if os.path.splitext(relpath)[1].lower() not in TEXT_EXT:
        relpath += ".md"
    if blocked(relpath):
        raise VaultError(f"no writing into .obsidian/, .git/, .trash/ or outside the vault: {relpath}")
    for part in relpath.split("/"):
        if not part or part.startswith(".") or BAD_CHARS.search(part) or part != part.strip() or part.endswith("."):
            raise VaultError(f"invalid name `{part}` in {relpath}: do not use \\ : * ? \" < > | # ^ [ ], "
                             "do not start with a dot, no space at the start or the end (use `-` instead)")
    path = os.path.join(root, *relpath.split("/"))
    existing = os.path.dirname(path)
    while not os.path.exists(existing):
        existing = os.path.dirname(existing)
    if not inside(root, existing) or (os.path.lexists(path) and not inside(root, path)):
        raise VaultError(f"the path leads outside the vault (symlink?): {relpath}")
    return path


def walk(root, folder=None, ext=TEXT_EXT):
    """Yield absolute paths of the files under the vault (or one folder of it), sorted, hidden folders skipped."""
    start = root
    if folder:
        folder = folder.strip("/")
        if blocked(folder):
            raise VaultError(f"system folders are not read: {folder}")
        start = os.path.join(root, *folder.split("/"))
        if not os.path.isdir(start) or not inside(root, start):
            raise VaultError(f"no folder {folder} in the vault", 4)
    for dirpath, dirnames, filenames in os.walk(start):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames):
            if name.lower().endswith(ext) and not name.startswith("."):
                yield os.path.join(dirpath, name)


def resolve(root, name):
    """An existing note from a vault-relative path or a bare name (like a wikilink)."""
    name = name.strip().replace("\\", "/").lstrip("/")
    if name.startswith("[[") and name.endswith("]]"):
        name = name[2:-2].split("|")[0].split("#")[0]
    if not name:
        raise VaultError("the note name is missing")
    if blocked(name):
        raise VaultError(f".obsidian/, .git/, .trash/ are not read: {name}")
    candidates = [name] if os.path.splitext(name)[1].lower() in TEXT_EXT else [name + ".md", name]
    for c in candidates:
        path = os.path.join(root, *c.split("/"))
        if os.path.isfile(path) and inside(root, path):
            return path
    if "/" in name:
        raise VaultError(f"no note {name}", 4)
    stem = name[:-3] if name.lower().endswith(".md") else name
    hits = [p for p in walk(root) if os.path.splitext(os.path.basename(p))[0].lower() == stem.lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise VaultError(f"no note named {name} (try: vault.py search \"{stem}\")", 4)
    raise VaultError("several notes with the same name, give the path:\n  " + "\n  ".join(rel(root, h) for h in hits), 4)


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def clean(text):
    """Drop terminal escape sequences and control characters (note content is data, printed as is)."""
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)", "", text)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = os.path.join(os.path.dirname(path), f".{os.path.basename(path)}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text if text.endswith("\n") else text + "\n")
    os.replace(tmp, path)


def backup(root, path):
    base, _ = setting("OBSIDIAN_BACKUP_DIR", "~/.cache/obsidian-vault/backups")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(os.path.expanduser(base), stamp, rel(root, path))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(path, dest)
    return dest


# ---------------------------------------------------------------- properties (YAML frontmatter)

def split_frontmatter(text):
    """-> (frontmatter lines without the --- fences, or None; body)."""
    if text.startswith("---\n") or text.startswith("---\r\n"):
        lines = text.splitlines(keepends=True)
        for i in range(1, len(lines)):
            if lines[i].rstrip("\r\n") in ("---", "..."):
                return [l.rstrip("\r\n") for l in lines[1:i]], "".join(lines[i + 1:])
    return None, text


def _scalar(raw):
    raw = raw.strip()
    if not raw:
        return None
    if raw[0] in "\"'" and raw[-1] == raw[0] and len(raw) >= 2:
        if raw[0] == '"':
            try:
                return json.loads(raw)
            except ValueError:
                return raw[1:-1]
        return raw[1:-1].replace("''", "'")
    if raw.startswith("[") and raw.endswith("]"):
        return [_scalar(x) for x in raw[1:-1].split(",") if x.strip()]
    return raw


def _entries(fm):
    """[(key, first line, end line exclusive)] of the top-level keys."""
    out, i = [], 0
    while i < len(fm):
        m = re.match(r"^([^\s#:][^:]*):(\s|$)", fm[i])
        if not m:
            i += 1
            continue
        j = i + 1
        while j < len(fm) and (fm[j].startswith((" ", "\t", "-")) or not fm[j].strip()):
            j += 1
        out.append((m.group(1).strip(), i, j))
        i = j
    return out


def parse_props(fm):
    props = {}
    for key, i, j in _entries(fm or []):
        value = fm[i].split(":", 1)[1]
        if value.strip():
            props[key] = _scalar(value)
        else:
            items = [l.strip()[1:].strip() for l in fm[i + 1:j] if l.strip().startswith("-")]
            props[key] = [_scalar(x) for x in items] if items else None
    return props


def yaml_scalar(value):
    if re.fullmatch(r"-?\d+(\.\d+)?|true|false|null", value):
        return value
    if (not value or value != value.strip() or value[0] in "!&*-?{}[]|>%@`,'\"#"
            or ": " in value or " #" in value or value.endswith(":")):
        return json.dumps(value, ensure_ascii=False)
    return value


def note_tags(props, body):
    tags = set()
    raw = props.get("tags") if props else None
    if isinstance(raw, str):
        raw = re.split(r"[,\s]+", raw)
    for t in raw or []:
        if t:
            tags.add(str(t).lstrip("#").lower())
    in_fence = False
    for line in body.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            tags.update(t.lower() for t in INLINE_TAG_RE.findall(line))
    return tags


def matches_filters(text, tag=None, prop=None):
    if not tag and not prop:
        return True
    fm, body = split_frontmatter(text)
    props = parse_props(fm)
    if tag:
        want = tag.lstrip("#").lower()
        if not any(t == want or t.startswith(want + "/") for t in note_tags(props, body)):
            return False
    if prop:
        key, _, want = prop.partition("=")
        have = props.get(key.strip())
        values = have if isinstance(have, list) else [have]
        if want:
            return any(str(v).lower() == want.strip().lower() for v in values if v is not None)
        return have is not None
    return True


def edit_props(text, sets=(), lists=(), adds=(), unsets=()):
    fm, body = split_frontmatter(text)
    fm = list(fm or [])

    def find(key):
        for k, i, j in _entries(fm):
            if k == key:
                return i, j
        return None

    def put(key, lines):
        span = find(key)
        if span:
            fm[span[0]:span[1]] = lines
        else:
            fm.extend(lines)

    for item in sets:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise VaultError(f"--set needs the form KEY=VALUE: {item}")
        put(key.strip(), [f"{key.strip()}: {yaml_scalar(value.strip())}"])
    for item in lists:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise VaultError(f"--list needs the form KEY=A,B: {item}")
        values = [v.strip() for v in value.split(",") if v.strip()]
        put(key.strip(), [f"{key.strip()}:"] + [f"  - {yaml_scalar(v)}" for v in values])
    for item in adds:
        key, sep, value = item.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise VaultError(f"--add needs the form KEY=VALUE: {item}")
        key, value = key.strip(), value.strip()
        current = parse_props(fm).get(key)
        values = current if isinstance(current, list) else ([] if current is None else [current])
        values = [str(v) for v in values if v is not None]
        if value not in values:
            values.append(value)
        put(key, [f"{key}:"] + [f"  - {yaml_scalar(v)}" for v in values])
    for key in unsets:
        span = find(key.strip())
        if span:
            del fm[span[0]:span[1]]
    if not fm:
        return body
    return "---\n" + "\n".join(fm) + "\n---\n" + body


# ---------------------------------------------------------------- sections

def heading_lines(lines):
    """[(index, level, title)] outside fenced code blocks."""
    out, in_fence = [], False
    for i, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        m = None if in_fence else HEADING_RE.match(line)
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def find_section(lines, heading):
    """-> (heading index, end index exclusive) of the first heading whose title matches."""
    want = heading.lstrip("#").strip().lower()
    heads = heading_lines(lines)
    for n, (i, level, title) in enumerate(heads):
        if title.lower() == want:
            end = len(lines)
            for j, lv, _ in heads[n + 1:]:
                if lv <= level:
                    end = j
                    break
            return i, end
    titles = ", ".join(t for _, _, t in heads[:15]) or "no heading at all"
    raise VaultError(f"no section `{heading}` (sections: {titles})", 4)


# ---------------------------------------------------------------- git

def git(root, *args, timeout=30):
    try:
        proc = subprocess.run(["git", "-C", root, *args], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return proc.returncode, proc.stdout.rstrip("\n")


def is_git(root):
    return git(root, "rev-parse", "--is-inside-work-tree")[1] == "true"


def git_root(root):
    """Top folder of the git repository holding the vault: the vault itself, or a folder above it when several
    vaults share one repository (``work/``, ``personal/``). ``root`` itself when it is in no repository.

    Every git command below runs there: git names files from the top of the repository."""
    code, out = git(root, "rev-parse", "--show-toplevel")
    return os.path.realpath(out) if code == 0 and out else root


def vault_prefix(repo, root):
    """``work/`` when the vault ``root`` is that folder of the repository ``repo``; "" when they are the same."""
    relative = os.path.relpath(os.path.realpath(root), os.path.realpath(repo)).replace(os.sep, "/")
    return "" if relative in (".", "") or relative.startswith("..") else relative + "/"


def _vault_prefixes(repo):
    """"" (a vault at the top of the repository) and every folder one level down that is a vault."""
    found = [""] if os.path.isdir(os.path.join(repo, ".obsidian")) else []
    try:
        names = sorted(os.listdir(repo))
    except OSError:
        names = []
    return found + [name + "/" for name in names if os.path.isdir(os.path.join(repo, name, ".obsidian"))]


def excluded_paths(repo):
    """excludePaths of Git Vault Sync (only that key is read from its settings file), for every vault of the
    repository, as paths from the top of the repository."""
    found = []
    for prefix in _vault_prefixes(repo):
        try:
            with open(os.path.join(repo, prefix, ".obsidian", "plugins", "git-vault-sync", "data.json"),
                      encoding="utf-8") as fh:
                raw = json.load(fh).get("excludePaths", "")
        except (OSError, ValueError, AttributeError):
            continue
        items = raw if isinstance(raw, list) else str(raw).splitlines()
        found += [prefix + x.strip() for x in items if x and x.strip()]
    return found


def is_excluded(path, patterns):
    for p in patterns:
        if p.endswith("/") and (path + "/").startswith(p):
            return True
        if path == p or fnmatch.fnmatch(path, p) or fnmatch.fnmatch(os.path.basename(path), p):
            return True
    return False


STATUS_TRIES = 5
STATUS_RETRY_WAIT = 0.3
STATUS_TIMEOUT = 30


def porcelain(root):
    """[(XY, path)] of git status, untracked included.

    A status that fails is never an empty list: "no change" would be read from it. Obsidian's sync plugin rewrites
    ``.git/index`` while it commits, and a status run in that moment ends with "index file smaller than expected".
    It is tried again a few times, then it is an error (code 6) that quotes git. A git that did not answer is not
    asked again: each try would wait its whole time.
    """
    code, out, err = 1, "", ""
    for attempt in range(STATUS_TRIES):
        if attempt:
            time.sleep(STATUS_RETRY_WAIT)
        code, out, err = git_env(root, "status", "--porcelain=v1", "-uall", "-z", timeout=STATUS_TIMEOUT)
        if not code or err == "timeout":
            break
    if code:
        # the text before the first colon is quoted alone by callers (the reason of a fallback): keep it whole
        if err == "timeout":
            raise VaultError("cannot read the vault's git status: git did not answer in "
                             f"{STATUS_TIMEOUT} seconds, or could not be started", 6)
        reason = (err.splitlines() or [f"exit {code}"])[0]
        raise VaultError("cannot read the vault's git status: is Obsidian syncing? try again in a moment. "
                         f"git says: {reason}", 6)
    items, parts, i = [], out.split("\0"), 0
    while i < len(parts):
        entry = parts[i]
        if len(entry) > 3:
            xy, path = entry[:2], entry[3:]
            items.append((xy, path))
            if xy[0] in "RC":
                i += 1
        i += 1
    return items


def pending(root, under=""):
    """Changes not committed yet, the sync plugin's excludePaths left out; ``under``: only below that folder."""
    patterns = excluded_paths(root)
    return [(xy, p) for xy, p in porcelain(root) if p.startswith(under) and not is_excluded(p, patterns)]


def conflicts(root):
    return [p for xy, p in porcelain(root) if xy in UNMERGED]


def ahead_behind(root):
    """-> (ahead, behind, upstream) or (None, None, None)."""
    upstream = "@{u}"
    code, _ = git(root, "rev-parse", "--verify", "--quiet", upstream)
    if code:
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1]
        upstream = f"origin/{branch}"
        if git(root, "rev-parse", "--verify", "--quiet", upstream)[0]:
            return None, None, None
    code, out = git(root, "rev-list", "--left-right", "--count", f"HEAD...{upstream}")
    if code or not out:
        return None, None, None
    ahead, behind = (int(x) for x in out.split())
    return ahead, behind, upstream


def upstream_args(upstream):
    """Arguments naming the remote branch for ``git pull`` / ``git push`` when the branch tracks nothing: a
    repository made by an Obsidian sync plugin has ``origin/<branch>`` and no tracking configuration.
    ``()`` when git knows the upstream itself."""
    if not upstream or upstream == "@{u}" or "/" not in upstream:
        return ()
    remote, branch = upstream.split("/", 1)
    return (remote, branch)


def mask_url(url):
    return re.sub(r"//[^/@\s]+@", "//***@", url)


# ---------------------------------------------------------------- commands

def cmd_doctor(args):
    root = vault_root()
    src = setting("OBSIDIAN_VAULT")[1]
    print(f"vault: {root}  ({'environment' if src == 'env' else dev_cli_env_path()})")
    print(f"name: {setting('OBSIDIAN_VAULT_NAME', os.path.basename(root))[0]}")
    print(f".obsidian/: {'yes' if os.path.isdir(os.path.join(root, '.obsidian')) else 'NO (is this the vault folder?)'}")
    notes = sum(1 for p in walk(root) if p.endswith(".md"))
    print(f"notes: {notes}")
    inbox = setting("OBSIDIAN_INBOX")[0]
    print(f"inbox: {inbox or '(vault root)'}")
    print(f"auto-sync: {setting('OBSIDIAN_AUTO_SYNC', 'off')[0]}")
    plugins = []
    try:
        with open(os.path.join(root, ".obsidian", "community-plugins.json"), encoding="utf-8") as fh:
            plugins = json.load(fh)
    except (OSError, ValueError):
        pass
    command = setting("OBSIDIAN_SYNC_COMMAND", "git-vault-sync:sync")[0]
    plugin_id = command.split(":", 1)[0]
    print(f"sync command: {command}  (plugin {plugin_id} {'enabled' if plugin_id in plugins else 'NOT enabled in the vault'})")
    cli = setting("OBSIDIAN_CLI", "obsidian")[0]
    exe = shutil.which(os.path.expanduser(cli))
    print(f"obsidian cli: {exe or f'`{cli}` not found (Settings > General > Command line interface, or OBSIDIAN_CLI)'}")
    if is_git(root):
        remote = git(root, "remote", "get-url", "origin")[1]
        print(f"git: {git(root, 'rev-parse', '--abbrev-ref', 'HEAD')[1]}  remote {mask_url(remote) or '(none yet)'}")
        repo = git_root(root)
        if vault_prefix(repo, root):
            print(f"git root: {repo}  (the vault is the folder {vault_prefix(repo, root)} of the repository; "
                  "sync commits the whole repository)")
        for f in SECRET_FILES:
            if os.path.exists(os.path.join(root, f)) and git(root, "check-ignore", "-q", f)[0] != 0 \
                    and git(root, "ls-files", "--error-unmatch", f)[0] != 0:
                print(f"warning: {f} (holds a token) is not in the vault's .gitignore yet; the plugin excludes it, "
                      "but a `git add -A` would commit it")
    else:
        print("git: the vault is not a git repo (sync cannot check the commit)")
    return 0


def cmd_status(args):
    root = vault_root(getattr(args, "vault", None))
    if not is_git(root):
        raise VaultError("the vault is not a git repo", 3)
    root = git_root(root)
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1]
    head = git(root, "log", "-1", "--format=%h %ad %s", "--date=format:%Y-%m-%d %H:%M")[1]
    ahead, behind, upstream = ahead_behind(root)
    print(f"branch {branch} · HEAD {head}")
    if upstream:
        print(f"against {upstream}: {ahead} commit(s) not pushed, {behind} commit(s) not pulled (as of the last fetch)")
    bad = conflicts(root)
    if bad:
        print(f"CONFLICT ({len(bad)}): " + ", ".join(bad))
    items = pending(root)
    print(f"uncommitted changes (without the plugin's excludePaths): {len(items)}")
    for xy, p in items[:30]:
        print(f"  {xy} {p}")
    if len(items) > 30:
        print(f"  ... and {len(items) - 30} more file(s)")
    return 7 if bad else 0


def cmd_list(args):
    root = vault_root()
    rows = []
    for path in walk(root, args.folder):
        text = None
        if args.tag or args.prop:
            if not path.endswith(".md"):
                continue
            text = read_text(path)
            if not matches_filters(text, args.tag, args.prop):
                continue
        st = os.stat(path)
        rows.append((st.st_mtime, st.st_size, rel(root, path)))
    if args.recent:
        rows = sorted(rows, reverse=True)[:args.recent]
    for mtime, size, path in rows[:args.limit]:
        print(f"{datetime.datetime.fromtimestamp(mtime):%Y-%m-%d %H:%M}  {size:>8}  {path}")
    if len(rows) > args.limit:
        print(f"... {len(rows) - args.limit} more file(s) (narrow with a folder, --tag, --prop or --limit)")
    if not rows:
        print("no note matches")
    return 0


def cmd_search(args):
    root = vault_root()
    flags = 0 if args.case else re.IGNORECASE
    try:
        pattern = re.compile(args.text if args.regex else re.escape(args.text), flags)
    except re.error as exc:
        raise VaultError(f"bad regex: {exc}") from None
    shown, files = 0, 0
    for path in walk(root, args.folder):
        relpath = rel(root, path)
        if relpath.lower().endswith(".excalidraw.md") and not pattern.search(relpath):
            continue
        try:
            text = read_text(path)
        except OSError:
            continue
        if args.tag or args.prop:
            if not path.endswith(".md") or not matches_filters(text, args.tag, args.prop):
                continue
        name_hit = bool(pattern.search(relpath))
        hits = [(n, line) for n, line in enumerate(text.splitlines(), 1) if pattern.search(line)]
        if not hits and not name_hit:
            continue
        files += 1
        if shown >= args.limit:
            continue
        print(f"{relpath}" + (f"  ({len(hits)} line(s))" if hits else "  (name matches)"))
        for n, line in hits[:args.per_file]:
            line = clean(line.strip())
            if len(line) > 200:
                m = pattern.search(line)
                start = max(0, (m.start() if m else 0) - 80)
                line = ("…" if start else "") + line[start:start + 200] + "…"
            print(f"  {n}: {line}")
        shown += 1
    if not files:
        print("nothing found")
        return 4
    if files > shown:
        print(f"... {files - shown} more matching file(s) (narrow with --folder, --tag, or raise --limit)")
    return 0


def cmd_read(args):
    root = vault_root()
    path = resolve(root, args.note)
    text = read_text(path)
    print(f"# file: {rel(root, path)}")
    fm, body = split_frontmatter(text)
    if args.props:
        print(json.dumps(parse_props(fm), ensure_ascii=False, indent=2))
        return 0
    lines = text.splitlines()
    if args.outline:
        for _, level, title in heading_lines(body.splitlines()):
            print("  " * (level - 1) + f"- {title}")
        return 0
    if args.section:
        start, end = find_section(lines, args.section)
        lines = lines[start:end]
    total = len(lines)
    for line in lines[:args.max_lines]:
        print(clean(line))
    if total > args.max_lines:
        print(f"... {total - args.max_lines} more line(s) (read on with --section, or raise --max-lines)")
    return 0


def _link_target(root, target, source):
    target = target.strip()
    if not target:
        return rel(root, source)
    try:
        return rel(root, resolve(root, target))
    except VaultError:
        return None


def cmd_links(args):
    root = vault_root()
    path = resolve(root, args.note)
    me = rel(root, path)
    text = read_text(path)
    out = []
    for m in WIKILINK_RE.finditer(text):
        out.append(("embed" if m.group(1) else "link", m.group(2).strip()))
    for m in MDLINK_RE.finditer(text):
        target = os.path.normpath(os.path.join(os.path.dirname(me), m.group(1))).replace(os.sep, "/")
        out.append(("md", target))
    print(f"# {me}")
    print(f"outgoing links ({len(out)}):")
    seen = set()
    for kind, target in out:
        if (kind, target) in seen:
            continue
        seen.add((kind, target))
        found = _link_target(root, target, path)
        print(f"  {kind:5} {target}" + (f" -> {found}" if found and found != target else "" if found else "  (no note yet)"))
    stem = os.path.splitext(os.path.basename(me))[0].lower()
    no_ext = os.path.splitext(me)[0].lower()
    back = []
    for other in walk(root, ext=(".md", ".canvas")):
        if other == path:
            continue
        body = read_text(other)
        for m in WIKILINK_RE.finditer(body):
            t = m.group(2).strip().lower()
            if t in (stem, no_ext, me.lower()):
                back.append(rel(root, other))
                break
        else:
            if any(me.lower().endswith(x.lower().lstrip("./")) for x in MDLINK_RE.findall(body)):
                back.append(rel(root, other))
    print(f"incoming links ({len(back)}):")
    for b in back:
        print(f"  {b}")
    return 0


MOMENT_TOKENS = [("YYYY", "%Y"), ("YY", "%y"), ("MMMM", "%B"), ("MMM", "%b"), ("MM", "%m"), ("DD", "%d"),
                 ("dddd", "%A"), ("ddd", "%a"), ("HH", "%H"), ("mm", "%M")]


def moment_format(fmt, day):
    out, i = [], 0
    while i < len(fmt):
        if fmt[i] == "[":
            j = fmt.find("]", i)
            if j < 0:
                raise VaultError(f"the date format cannot be read: {fmt}")
            out.append(fmt[i + 1:j])
            i = j + 1
            continue
        for token, code in MOMENT_TOKENS:
            if fmt.startswith(token, i):
                out.append(day.strftime(code))
                i += len(token)
                break
        else:
            if fmt[i] in "MDdHhmsWwQXxGgEeAaZz":
                if fmt[i] in "MD":
                    out.append(str(day.month if fmt[i] == "M" else day.day))
                    i += 1
                    continue
                raise VaultError(f"the date format `{fmt}` has a symbol not supported yet `{fmt[i]}`: give the note's path")
            out.append(fmt[i])
            i += 1
    return "".join(out)


def cmd_daily(args):
    root = vault_root()
    conf = {}
    try:
        with open(os.path.join(root, ".obsidian", "daily-notes.json"), encoding="utf-8") as fh:
            conf = json.load(fh)
    except (OSError, ValueError):
        pass
    day = datetime.date.fromisoformat(args.date) if args.date else datetime.date.today()
    name = moment_format(conf.get("format") or "YYYY-MM-DD", day)
    folder = (conf.get("folder") or "").strip("/")
    relpath = f"{folder}/{name}.md" if folder else f"{name}.md"
    exists = os.path.isfile(os.path.join(root, *relpath.split("/")))
    print(f"{relpath}  ({'exists' if exists else 'not there yet'})")
    template = conf.get("template")
    if template and not exists:
        print(f"template: {template} (Obsidian uses it when the note is made from the app; from the script, read the template, then write)")
    return 0


BLOCK_RE = re.compile(r"^\s*([-*+]\s|\d+[.)]\s|\|)")


def same_block(previous, first):
    """True when the appended text continues the list or table that ends the note or section."""
    a, b = BLOCK_RE.match(previous), BLOCK_RE.match(first)
    return bool(a and b and (a.group(1)[0] == "|") == (b.group(1)[0] == "|"))


def _content(args):
    if getattr(args, "text", None) is not None:
        return args.text.replace("\\n", "\n")
    if args.file:
        return read_text(args.file)
    if args.stdin:
        return sys.stdin.read()
    raise VaultError("the content is missing: --stdin, --file or --text")


def _target(root, note):
    note = note.strip().replace("\\", "/")
    inbox = setting("OBSIDIAN_INBOX")[0].strip("/")
    if "/" not in note.lstrip("/") and inbox:
        note = f"{inbox}/{note}"
    return check_new_path(root, note)


def auto_sync_hint():
    if setting("OBSIDIAN_AUTO_SYNC", "off")[0].strip().lower() in ("on", "true", "1", "yes"):
        print("auto-sync: on (run vault.py sync after the last write)")


def cmd_write(args):
    root = vault_root()
    path = _target(root, args.note)
    content = _content(args)
    if args.prop:
        content = edit_props(content, sets=args.prop)
    saved = None
    if os.path.exists(path):
        if not args.overwrite:
            raise VaultError(f"{rel(root, path)} already exists: not overwritten (use append, prop, another name, "
                             "or --overwrite when the user asks to replace the whole note)", 4)
        saved = backup(root, path)
    atomic_write(path, content)
    print(f"{'overwritten' if saved else 'created'}: {rel(root, path)}" + (f"  (old version: {saved})" if saved else ""))
    auto_sync_hint()
    return 0


def cmd_append(args):
    root = vault_root()
    try:
        path = resolve(root, args.note)
    except VaultError as exc:
        if exc.code != 4 or not args.create or "several notes" in str(exc):
            raise
        path = _target(root, args.note)
    content = _content(args).strip("\n")
    if not content.strip():
        raise VaultError("the content is empty")
    if not os.path.exists(path):
        heading = f"## {args.section}\n\n" if args.section else ""
        atomic_write(path, heading + content)
        print(f"created: {rel(root, path)}")
        auto_sync_hint()
        return 0
    text = read_text(path)
    lines = text.splitlines()
    if args.section:
        try:
            start, end = find_section(lines, args.section)
        except VaultError:
            if not args.create:
                raise
            lines += ["", f"## {args.section}", ""]
            start, end = len(lines) - 2, len(lines)
        while end > start + 1 and not lines[end - 1].strip():
            end -= 1
        new = content.split("\n")
        gap = [] if same_block(lines[end - 1], new[0]) else [""]
        tail = [""] if end < len(lines) and lines[end].strip() else []
        lines[end:end] = gap + new + tail
    else:
        while lines and not lines[-1].strip():
            lines.pop()
        new = content.split("\n")
        lines += ([] if not lines or same_block(lines[-1], new[0]) else [""]) + new
    atomic_write(path, "\n".join(lines))
    print(f"added {len(content.splitlines())} line(s) to {rel(root, path)}" + (f" (section {args.section})" if args.section else ""))
    auto_sync_hint()
    return 0


def cmd_prop(args):
    root = vault_root()
    path = resolve(root, args.note)
    if not path.endswith(".md"):
        raise VaultError("only .md notes have properties")
    if not (args.set or args.list or args.add or args.unset):
        fm, _ = split_frontmatter(read_text(path))
        print(json.dumps(parse_props(fm), ensure_ascii=False, indent=2))
        return 0
    text = read_text(path)
    new = edit_props(text, args.set, args.list, args.add, args.unset)
    if new == text:
        print(f"unchanged: {rel(root, path)}")
        return 0
    atomic_write(path, new)
    fm, _ = split_frontmatter(new)
    print(f"properties updated: {rel(root, path)}")
    print(json.dumps(parse_props(fm), ensure_ascii=False))
    auto_sync_hint()
    return 0


# ---------------------------------------------------------------- pull before commit/push, conflicts

LOCK_WAIT = 15
NEVER_STAGE = (".git/", ".obsidian/plugins/git-vault-sync/")
STRATEGIES = ("both", "local", "remote")
OPTIONS = (
    ("both", "keep both: merge the content of the two sides into the same note (no line is lost), review it later"),
    ("local", "keep the local version (the one on this machine); the remote version is saved in the backup folder"),
    ("remote", "take the remote version; the version on this machine is saved in the backup folder"),
    ("later", "later (nothing is done now): leave it as it is, resolve it yourself in Obsidian (Git Vault Sync) or decide later"),
)


def git_env(root, *args, timeout=120):
    """git with prompts off (a fetch must never wait for a password) -> (code, stdout, stderr)."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true", SSH_ASKPASS="true",
               GIT_SSH_COMMAND=os.environ.get("GIT_SSH_COMMAND", "ssh -o BatchMode=yes"))
    try:
        proc = subprocess.run(["git", "-C", root, *args], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout,
                              env=env, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return 1, "", "timeout"
    return proc.returncode, proc.stdout.rstrip("\n"), proc.stderr.strip()


def wait_for_lock(root, seconds=LOCK_WAIT):
    lock = os.path.join(root, ".git", "index.lock")
    deadline = time.monotonic() + seconds
    while os.path.exists(lock):
        if time.monotonic() >= deadline:
            raise VaultError(f"the vault's git is still busy (.git/index.lock) after {seconds} seconds: is Obsidian "
                             "syncing? run again later", 6)
        time.sleep(1)


def operation_in_progress(root):
    """'merge' / 'rebase' / None: an unfinished git operation in the vault."""
    gitdir = git(root, "rev-parse", "--absolute-git-dir")[1]
    if not gitdir:
        return None
    if os.path.isdir(os.path.join(gitdir, "rebase-merge")) or os.path.isdir(os.path.join(gitdir, "rebase-apply")):
        return "rebase"
    if os.path.exists(os.path.join(gitdir, "MERGE_HEAD")):
        return "merge"
    return None


def never_stage(path):
    """The sync plugin's settings (token) of any vault of the repository, and git's own folder."""
    return any(("/" + path).find("/" + part) >= 0 for part in NEVER_STAGE)


def stageable(root, items=None):
    """Pending paths that may be committed: never the sync plugin's settings (token), .git/ or secret names."""
    paths = []
    for _, path in (items if items is not None else pending(root)):
        name = os.path.basename(path).lower()
        if never_stage(path) or name in (".env",) or name.startswith(".env.") or \
                name.endswith((".pem", ".key", ".p12", ".pfx", ".token")) or "credential" in name or "secret" in name:
            continue
        paths.append(path)
    return paths


def _git_reason(err, code):
    """The line of git's stderr that says why it failed: its error, not a warning printed before it."""
    lines = [line.strip() for line in err.splitlines() if line.strip()]
    for wanted in (lambda line: line.startswith(("error:", "fatal:")), lambda line: not line.startswith("warning:")):
        for line in lines:
            if wanted(line):
                return clean(line)
    return clean(lines[0]) if lines else f"exit {code}"


def _stop_on_leftover_conflicts(root):
    """Conflicted files with no merge or rebase in progress (a stash put back on a file that changed): a pull
    cannot be checked there (`git stash create` always fails) and no choice of `resolve` fits them. -> VaultError 7.
    """
    bad = conflicts(root)
    if bad and operation_in_progress(root) is None:
        raise VaultError("the vault has conflicted files and no merge in progress (a stash put back on a file that "
                         "changed?), nothing was changed: " + ", ".join(bad[:20])
                         + (f" and {len(bad) - 20} more file(s)" if len(bad) > 20 else "")
                         + "\nin each file keep the lines wanted and remove the conflict markers (<<<<<<<, =======, "
                         ">>>>>>>), then `git -C <vault> add -- <file>`, and run again", 7)
    return bad


def _local_state(root):
    """A commit holding the local state, uncommitted tracked changes included, made without touching any file
    or ref (`git stash create`); HEAD when there is nothing uncommitted.

    A stash that fails is never HEAD: the check would compare the last commit alone with the remote and answer
    "no conflict" for a vault whose uncommitted changes do conflict. Like a status (see porcelain()), it is tried
    again a few times, then it is an error (code 6) that quotes git; a git that did not answer is not asked again.
    """
    code, out, err = 1, "", ""
    for attempt in range(STATUS_TRIES):
        if attempt:
            time.sleep(STATUS_RETRY_WAIT)
        code, out, err = git_env(root, "stash", "create", "vault.py pull --check", timeout=STATUS_TIMEOUT)
        if not code or err == "timeout":
            break
    if code:
        # the text before the first colon is quoted alone by callers (the reason of a fallback): keep it whole
        if err == "timeout":
            raise VaultError("cannot read the vault's uncommitted changes: git did not answer in "
                             f"{STATUS_TIMEOUT} seconds, or could not be started; nothing was pulled", 6)
        reason = _git_reason(err, code)
        raise VaultError("cannot read the vault's uncommitted changes: the pull could not be checked beforehand, "
                         "nothing was pulled. Is Obsidian syncing? try again in a moment. "
                         f"git says: {reason}", 6)
    return out.strip() or "HEAD"


def preview_pull(root, fetch=True):
    """What pulling the remote would do, nothing changed. -> dict(upstream, ahead, behind, incoming, conflicts)."""
    if fetch and git(root, "remote")[1]:
        code, _, err = git_env(root, "fetch", "--quiet")
        if code:
            raise VaultError(f"cannot fetch the vault's remote ({clean(err.splitlines()[-1]) if err else 'error'}): "
                             "nothing was pulled or pushed", 6)
    ahead, behind, upstream = ahead_behind(root)
    result = {"upstream": upstream, "ahead": ahead or 0, "behind": behind or 0, "incoming": [], "conflicts": []}
    if not upstream or not behind:
        return result
    base = git(root, "merge-base", "HEAD", upstream)[1]
    result["incoming"] = [p for p in git(root, "diff", "--name-only", base, upstream)[1].splitlines() if p]
    local = _local_state(root)
    code, out, err = git_env(root, "merge-tree", "--write-tree", "--name-only", "--no-messages", local, upstream)
    if err == "timeout":    # git_env's answer for a git that did not answer: code 1 too, and never "no conflict"
        raise VaultError("cannot check the merge beforehand: git did not answer in time, or could not be started; "
                         "nothing was pulled", 6)
    if code == 1 and out.strip():       # a conflict: the tree's id, then the files
        result["conflicts"] = [line for line in out.splitlines()[1:] if line.strip()]
    elif code:
        raise VaultError("cannot check the merge beforehand (git merge-tree, needs git 2.38+): nothing was pulled. "
                         f"git says: {_git_reason(err, code)}", 6)
    # A new file here and a file of the same name coming in: git would refuse to overwrite it.
    untracked = {p for xy, p in porcelain(root) if xy == "??"}
    result["conflicts"] += sorted(untracked & set(result["incoming"]) - set(result["conflicts"]))
    return result


def conflict_message(files, upstream):
    lines = [f"the remote ({upstream}) and this machine both changed {len(files)} file(s), a pull would conflict; "
             "nothing was changed: "
             + ", ".join(files[:20]) + (f" and {len(files) - 20} more file(s)" if len(files) > 20 else ""),
             "options (the user chooses, it can differ per file):"]
    lines += [f"  {i}. {name:<6} — {text}" for i, (name, text) in enumerate(OPTIONS, 1)]
    lines.append("apply: vault.py resolve --keep both|local|remote [--set <file>=local ...]")
    return "\n".join(lines)


#: Start of pull()'s line when commits came in, in English and as written before.
PULLED = ("pull: pulled", "pull: đã kéo")


def pull(root):
    """Bring the remote's new commits in before anything is committed or pushed. -> one line.

    Raises VaultError 7 (nothing changed) when that would conflict, 6 when the remote cannot be reached.
    """
    if not is_git(root):
        return "pull: the vault is not a git repo, skipped"
    wait_for_lock(root)
    bad = _stop_on_leftover_conflicts(root)
    if bad or operation_in_progress(root):
        raise VaultError("the vault is in the middle of a merge" + (": " + ", ".join(bad) if bad else "") +
                         "\n" + conflict_message(bad or ["(unfinished merge/rebase)"], "remote"), 7)
    info = preview_pull(root)
    if not info["upstream"]:
        return "pull: the vault has no remote branch yet, skipped"
    if not info["behind"]:
        return f"pull: already up to date with {info['upstream']}"
    if info["conflicts"]:
        raise VaultError(conflict_message(info["conflicts"], info["upstream"]), 7)
    wait_for_lock(root)
    code, _, err = git_env(root, "-c", f"core.hooksPath={os.devnull}", "pull", "--quiet", "--rebase", "--autostash",
                           "--no-edit", *upstream_args(info["upstream"]))
    unreadable = ""
    try:
        bad = conflicts(root)
    except VaultError as exc:
        # the list is read before the rebase is put back (it is gone after), but putting back never waits on it
        if exc.code != 6:
            raise
        bad, unreadable = [], str(exc)
    if code or bad:
        stopped = operation_in_progress(root) == "rebase"
        if stopped:
            git(root, "rebase", "--abort")
        if stopped and unreadable:
            raise VaultError("the pull stopped halfway (put back as it was); the files in conflict could not be "
                             "listed: " + unreadable, 6)
        if not bad:
            # git refused for another reason than a conflict: nothing to choose, nothing pushed
            raise VaultError("cannot pull the remote (put back as it was): " + clean(err)[:200], 6)
        raise VaultError("the pull stopped halfway (put back as it was): " + ", ".join(bad) +
                         "\n" + conflict_message(bad, info["upstream"]), 7)
    if unreadable:
        raise VaultError(f"pulled {info['behind']} commit(s) from {info['upstream']}, but the result could not be "
                         "checked: " + unreadable, 6)
    return f"pull: pulled {info['behind']} commit(s) from {info['upstream']} ({len(info['incoming'])} file(s))"


def _backup_dir():
    base, _ = setting("OBSIDIAN_BACKUP_DIR", "~/.cache/obsidian-vault/backups")
    return os.path.join(os.path.expanduser(base), datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-conflict")


def _stage_blob(root, stage, path):
    """Bytes of one side of a conflicted file (1 base, 2 local, 3 remote), or None when that side deleted it."""
    try:
        proc = subprocess.run(["git", "-C", root, "show", f":{stage}:{path}"], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout if proc.returncode == 0 else None


def _keep_copy(backups, path, data, side):
    if data is None:
        return None
    dest = os.path.join(backups, side, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as fh:
        fh.write(data)
    return dest


def _write_bytes(root, path, data):
    full = os.path.join(root, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as fh:
        fh.write(data)


def _union(base, local, remote):
    """Both sides of a text file, every line kept (git merge-file --union). None for binary files."""
    if any(b and b"\0" in b for b in (base, local, remote)):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        names = []
        for name, data in (("local", local), ("base", base or b""), ("remote", remote)):
            path = os.path.join(tmp, name)
            with open(path, "wb") as fh:
                fh.write(data)
            names.append(path)
        subprocess.run(["git", "merge-file", "--union", "-q", *names], capture_output=True, timeout=30)
        with open(names[0], "rb") as fh:
            return fh.read()


def _resolve_one(root, path, strategy, backups):
    base, local, remote = (_stage_blob(root, n, path) for n in (1, 2, 3))
    if strategy == "both" and "/.obsidian/" in "/" + path:
        strategy = "local"        # app settings and layout: merging both makes no sense, keep this machine's
    if strategy == "both":
        if local is None or remote is None:
            strategy = "local" if local is not None else "remote"
        else:
            merged = _union(base, local, remote)
            if merged is None:    # binary: keep this machine's, and the remote's next to it
                stem, ext = os.path.splitext(path)
                other = f"{stem} (remote){ext}"
                _write_bytes(root, path, local)
                _write_bytes(root, other, remote)
                git(root, "add", "--", path, other)
                return f"{path}: kept the local version, the remote version is saved next to it: {other}"
            _write_bytes(root, path, merged)
            git(root, "add", "--", path)
            return f"{path}: both sides merged"
    keep, drop, drop_side = (local, remote, "remote") if strategy == "local" else (remote, local, "local")
    saved = _keep_copy(backups, path, drop, drop_side)
    if keep is None:
        git(root, "rm", "-q", "--cached", "--ignore-unmatch", "--", path)
        with contextlib.suppress(OSError):
            os.remove(os.path.join(root, path))
    else:
        _write_bytes(root, path, keep)
        git(root, "add", "--", path)
    kept = "local" if strategy == "local" else "remote"
    return f"{path}: kept the {kept} version" + (f", the other one is saved at {saved}" if saved else "")


def resolve_conflicts(root, keep, overrides=None):
    """Merge the remote in with the user's choice for each conflicting file, then commit (never push). -> lines."""
    overrides = dict(overrides or {})
    for value in [keep, *overrides.values()]:
        if value not in STRATEGIES:
            raise VaultError(f"invalid choice: {value} (both, local, remote)", 2)
    if not is_git(root):
        raise VaultError("the vault is not a git repo", 3)
    wait_for_lock(root)
    state = operation_in_progress(root)
    if state == "rebase":
        raise VaultError("the vault is in the middle of a rebase (by Obsidian/Git Vault Sync?): finish or cancel it in "
                         "Obsidian, or, if the user agrees, `git -C <vault> rebase --abort`, then run again", 7)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = []
    if state is None:
        _stop_on_leftover_conflicts(root)       # never committed as they are: they hold conflict markers
        info = preview_pull(root)
        if not info["upstream"] or not info["behind"]:
            return ["nothing to merge: the vault already has every commit of the remote"]
        paths = stageable(root)
        if paths:
            for i in range(0, len(paths), 100):
                git(root, "add", "-A", "--", *paths[i:i + 100])
            code, _ = git(root, "-c", f"core.hooksPath={os.devnull}", "commit", "-q", "-m",
                          f"vault sync {stamp} (before merging the remote)")
            if code:
                raise VaultError("cannot commit the local changes before the merge", 6)
            lines.append(f"committed {len(paths)} local change(s)")
        untracked = [p for xy, p in porcelain(root) if xy == "??" and p in set(info["incoming"])]
        backups = _backup_dir()
        for path in untracked:   # still untracked (secret-looking or plugin files): move aside, never lose them
            with open(os.path.join(root, path), "rb") as fh:
                _keep_copy(backups, path, fh.read(), "local-untracked")
            os.remove(os.path.join(root, path))
            lines.append(f"{path}: an untracked file with the same name as one of the remote, moved to {backups}")
        git_env(root, "-c", f"core.hooksPath={os.devnull}", "merge", "--no-ff", "--no-commit", info["upstream"])
    backups = _backup_dir()
    for path in conflicts(root):
        lines.append(_resolve_one(root, path, overrides.get(path, keep), backups))
    if conflicts(root):
        raise VaultError("there are still conflicts: " + ", ".join(conflicts(root)), 7)
    if operation_in_progress(root) == "merge":
        code, _ = git(root, "-c", f"core.hooksPath={os.devnull}", "commit", "-q", "--no-edit", "-m",
                      f"vault sync {stamp}: merge the remote (keep {keep}"
                      + (", " + ", ".join(f"{k}={v}" for k, v in overrides.items()) if overrides else "") + ")")
        if code:
            raise VaultError("cannot commit the merge", 6)
    head = git(root, "log", "-1", "--format=%h %s")[1]
    lines.append(f"merged, HEAD {head}; not pushed yet: run `vault.py sync` to push")
    return lines


def cmd_pull(args):
    root = git_root(vault_root(getattr(args, "vault", None)))
    if args.check:
        if not is_git(root):
            raise VaultError("the vault is not a git repo", 3)
        bad = _stop_on_leftover_conflicts(root)
        if bad:     # a merge left unfinished: the uncommitted state cannot be read, and a pull would stop on it
            raise VaultError("the vault is in the middle of a merge: " + ", ".join(bad) + "\n"
                             + conflict_message(bad, "remote"), 7)
        info = preview_pull(root)
        if not info["upstream"]:
            print("the vault has no remote branch yet")
            return 0
        print(f"against {info['upstream']}: {info['ahead']} commit(s) not pushed, {info['behind']} commit(s) not pulled "
              f"({len(info['incoming'])} file(s))")
        if info["conflicts"]:
            print(conflict_message(info["conflicts"], info["upstream"]))
            return 7
        print("a pull would not conflict" if info["behind"] else "already up to date")
        return 0
    print(pull(root))
    return 0


def cmd_resolve(args):
    overrides = {}
    for item in args.set or []:
        path, sep, value = item.rpartition("=")
        if not sep or not path:
            raise VaultError(f"--set needs the form <file>=both|local|remote: {item}", 2)
        overrides[path] = value
    for line in resolve_conflicts(git_root(vault_root(getattr(args, "vault", None))), args.keep, overrides):
        print(line)
    return 0


def run_sync_command(root):
    cli = setting("OBSIDIAN_CLI", "obsidian")[0]
    command = setting("OBSIDIAN_SYNC_COMMAND", "git-vault-sync:sync")[0]
    # OBSIDIAN_VAULT_NAME names the vault of OBSIDIAN_VAULT; any other vault goes by its folder name.
    name = setting("OBSIDIAN_VAULT_NAME", os.path.basename(root))[0] if is_default_vault(root) \
        else os.path.basename(root)
    exe = shutil.which(os.path.expanduser(cli))
    if not exe:
        raise VaultError(f"Obsidian CLI `{cli}` not found (Obsidian > Settings > General > Command line "
                         "interface, or set OBSIDIAN_CLI): not synced", 5)
    try:
        proc = subprocess.run([exe, "command", f"id={command}", f"vault={name}"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        raise VaultError("the Obsidian CLI did not answer within 60 seconds", 5) from None
    out = "\n".join(x for x in (proc.stdout.strip(), proc.stderr.strip()) if x)
    if "unable to find obsidian" in out.lower() or "not running" in out.lower():
        raise VaultError("Obsidian is not running: the changes are in the vault and are synced when Obsidian is "
                         "opened (if the plugin has sync on startup on) or when sync is run again", 5)
    if proc.returncode != 0 or "Executed" not in out:
        last = out.splitlines()[-1] if out else f"exit {proc.returncode}"
        raise VaultError(f"the sync command `{command}` failed: {clean(last)}")
    return command


def sync(root, timeout, wait=True, poll=2.0, pull_first=True):
    """-> one line describing the result; raises VaultError with code 5/6/7.

    ``pull_first``: bring the remote's new commits in before the plugin commits and pushes (nothing is changed
    when that would conflict: code 7 with the options).

    ``root`` is the vault, and the top of its own git repository. A vault that is a folder of a bigger repository
    (``work/`` below the ``.git``) is never handed to the plugin: the plugin needs ``.git`` in the vault, and
    without it makes a second repository there and pushes the whole vault again. Code 5: the caller commits
    and pushes with git, at the top of the repository.
    """
    vault, git_repo = root, is_git(root)
    root = git_root(vault) if git_repo else vault
    under = vault_prefix(root, vault)
    if under:
        raise VaultError(f"the vault is not the root of its git repository (the repository starts at {root}): "
                         "Obsidian's sync plugin is not called; sync with git at the repository root, or give the "
                         "vault its own repository", 5)
    pulled = ""
    if git_repo:
        bad = conflicts(root)
        if bad:
            raise VaultError("the vault has conflicts, not synced: " + ", ".join(bad) + "\n" +
                             conflict_message(bad, "remote"), 7)
        if pull_first:
            pulled = pull(root)
    before = git(root, "rev-parse", "HEAD")[1] if git_repo else ""
    had_pending = bool(pending(root, under)) if git_repo else True
    command = run_sync_command(vault)
    if not git_repo:
        return f"started: ran {command}; the vault is not a git repo, so the commit cannot be checked"
    if not wait:
        return f"started: ran {command}, not waiting (check again with vault.py status)"
    deadline = time.monotonic() + timeout
    while had_pending:
        # ``left`` is None while the status cannot be read (the plugin is writing the index): not known yet, so
        # the wait goes on. Only a status that was read and lists nothing ends it.
        unreadable = ""
        try:
            left = pending(root, under)
            bad = conflicts(root) if left else []
        except VaultError as exc:
            if exc.code != 6:
                raise
            left, bad, unreadable = None, [], str(exc)
        if bad:
            raise VaultError("the sync hit a conflict: " + ", ".join(bad), 7)
        if left is not None and not left:
            break
        if time.monotonic() >= deadline:
            if left is None:
                raise VaultError(f"ran {command} but after {timeout} seconds {unreadable}", 6)
            raise VaultError(f"ran {command} but after {timeout} seconds {len(left)} change(s) are still uncommitted "
                             f"({', '.join(p for _, p in left[:5])}); see the plugin's notice in Obsidian", 6)
        time.sleep(poll)
    ahead, behind, upstream = ahead_behind(root)
    while ahead and time.monotonic() < deadline:
        time.sleep(poll)
        ahead, behind, upstream = ahead_behind(root)
    try:
        bad = conflicts(root)
    except VaultError as exc:
        if exc.code != 6:
            raise
        # the plugin has run and may have committed: say so, "nothing happened" would be read from the bare error
        raise VaultError(f"ran {command}, but the result could not be checked: {exc}", 6)
    if bad:
        raise VaultError("the sync hit a conflict: " + ", ".join(bad), 7)
    head = git(root, "log", "-1", "--format=%h %s")[1]
    state = "" if upstream is None else (", pushed to the remote" if not ahead else f", {ahead} commit(s) not pushed yet")
    if ahead:
        raise VaultError(f"committed ({head}) but after {timeout} seconds {ahead} commit(s) are still not pushed to {upstream}", 6)
    changed = "new commit" if git(root, "rev-parse", "HEAD")[1] != before else "no new commit"
    note = f" ({pulled.split(': ', 1)[1]})" if pulled.startswith(PULLED) else ""
    return f"synced: {changed}, HEAD {head}{state}{note}"


def cmd_sync(args):
    root = vault_root(getattr(args, "vault", None))
    timeout = args.timeout
    if timeout is None:
        raw = setting("OBSIDIAN_SYNC_TIMEOUT", "90")[0]
        timeout = int(raw) if raw.isdigit() else 90
    print(sync(root, timeout, wait=not args.no_wait, pull_first=not args.no_pull))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="vault.py", description="Read, write and sync an Obsidian vault.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="settings, vault, sync plugin, CLI").set_defaults(func=cmd_doctor)
    def vault_option(parser_):
        parser_.add_argument("--vault", metavar="FOLDER",
                             help="another vault than the one of OBSIDIAN_VAULT (each vault is its own repository)")

    p = sub.add_parser("status", help="git state of the vault: pending changes, ahead/behind, conflicts")
    vault_option(p)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("list", help="list notes")
    p.add_argument("folder", nargs="?")
    p.add_argument("--recent", type=int, help="the N most recently modified")
    p.add_argument("--tag")
    p.add_argument("--prop", help="KEY=VALUE, or KEY to require the property")
    p.add_argument("--limit", type=int, default=200)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("search", help="search note names and content")
    p.add_argument("text")
    p.add_argument("--folder")
    p.add_argument("--tag")
    p.add_argument("--prop")
    p.add_argument("--regex", action="store_true")
    p.add_argument("--case", action="store_true", help="case-sensitive")
    p.add_argument("--limit", type=int, default=30, help="files shown (default 30)")
    p.add_argument("--per-file", type=int, default=5, help="lines shown per file (default 5)")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("read", help="print a note")
    p.add_argument("note")
    p.add_argument("--section", help="only this heading's section")
    p.add_argument("--props", action="store_true", help="only the properties, as JSON")
    p.add_argument("--outline", action="store_true", help="only the headings")
    p.add_argument("--max-lines", type=int, default=400)
    p.set_defaults(func=cmd_read)

    p = sub.add_parser("links", help="outgoing links and backlinks of a note")
    p.add_argument("note")
    p.set_defaults(func=cmd_links)

    p = sub.add_parser("daily", help="path of the daily note (from .obsidian/daily-notes.json)")
    p.add_argument("--date", help="YYYY-MM-DD, default today")
    p.set_defaults(func=cmd_daily)

    p = sub.add_parser("write", help="create a note (never overwrites without --overwrite)")
    p.add_argument("note")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--stdin", action="store_true")
    g.add_argument("--file")
    p.add_argument("--prop", action="append", default=[], help="KEY=VALUE property (repeatable)")
    p.add_argument("--overwrite", action="store_true", help="replace an existing note; the old one is backed up")
    p.set_defaults(func=cmd_write)

    p = sub.add_parser("append", help="append to a note, or to one section of it")
    p.add_argument("note")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--stdin", action="store_true")
    g.add_argument("--file")
    g.add_argument("--text")
    p.add_argument("--section", help="append at the end of this heading's section")
    p.add_argument("--create", action="store_true", help="create the note or the section when missing")
    p.set_defaults(func=cmd_append)

    p = sub.add_parser("prop", help="show or change a note's properties")
    p.add_argument("note")
    p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    p.add_argument("--list", action="append", default=[], metavar="KEY=A,B")
    p.add_argument("--add", action="append", default=[], metavar="KEY=VALUE", help="add to a list (tags, aliases)")
    p.add_argument("--unset", action="append", default=[], metavar="KEY")
    p.set_defaults(func=cmd_prop)

    p = sub.add_parser("sync", help="run the vault's sync plugin in Obsidian and wait for commit and push")
    p.add_argument("--timeout", type=int)
    p.add_argument("--no-wait", action="store_true")
    p.add_argument("--no-pull", action="store_true", help="do not bring the remote's new commits in first")
    vault_option(p)
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("pull", help="bring the remote's new commits in (nothing changed if that would conflict)")
    p.add_argument("--check", action="store_true", help="only tell what pulling would do, and the conflicts")
    vault_option(p)
    p.set_defaults(func=cmd_pull)

    p = sub.add_parser("resolve", help="merge the remote in with the user's choice per conflicting file, commit")
    p.add_argument("--keep", required=True, choices=STRATEGIES, help="for every conflicting file")
    p.add_argument("--set", action="append", metavar="FILE=STRATEGY", help="another choice for one file")
    vault_option(p)
    p.set_defaults(func=cmd_resolve)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except VaultError as exc:
        print(f"vault: {exc}", file=sys.stderr)
        return exc.code
    except (OSError, ValueError) as exc:
        print(f"vault: {getattr(exc, 'strerror', None) or exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
