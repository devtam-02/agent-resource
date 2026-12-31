"""The skills and agents of other plugins that the workflow names exist.

A step guide tells the agent to use `<plugin>:<skill>`; a name that no longer exists is followed in silence
(the agent finds nothing and carries on without it), so the names are checked here against the plugins of this
repository. The plugin `coding` is optional: every step works without it, and the definition must say so.
"""

import json
import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1]
REPOSITORY = WORKFLOW.parents[1]
DEFINITION = json.loads((WORKFLOW / "workflow.json").read_text(encoding="utf-8"))
REQUIRED = {spec["name"]: spec for spec in DEFINITION["requires"]["plugins"]}
TEXT_FILES = (".md", ".j2", ".json")


def version(text):
    return tuple(int(part) for part in text.split("."))


def named():
    """{(plugin, name): [files]} for every `<plugin>:<name>` in the workflow's own text."""
    pattern = re.compile(r"(?<![\w/-])(" + "|".join(map(re.escape, REQUIRED)) + r"):([a-z][a-z0-9-]*)")
    found = {}
    for path in sorted(WORKFLOW.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_FILES or "tests" in path.relative_to(WORKFLOW).parts:
            continue
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            found.setdefault(match.groups(), []).append(path.relative_to(WORKFLOW).as_posix())
    return found


def home(plugin):
    """The folder of a plugin: under plugins/, or under workflows/ for the Claude Code side of a workflow."""
    for parent in ("plugins", "workflows"):
        folder = REPOSITORY / parent / plugin
        if (folder / ".claude-plugin" / "plugin.json").is_file():
            return folder
    return None


def exists(plugin, name):
    folder = home(plugin)
    return folder is not None and (
        (folder / "skills" / name / "SKILL.md").is_file() or (folder / "agents" / f"{name}.md").is_file())


class NamesTest(unittest.TestCase):
    def test_the_guides_name_plugins_of_this_repository(self):
        self.assertTrue(named(), "the pattern finds no name at all: the check would pass on anything")
        for plugin in REQUIRED:
            self.assertIsNotNone(home(plugin), plugin)

    def test_every_named_skill_or_agent_exists(self):
        missing = [f"{plugin}:{name} ({', '.join(sorted(set(files)))})"
                   for (plugin, name), files in sorted(named().items()) if not exists(plugin, name)]
        self.assertEqual(missing, [])

    def test_every_declared_use_exists(self):
        missing = [f"{plugin}:{name}" for plugin, spec in REQUIRED.items()
                   for name in spec.get("uses", []) if not exists(plugin, name)]
        self.assertEqual(missing, [])


class CodingPluginTest(unittest.TestCase):
    spec = REQUIRED.get("coding", {})

    def test_it_is_optional(self):
        self.assertIs(self.spec.get("optional"), True)

    def test_the_minimum_is_not_above_the_plugin(self):
        manifest = json.loads((home("coding") / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertLessEqual(version(self.spec["min"]), version(manifest["version"]))

    def test_the_definition_and_the_guides_name_the_same_skills(self):
        in_guides = {name for (plugin, name), files in named().items()
                     if plugin == "coding" and any(f.startswith("skills/") for f in files)}
        self.assertEqual(sorted(self.spec.get("uses", [])), sorted(in_guides))

    def test_each_guide_that_names_it_starts_from_the_session_skill_list(self):
        # The agent cannot ask dev-cli whether a plugin is installed in this session; the list of skills it was
        # given is the only evidence, and a guide that names a skill without that condition breaks without it.
        for (plugin, name), files in named().items():
            if plugin != "coding":
                continue
            for relative in set(files):
                if relative.startswith("skills/run/steps/"):
                    text = (WORKFLOW / relative).read_text(encoding="utf-8")
                    self.assertIn("Danh sách skill của phiên có", text, relative)
                    self.assertIn("như trước", text, relative)


if __name__ == "__main__":
    unittest.main()
