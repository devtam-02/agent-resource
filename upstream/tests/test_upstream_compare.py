import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "upstream"))

import compare  # noqa: E402

DATA = {
    "scope": ["skills/"], "left_out": ["skills/a/licensed.md"], "renames": [],
    "files": {"skills/a/SKILL.md": {"status": "changed", "ours": ["plugins/x/skills/a/SKILL.md"], "why": "shorter"},
              "skills/a/gone.md": {"status": "snapshot-only", "ours": []}},
}


def tree(folder, files):
    for name, text in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text)


class CompareTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.old, self.new = Path(temp.name) / "old", Path(temp.name) / "new"
        tree(self.old, {"skills/a/SKILL.md": b"one\n", "skills/a/gone.md": b"x\n", "skills/a/same.md": b"s\n",
                        "README.md": b"r\n"})
        tree(self.new, {"skills/a/SKILL.md": b"two\n", "skills/a/same.md": b"s\r\n", "skills/b/SKILL.md": b"n\n",
                        "skills/a/licensed.md": b"l\n", "README.md": b"r2\n", ".git/config": b"c\n"})

    def test_added_removed_changed(self):
        found = compare.compare(self.old, self.new, DATA["left_out"])
        self.assertEqual(found, {"added": ["skills/b/SKILL.md"], "removed": ["skills/a/gone.md"],
                                 "changed": ["README.md", "skills/a/SKILL.md"]})

    def test_report_names_our_files(self):
        text = compare.report(compare.compare(self.old, self.new, DATA["left_out"]), DATA)
        self.assertIn("changed: plugins/x/skills/a/SKILL.md (shorter)", text)
        self.assertIn("snapshot-only: no file of ours", text)
        self.assertIn("skills/b/SKILL.md\n      not in map.json", text)
        self.assertIn("outside skills/: 1", text)
        self.assertNotIn("README.md", text)
        self.assertIn("changed  README.md", compare.report(compare.compare(self.old, self.new), DATA, True))

    def test_wrong_folder_is_refused(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(compare.main([str(self.old / "missing")]), 2)
            self.assertEqual(compare.main([str(self.old / "skills")]), 2)


class SnapshotTest(unittest.TestCase):
    """map.json of the real snapshot is complete and true."""

    @classmethod
    def setUpClass(cls):
        cls.snapshot = ROOT / "upstream" / "superpowers"
        cls.source = cls.snapshot / "source"
        cls.data = compare.load_map(cls.snapshot)
        cls.names = set(compare.files_of(cls.source))

    def test_every_followed_file_has_one_entry(self):
        followed = {n for n in self.names if compare.in_scope(n, self.data["scope"])}
        self.assertEqual(followed ^ set(self.data["files"]), set())

    def test_left_out_files_are_absent(self):
        self.assertEqual(self.names & set(self.data["left_out"]), set())

    def test_entries_are_valid(self):
        for name, entry in self.data["files"].items():
            with self.subTest(name):
                self.assertIn(entry["status"], compare.STATUSES)
                self.assertEqual(bool(entry["ours"]), entry["status"] != "snapshot-only")
                self.assertTrue(entry["status"] == "kept" or entry.get("why"))
                for ours in entry["ours"]:
                    self.assertTrue((ROOT / ours).is_file(), ours)

    def test_status_tells_kept_from_changed(self):
        """``kept`` files are upstream's with only the renames applied; ``changed`` ones really differ."""
        for name, entry in self.data["files"].items():
            if entry["status"] not in ("kept", "changed"):
                continue
            with self.subTest(name):
                expected = compare.content(self.source / name).decode("utf-8")
                for old, new in self.data["renames"]:
                    expected = expected.replace(old, new)
                same = compare.content(ROOT / entry["ours"][0]).decode("utf-8") == expected
                self.assertEqual(same, entry["status"] == "kept")


if __name__ == "__main__":
    unittest.main()
