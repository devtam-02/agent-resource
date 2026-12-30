"""Checks on the plugin's own text: names, references between skills, sizes, the upstream map.

They read files only, so they run on any machine that has Python.
"""

import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
SKIP_FOLDERS = {"node_modules", "__pycache__", ".git"}
SIZE_LIMIT = 20000  # Claude Code re-attaches an invoked skill cut at this many characters

# The name this plugin was adapted from, written in two halves so this file passes its own check.
OLD = "super" + "powers"
OLD_OWNER = "prime" + "radiant"
MAP = REPO / "upstream" / OLD / "map.json"

# Where the old name may stay, and why.
ATTRIBUTION_FILES = {"README.md", "LICENSE", ".claude-plugin/plugin.json"}  # say where the text comes from
ALLOWED_ANYWHERE = (
    "upstream/" + OLD,          # the folder of the snapshot in this repository
    "github.com/obra/" + OLD,   # a link to the original project's issue or source
)
ALLOWED_IN_TESTS = (
    "~/.config/" + OLD + "/worktrees",  # two checks that this old folder is not offered any more
)


def plugin_files():
    for path in sorted(PLUGIN.rglob("*")):
        if path.is_file() and not SKIP_FOLDERS.intersection(path.relative_to(PLUGIN).parts):
            yield path


def text_of(path):
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def skills():
    return sorted(p.parent.name for p in (PLUGIN / "skills").glob("*/SKILL.md"))


def frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n", text.replace("\r\n", "\n"), re.S)
    return match.group(1) if match else None


class NamesTest(unittest.TestCase):
    def test_old_names_stay_only_where_they_name_the_source(self):
        for path in plugin_files():
            rel = path.relative_to(PLUGIN).as_posix()
            text = text_of(path)
            if text is None or rel in ATTRIBUTION_FILES:
                continue
            allowed = ALLOWED_ANYWHERE + (ALLOWED_IN_TESTS if rel.startswith("tests/") else ())
            for phrase in allowed:
                text = text.replace(phrase, "")
            lines = [n for n, line in enumerate(text.splitlines(), 1)
                     if OLD in line.lower() or OLD_OWNER in line.lower()]
            with self.subTest(file=rel):
                self.assertEqual(lines, [], "old name at line(s) %s of %s" % (lines, rel))

    def test_the_attribution_names_the_source_and_its_licence(self):
        readme = (PLUGIN / "README.md").read_text(encoding="utf-8")
        self.assertIn(OLD, readme.lower())
        self.assertIn("MIT", readme)
        self.assertTrue((PLUGIN / "LICENSE").is_file())


class SkillsTest(unittest.TestCase):
    def test_each_skill_is_named_after_its_folder_and_says_when_to_use_it(self):
        self.assertTrue(skills(), "no skill found")
        for skill in skills():
            head = frontmatter((PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8"))
            with self.subTest(skill=skill):
                self.assertIsNotNone(head, "no frontmatter")
                name = re.search(r"^name:\s*(.+?)\s*$", head, re.M)
                self.assertIsNotNone(name, "no name")
                self.assertEqual(name.group(1).strip("\"'"), skill)
                description = re.search(r"^description:\s*(.+?)\s*$", head, re.M)
                self.assertIsNotNone(description, "no description")
                self.assertGreater(len(description.group(1).strip("\"'")), 20)

    def test_every_skill_named_in_the_text_exists(self):
        known = set(skills())
        for path in plugin_files():
            text = text_of(path)
            if text is None:
                continue
            rel = path.relative_to(PLUGIN).as_posix()
            unknown = sorted({m.group(1) for m in re.finditer(r"\bcoding:([a-z][a-z0-9-]*[a-z0-9])", text)} - known)
            with self.subTest(file=rel):
                self.assertEqual(unknown, [], "%s names a skill this plugin does not have" % rel)

    def test_every_skill_file_fits_what_claude_code_keeps_after_a_compaction(self):
        for skill in skills():
            size = (PLUGIN / "skills" / skill / "SKILL.md").stat().st_size
            with self.subTest(skill=skill):
                self.assertLess(size, SIZE_LIMIT, "move what the skill needs only sometimes into references/")

    def test_links_to_other_files_of_the_plugin_lead_somewhere(self):
        for path in plugin_files():
            if path.suffix != ".md" or "tests" in path.relative_to(PLUGIN).parts:
                continue
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(PLUGIN).as_posix()
            for match in re.finditer(r"\]\(([^)#\s]+)(#[^)]*)?\)", text):
                target = match.group(1)
                if re.match(r"[a-z][a-z0-9+.-]*:", target):  # http:, mailto:...
                    continue
                with self.subTest(file=rel, link=target):
                    self.assertTrue((path.parent / target).exists(), "%s links to %s" % (rel, target))


@unittest.skipUnless(MAP.is_file(), "the upstream map is only in the repository, not in an installed plugin")
class UpstreamMapTest(unittest.TestCase):
    """A file here that has the path of a snapshot file must be that file's entry in the map.

    Otherwise an upgrade of the snapshot would not show that the file needs a look.
    """

    def test_a_file_with_a_snapshot_path_is_named_by_that_entry(self):
        entries = json.loads(MAP.read_text(encoding="utf-8"))["files"]
        checked = 0
        for path in plugin_files():
            rel = path.relative_to(PLUGIN).as_posix()
            entry = entries.get(rel)
            if entry is None:
                continue
            checked += 1
            with self.subTest(file=rel):
                self.assertIn("plugins/coding/" + rel, entry.get("ours", []),
                              "map entry %s is %s and does not name this file" % (rel, entry.get("status")))
        self.assertGreater(checked, 30, "the map and the plugin no longer share paths: check the test")

    def test_every_script_test_kept_from_upstream_is_run_by_the_wrapper(self):
        wrapper = (PLUGIN / "tests" / "test_upstream_scripts.py").read_text(encoding="utf-8")
        for path in plugin_files():
            rel = path.relative_to(PLUGIN / "tests").as_posix() if (PLUGIN / "tests") in path.parents else None
            if rel is None or not re.search(r"(^|/)test-[^/]*\.sh$|\.test\.(js|sh)$", rel):
                continue
            with self.subTest(script=rel):
                self.assertIn('"%s"' % rel, wrapper, "%s is run by no unittest" % rel)


if __name__ == "__main__":
    unittest.main()
