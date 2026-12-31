#!/usr/bin/env python3
"""What a new upstream version changes, and which of our files each change concerns. Read-only.

    python upstream/compare.py <folder of the new version> [--snapshot superpowers] [--all]

Compares ``upstream/<snapshot>/source/`` with the new version and looks every difference up in
``upstream/<snapshot>/map.json``. Files that map.json does not follow (other tools' folders, release
notes) are only counted; ``--all`` lists them. Line endings are ignored: a checkout on Windows may
have CRLF where the snapshot has LF.

Exit codes: 0 compared (with or without differences), 2 usage or a broken snapshot.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATUSES = ("kept", "changed", "merged", "snapshot-only")
#: Never part of a published version.
SKIPPED_DIRS = {".git", ".in_use", "node_modules", "__pycache__"}


def load_map(snapshot):
    """map.json of one snapshot folder: ``{"scope", "left_out", "renames", "files"}``."""
    data = json.loads((snapshot / "map.json").read_text(encoding="utf-8"))
    for key in ("scope", "left_out", "renames", "files"):
        if key not in data:
            raise ValueError("map.json has no \"%s\"" % key)
    return data


def files_of(folder):
    """Every file below ``folder``: relative posix path -> Path."""
    found = {}
    for path in folder.rglob("*"):
        relative = path.relative_to(folder)
        if path.is_file() and not SKIPPED_DIRS.intersection(relative.parts):
            found[relative.as_posix()] = path
    return found


def content(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def compare(old, new, left_out=()):
    """``{"added": [...], "removed": [...], "changed": [...]}`` between two folders."""
    before, after = files_of(old), files_of(new)
    return {
        "added": sorted(set(after) - set(before) - set(left_out)),
        "removed": sorted(set(before) - set(after)),
        "changed": sorted(name for name in set(before) & set(after)
                          if content(before[name]) != content(after[name])),
    }


def in_scope(name, scope):
    return any(name.startswith(prefix) for prefix in scope)


def describe(name, files):
    """One line for one upstream file: what it became here."""
    entry = files.get(name)
    if entry is None:
        return "%s\n      not in map.json: decide what to do with it" % name
    ours = ", ".join(entry.get("ours") or []) or "no file of ours"
    line = "%s\n      %s: %s" % (name, entry["status"], ours)
    return line + (" (%s)" % entry["why"] if entry.get("why") else "")


def report(differences, data, show_all=False):
    lines, outside = [], []
    for kind in ("added", "removed", "changed"):
        followed = [n for n in differences[kind] if in_scope(n, data["scope"])]
        outside += ["%s  %s" % (kind, n) for n in differences[kind] if n not in followed]
        lines.append("%s: %d" % (kind, len(followed)))
        lines += ["  " + describe(name, data["files"]) for name in followed]
    lines.append("outside %s: %d" % (", ".join(data["scope"]), len(outside)))
    if show_all:
        lines += ["  " + name for name in outside]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("new", type=Path, help="folder of the new upstream version")
    parser.add_argument("--snapshot", default="superpowers")
    parser.add_argument("--all", action="store_true", help="also list the files map.json does not follow")
    args = parser.parse_args(argv)
    snapshot = HERE / args.snapshot
    if not args.new.is_dir():
        print("not a folder: %s" % args.new, file=sys.stderr)
        return 2
    if not (args.new / "skills").is_dir():
        print("no skills/ in %s: is this the root of the new version?" % args.new, file=sys.stderr)
        return 2
    try:
        data = load_map(snapshot)
    except (OSError, ValueError) as error:
        print("cannot read the snapshot %s: %s" % (snapshot, error), file=sys.stderr)
        return 2
    print(report(compare(snapshot / "source", args.new, data["left_out"]), data, args.all))
    return 0


if __name__ == "__main__":
    sys.exit(main())
