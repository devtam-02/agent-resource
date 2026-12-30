#!/usr/bin/env python3
"""Carry a new upstream version into our files: a three-way merge of each file map.json follows.

    python upstream/merge.py <folder of the new version> [--snapshot superpowers] [--write]

For every upstream file that has a file of ours in ``map.json`` and that the new version changed:

    base    the file in ``upstream/<snapshot>/source/``, with the renames of map.json
    theirs  the file of the new version, with the same renames
    ours    our file

- our file still equals base: it becomes theirs (``replace``);
- otherwise ``git merge-file`` merges the two sets of changes (``merged``), or leaves conflict markers
  to resolve by hand (``CONFLICT``: ``<<<<<<< ours`` / ``||||||| snapshot`` / ``>>>>>>> new``);
- a file that is not text and that both sides changed is left alone (``BY HAND``).

Without ``--write`` nothing changes: the list only. Files the new version adds or removes are listed by
``compare.py``. ``source/`` is never touched: replace it after the merge, as UPSTREAM.md says.

Exit codes: 0 nothing left to do by hand, 1 conflicts or files to take by hand, 2 usage, a broken
snapshot or no git.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import compare  # noqa: E402

BY_HAND = ("CONFLICT", "BY HAND")


def renamed(data, renames):
    """Upstream bytes as they would stand in our plugin; ``None`` when the file is not text."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    for old, new in renames:
        text = text.replace(old, new)
    return text.encode("utf-8")


def merge_file(git, ours, base, theirs):
    """``(merged bytes, number of conflicts)`` from ``git merge-file``; raises OSError when git fails."""
    with tempfile.TemporaryDirectory() as temp:
        paths = []
        for name, data in (("ours", ours), ("base", base), ("theirs", theirs)):
            paths.append(Path(temp) / name)
            paths[-1].write_bytes(data)
        done = subprocess.run([git, "merge-file", "-p", "--diff3", "-L", "ours", "-L", "snapshot", "-L", "new",
                               *map(str, paths)], capture_output=True)
    if done.returncode < 0 or done.returncode > 127:
        raise OSError(done.stderr.decode("utf-8", "replace").strip() or "git merge-file failed")
    return done.stdout, done.returncode


def merge(source, new, data, root, git, write=False):
    """One ``(state, upstream file, our file)`` for each file of ours the new version concerns."""
    found = []
    for name, entry in sorted(data["files"].items()):
        old_path, new_path = source / name, new / name
        if not entry.get("ours") or not old_path.is_file():
            continue
        if not new_path.is_file():
            found += [("REMOVED UPSTREAM", name, target) for target in entry["ours"]]
            continue
        old, fresh = compare.content(old_path), compare.content(new_path)
        if old == fresh:
            continue
        base, theirs = renamed(old, data["renames"]), renamed(fresh, data["renames"])
        for target in entry["ours"]:
            ours = compare.content(root / target)
            if base is None or theirs is None:
                state, result = ("replace", fresh) if ours == old else ("BY HAND", ours)
            elif ours == base:
                state, result = "replace", theirs
            elif ours == theirs:
                continue
            else:
                result, conflicts = merge_file(git, ours, base, theirs)
                state = "CONFLICT" if conflicts else "merged"
                if result == ours:
                    continue
            found.append((state, name, target))
            if write and result != ours:
                (root / target).write_bytes(result)
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("new", type=Path, help="folder of the new upstream version")
    parser.add_argument("--snapshot", default="superpowers")
    parser.add_argument("--write", action="store_true", help="write the merged files (default: list only)")
    args = parser.parse_args(argv)
    snapshot = HERE / args.snapshot
    if not (args.new / "skills").is_dir():
        print("no skills/ in %s: is this the root of the new version?" % args.new, file=sys.stderr)
        return 2
    git = shutil.which("git")
    if not git:
        print("git is needed for the three-way merge", file=sys.stderr)
        return 2
    try:
        found = merge(snapshot / "source", args.new, compare.load_map(snapshot), HERE.parent, git, args.write)
    except (OSError, ValueError) as error:
        print("cannot merge from the snapshot %s: %s" % (snapshot, error), file=sys.stderr)
        return 2
    for state, name, target in found:
        print("%-17s %s%s" % (state, target, "" if target.endswith(name) else "  <- " + name))
    left = sum(1 for state, _, _ in found if state in BY_HAND)
    print("%d file(s)%s, %d to finish by hand" % (len(found), " written" if args.write else " would change", left))
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
