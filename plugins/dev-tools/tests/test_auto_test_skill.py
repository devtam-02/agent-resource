"""The auto-test skill: its commands exist in dev-cli, its example is a file dev-cli accepts."""

import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills" / "auto-test" / "SKILL.md"
MAX_LINES = 200
#: The actions of `dev-cli --auto-test` and the options of each: the contract with dev-cli. A change there is
#: made here too, and in the skill.
ACTIONS = {
    "list": {"--json"},
    "show": {"--json"},
    "schema": set(),
    "export": {"--workspace", "--out", "--no-secrets", "--overwrite", "--json"},
    "validate": {"--json"},
    "import": {"--workspace", "--replace", "--json"},
    "secrets": {"--workspace"},
    "run": {"--input", "--yes", "--json"},
    "history": {"--body", "--json"},
}
COMMAND = re.compile(r"dev-cli --auto-test ([a-z]+)([^`\n]*)")
OPTION = re.compile(r"(?<!\S)\[?(--[a-z][a-z-]*)")


def commands(text):
    """(action, options) of every command written in the text; a comment after # is not part of it."""
    return [(action, set(OPTION.findall(rest.split(" #")[0]))) for action, rest in COMMAND.findall(text)]


def examples(text):
    return re.findall(r"^```json\n(.*?)^```", text, re.M | re.S)


class AutoTestSkillTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SKILL.read_text(encoding="utf-8")

    def test_every_command_in_the_skill_exists(self):
        found = commands(self.text)
        self.assertEqual({action for action, _ in found}, set(ACTIONS), "each action is used, none is made up")
        for action, options in found:
            self.assertLessEqual(options, ACTIONS[action], f"dev-cli --auto-test {action}")

    def test_the_examples_are_valid_json_with_format_and_version(self):
        found = examples(self.text)
        self.assertTrue(found)
        for text in found:
            data = json.loads(text)
            self.assertEqual((data["format"], data["version"]), ("dev-cli-auto-test", 1))
            self.assertIn(data["kind"], ("flow", "workspace"))
            for flow in data["flows"]:
                for step in flow["steps"]:
                    kinds = {check["kind"] for check in step["checks"]}
                    self.assertIn("status", kinds, step["name"])
                    self.assertTrue(kinds & {"json", "shape"}, f"{step['name']}: nothing checks the body")

    def test_the_examples_hold_no_secret_value(self):
        for text in examples(self.text):
            for flow in json.loads(text)["flows"]:
                for variable in flow.get("variables", []):
                    if variable.get("secret"):
                        self.assertTrue(variable.get("needs_secret"), variable["name"])
                        self.assertNotIn("value", variable)
                for step in flow["steps"]:
                    self.assertNotIn("password", step.get("auth", {}))
                    secret = step.get("auth", {}).get("secret", "")
                    self.assertRegex(secret, r"^(\{\{\w+\}\})?$")

    def test_an_export_of_the_skill_leaves_the_secrets_out(self):
        for action, options in commands(self.text):
            if action == "export":
                self.assertIn("--no-secrets", options)

    def test_a_warning_of_the_export_comes_before_the_file_is_opened(self):
        part = self.text.split("## 8. Correct")[1].split("## 9.")[0]
        self.assertIn("looks like a secret", part)
        self.assertIn("do not open the file", part)

    def test_frontmatter_and_size(self):
        self.assertLessEqual(len(self.text.splitlines()), MAX_LINES)
        head = self.text.split("---\n")[1]
        self.assertIn("name: auto-test\n", head)
        self.assertIn('argument-hint: "[new|run|fix|explain] [flow or source]"', head)

    def test_the_plugin_names_the_skill_and_its_hook(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn("`auto-test`", manifest["description"])
        readme = (PLUGIN / "README.md").read_text(encoding="utf-8")
        self.assertIn("/dev-tools:auto-test", readme)
        self.assertIn("`auto_test_guard`", readme)


if __name__ == "__main__":
    unittest.main()
