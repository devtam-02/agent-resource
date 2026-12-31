import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "upstream"))

import merge  # noqa: E402

GIT = shutil.which("git")
BASE = b"one\ntwo\nthree\nfour\nfive\nsix\nseven\n"


def tree(folder, files):
    for name, data in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def entry(name, status="changed"):
    return {"status": status, "ours": ["plugins/x/" + name]}


@unittest.skipUnless(GIT, "needs git")
class MergeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.source, self.new = self.root / "snapshot", Path(temp.name) / "new"
        self.data = {"renames": [["old:", "new:"]], "files": {
            "skills/kept.md": entry("skills/kept.md", "kept"),
            "skills/both.md": entry("skills/both.md"),
            "skills/clash.md": entry("skills/clash.md"),
            "skills/same.md": entry("skills/same.md"),
            "skills/gone.md": entry("skills/gone.md"),
            "skills/logo.png": entry("skills/logo.png"),
            "skills/not-ours.md": {"status": "snapshot-only", "ours": []},
        }}
        tree(self.source, {"skills/kept.md": b"use old:a\n", "skills/both.md": BASE, "skills/clash.md": BASE,
                           "skills/same.md": BASE, "skills/gone.md": BASE, "skills/logo.png": b"\xff\x00a",
                           "skills/not-ours.md": BASE})
        tree(self.new, {"skills/kept.md": b"use old:a\r\nand old:b\r\n",
                        "skills/both.md": BASE.replace(b"seven", b"SEVEN"),
                        "skills/clash.md": BASE.replace(b"four", b"FOUR"),
                        "skills/same.md": BASE, "skills/logo.png": b"\xff\x00b",
                        "skills/not-ours.md": b"changed\n"})
        tree(self.root / "plugins/x", {"skills/kept.md": b"use new:a\n",
                                       "skills/both.md": BASE.replace(b"one", b"ONE"),
                                       "skills/clash.md": BASE.replace(b"four", b"vier"),
                                       "skills/same.md": b"ours\n", "skills/gone.md": BASE,
                                       "skills/logo.png": b"\xff\x00ours"})

    def run_merge(self, write):
        return {name: state for state, name, _ in
                merge.merge(self.source, self.new, self.data, self.root, GIT, write)}

    def ours(self, name):
        return (self.root / "plugins/x" / name).read_bytes()

    def test_each_file_gets_its_state(self):
        self.assertEqual(self.run_merge(write=True), {
            "skills/kept.md": "replace", "skills/both.md": "merged", "skills/clash.md": "CONFLICT",
            "skills/gone.md": "REMOVED UPSTREAM", "skills/logo.png": "BY HAND"})

    def test_kept_file_becomes_the_new_one_with_our_names(self):
        self.run_merge(write=True)
        self.assertEqual(self.ours("skills/kept.md"), b"use new:a\nand new:b\n")

    def test_both_sides_changes_are_kept(self):
        self.run_merge(write=True)
        self.assertEqual(self.ours("skills/both.md"), BASE.replace(b"one", b"ONE").replace(b"seven", b"SEVEN"))

    def test_conflict_leaves_markers_naming_the_three_sides(self):
        self.run_merge(write=True)
        text = self.ours("skills/clash.md")
        for marker in (b"<<<<<<< ours", b"||||||| snapshot", b">>>>>>> new", b"vier", b"FOUR"):
            self.assertIn(marker, text)

    def test_binary_changed_on_both_sides_is_left_alone(self):
        self.run_merge(write=True)
        self.assertEqual(self.ours("skills/logo.png"), b"\xff\x00ours")

    def test_without_write_nothing_changes(self):
        before = {path: path.read_bytes() for path in (self.root / "plugins").rglob("*") if path.is_file()}
        self.assertEqual(len(self.run_merge(write=False)), 5)
        self.assertEqual(before, {path: path.read_bytes() for path in before})

    def test_second_run_has_nothing_left_but_what_is_by_hand(self):
        self.run_merge(write=True)
        tree(self.source, {name: (self.new / name).read_bytes() for name in
                           ("skills/kept.md", "skills/both.md", "skills/clash.md", "skills/logo.png")})
        self.assertEqual(self.run_merge(write=False), {"skills/gone.md": "REMOVED UPSTREAM"})


if __name__ == "__main__":
    unittest.main()
