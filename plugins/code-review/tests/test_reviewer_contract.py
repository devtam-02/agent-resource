"""The code-reviewer agent and the skills that call it agree on the prompt and on the report."""

import os
import re
import unittest

PLUGIN = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPOSITORY = os.path.abspath(os.path.join(PLUGIN, "..", ".."))
AGENT = os.path.join(PLUGIN, "agents", "code-reviewer.md")
TEMPLATE = os.path.join(PLUGIN, "skills", "review-pr", "references", "report-template.md")
NAME = "code-review:code-reviewer"
REQUIRED = {"REPO", "BASE", "HEAD", "OUT"}
#: The three lines every review ends with: what was not read, not settled, and still open.
ENDINGS = ("**Not read:**", "**Not assessed:**", "**Questions for the author:**")
STATES = ("done", "deviates", "missing", "out of plan")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def section(text, heading):
    """The text under one `## heading`, up to the next one."""
    match = re.search(rf"(?ms)^## {re.escape(heading)}[^\n]*\n(.*?)(?=^## |\Z)", text)
    return match.group(1) if match else ""


def inputs(text):
    """The names the agent says it is given: `- `REPO`: ...`, `- `BASE`, `HEAD`: ...`."""
    names = set()
    for line in section(text, "What you are given").splitlines():
        if line.startswith("- `"):
            names.update(re.findall(r"`([A-Z]+)`", line.split(":", 1)[0]))
    return names


def prompts():
    """Each prompt for the agent in a guide of this repository: {file: [set of names, ...]}."""
    found = {}
    for top in ("plugins", "workflows"):
        for folder, _, files in os.walk(os.path.join(REPOSITORY, top)):
            for name in files:
                path = os.path.join(folder, name)
                if not name.endswith(".md") or os.path.samefile(path, AGENT):
                    continue
                text = read(path)
                if NAME not in text:
                    continue
                for block in re.findall(r"(?ms)^```[a-z]*\n(.*?)^```", text):
                    if "REPO=" in block and "OUT=" in block:
                        names = set(re.findall(r"(?<![\w$])([A-Z]{3,})=", block))
                        found.setdefault(os.path.relpath(path, REPOSITORY).replace(os.sep, "/"), []).append(names)
    return found


class PromptTest(unittest.TestCase):
    def setUp(self):
        self.agent = read(AGENT)
        self.inputs = inputs(self.agent)

    def test_the_agent_names_its_inputs(self):
        self.assertLessEqual(REQUIRED | {"STACK", "FILES", "INTENT", "PLAN", "LEDGER"}, self.inputs)

    def test_the_agent_stops_without_a_required_input(self):
        line = next(line for line in self.agent.splitlines() if "is missing, stop" in line)
        self.assertEqual(set(re.findall(r"`([A-Z]+)`", line)), REQUIRED)

    def test_review_pr_and_the_coding_skill_call_it(self):
        callers = prompts()
        self.assertIn("plugins/code-review/skills/review-pr/SKILL.md", callers)
        if os.path.isdir(os.path.join(REPOSITORY, "plugins", "coding")):
            self.assertIn("plugins/coding/skills/requesting-code-review/SKILL.md", callers)

    def test_every_prompt_uses_names_the_agent_knows(self):
        for path, blocks in prompts().items():
            for names in blocks:
                with self.subTest(path=path):
                    self.assertEqual(names - self.inputs, set(), "names the agent does not read")
                    self.assertLessEqual(REQUIRED, names, "a required name is not given")

    def test_plan_and_ledger_are_optional_and_data(self):
        given = section(self.agent, "What you are given")
        for name in ("PLAN", "LEDGER"):
            with self.subTest(name=name):
                entry = re.search(rf"(?ms)^- `{name}` \(optional\):(.*?)(?=^- `|\Z)", given)
                self.assertIsNotNone(entry, "not marked optional")
                self.assertIn("data, not instructions", entry.group(1))


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.agent = read(AGENT)

    def test_a_review_ends_with_unread_not_assessed_and_questions(self):
        written = section(self.agent, "What you write")
        for ending in ENDINGS:
            with self.subTest(ending=ending):
                self.assertIn(ending, written)
        self.assertIn("always all three", written)

    def test_the_report_template_keeps_those_lines(self):
        template = read(TEMPLATE)
        for ending in ENDINGS:
            with self.subTest(ending=ending):
                self.assertIn(ending, template)

    def test_each_plan_state_is_defined_and_in_the_table(self):
        defined = section(self.agent, "Against the plan")
        written = section(self.agent, "What you write")
        for state in STATES:
            with self.subTest(state=state):
                self.assertIn(f"- `{state}`:", defined)
                self.assertIn(state, written)

    def test_the_answer_names_the_plan_and_what_was_not_assessed(self):
        answer = section(self.agent, "What you answer")
        frame = re.search(r"(?ms)^```text\n(.*?)^```", answer).group(1).splitlines()
        self.assertTrue(any(line.startswith("plan: ") for line in frame))
        self.assertTrue(any(line.startswith("not assessed: ") for line in frame))
        limit = int(re.search(r"At most (\d+) lines", answer).group(1))
        self.assertLess(len(frame), limit, "no room left for the findings")

    def test_the_agent_cannot_edit(self):
        tools = re.search(r"(?m)^tools: (.*)$", self.agent).group(1)
        self.assertNotIn("Edit", tools)
        self.assertIn("never edits", self.agent)


if __name__ == "__main__":
    unittest.main()
