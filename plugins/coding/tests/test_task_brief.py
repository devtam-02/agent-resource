"""task-brief: one task of a plan, cut out for the implementer.

A plan of a dev-workflow task keeps its tasks inside one section ("## 4.") as
"### Task T1: ..." blocks and goes on with other sections after the last one.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

from coding_scripts import BASH, GIT

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "subagent-driven-development" / "scripts"

PLAN = """# Plan

## 4. Việc

| Mã | Việc |
|---|---|
| T1 | Snapshot |
| T2 | Compare |

### Task T1: Snapshot

- step one

#### Notes

- a deeper heading stays in the task

### Task T2: Compare

- step two

```bash
## 9. not a heading: inside a code fence
```

## 5. Thứ tự và nhánh

- not part of any task

### Task overview

- not a task: no ID
"""

FLAT = """# Plan

## Task 1: First

- one

### Task 2: Second

- two

## Notes

- after the tasks
"""


@unittest.skipUnless(BASH and GIT, "needs bash and git")
class TaskBriefTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "repo"
        self.repo.mkdir()
        for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"],
                     ["commit", "-q", "--allow-empty", "-m", "first"]):
            subprocess.run([GIT, *args], cwd=self.repo, check=True, capture_output=True)
        self.out = Path(temp.name) / "brief.md"

    def brief(self, plan_text, task):
        plan = self.repo / "2-plan.md"
        plan.write_text(plan_text, encoding="utf-8", newline="\n")
        done = subprocess.run([BASH, str(SCRIPTS / "task-brief"), "2-plan.md", task, self.out.as_posix()],
                              cwd=self.repo, capture_output=True, text=True, encoding="utf-8")
        text = self.out.read_text(encoding="utf-8") if self.out.exists() else ""
        return done.returncode, text, done.stderr

    def test_task_with_a_t_id(self):
        code, text, err = self.brief(PLAN, "T1")
        self.assertEqual(code, 0, err)
        header, _, task = text.partition("\n---\n\n")
        self.assertTrue(header.startswith("> **From the plan header.**"), header[:80])
        self.assertIn("## 4. Việc", header)  # what stands before the first task binds every task
        self.assertTrue(task.startswith("### Task T1: Snapshot\n"), task[:80])
        self.assertIn("a deeper heading stays in the task", task)
        self.assertNotIn("Task T2", task)

    def test_last_task_ends_at_the_next_section_of_the_plan(self):
        code, text, err = self.brief(PLAN, "T2")
        self.assertEqual(code, 0, err)
        self.assertIn("step two", text)
        self.assertIn("## 9. not a heading", text)
        self.assertNotIn("Thứ tự và nhánh", text)
        self.assertNotIn("not part of any task", text)
        self.assertIn("is in no brief", err)  # the executor is told the closing sections are its own to read

    def test_unknown_task(self):
        code, text, err = self.brief(PLAN, "T3")
        self.assertEqual(code, 3)
        self.assertIn("task T3 not found", err)

    def test_tasks_whose_heading_level_drifts(self):
        code, text, err = self.brief(FLAT, "2")
        self.assertEqual(code, 0, err)
        self.assertIn("\n---\n\n### Task 2: Second\n", text)
        self.assertNotIn("after the tasks", text)
        code, text, err = self.brief(FLAT, "1")
        self.assertEqual(code, 0, err)
        self.assertNotIn("Second", text)


if __name__ == "__main__":
    unittest.main()
