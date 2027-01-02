"""Every unit of agent-resource is in English, except the lines listed in english_exceptions.txt.

A unit is a folder of plugins/ or workflows/, rules/, ledger/ or README.md; upstream/ is not checked.
Only files tracked by git are read, and only those that are UTF-8 text.
"""

import collections
import fnmatch
import functools
import pathlib
import re
import subprocess
import unicodedata

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXCEPTIONS = ROOT / "tests" / "english_exceptions.txt"
LETTERS = re.compile("[àáãảạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóõỏọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]", re.I)
SHOWN = 5


def tracked(*paths):
    out = subprocess.run(["git", "ls-files", "-z", "--", *paths], cwd=ROOT, check=True,
                         capture_output=True).stdout.decode("utf-8")
    return [ROOT / name for name in out.split("\0") if name]


def units():
    folders = {ROOT.joinpath(*path.relative_to(ROOT).parts[:2])
               for path in tracked("plugins", "workflows") if len(path.relative_to(ROOT).parts) > 2}
    return sorted(folders) + [ROOT / "rules", ROOT / "ledger", ROOT / "statuslines", ROOT / "README.md"]


UNITS = units()


def files_of(unit):
    return [path for path in tracked(unit.relative_to(ROOT).as_posix()) if path.is_file()]


@functools.cache
def vietnamese_lines(path) -> list[tuple[int, str]]:
    """The lines of a text file that hold a Vietnamese letter, with their numbers; none for a binary file."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    # NFC: a letter typed as base letter + combining marks counts too.
    return [(number, line) for number, line in enumerate(unicodedata.normalize("NFC", text).split("\n"), 1)
            if LETTERS.search(line)]


@functools.cache
def exceptions():
    """(glob, compiled regex, the line as written) for each exception of the list."""
    rules = []
    for entry in EXCEPTIONS.read_text(encoding="utf-8").splitlines():
        if not entry.strip() or entry.startswith("#"):
            continue
        parts = entry.split(" :: ", 2)
        if len(parts) != 3 or not all(part.strip() for part in parts):
            raise ValueError(f"{EXCEPTIONS.name}: not '<glob> :: <regex> :: <reason>': {entry}")
        rules.append((parts[0], re.compile(parts[1]), entry))
    return rules


def matches(rule, path, line):
    glob, regex, _ = rule
    return fnmatch.fnmatchcase(path.relative_to(ROOT).as_posix(), glob) and regex.search(line) is not None


def allowed(path, line):
    return any(matches(rule, path, line) for rule in exceptions())


def unused_exceptions():
    found = [(path, line) for unit in UNITS for path in files_of(unit) for _, line in vietnamese_lines(path)]
    return [rule[2] for rule in exceptions() if not any(matches(rule, path, line) for path, line in found)]


def summary(left):
    """The count per file and the first few lines, so that a failure stays readable."""
    counts = collections.Counter(path.relative_to(ROOT).as_posix() for path, _, _ in left)
    report = [f"{len(left)} lines left in {len(counts)} files:"]
    report += [f"  {count:5}  {name}" for name, count in counts.items()]
    report += ["first lines:"]
    report += [f"  {path.relative_to(ROOT).as_posix()}:{number}: {line.strip()[:100]}"
               for path, number, line in left[:SHOWN]]
    return "\n".join(report)


@pytest.mark.parametrize("unit", UNITS, ids=lambda unit: unit.name)
def test_unit_is_in_english(unit):
    left = [(path, number, line) for path in files_of(unit)
            for number, line in vietnamese_lines(path) if not allowed(path, line)]
    assert left == [], summary(left)


def test_every_exception_is_used():
    assert unused_exceptions() == []
