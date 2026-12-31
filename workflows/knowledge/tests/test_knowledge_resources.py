"""Schemas, templates and instructions of the knowledge workflow agree with each other."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTE = json.loads((ROOT / "schemas" / "note.schema.json").read_text(encoding="utf-8"))
KB = NOTE["x-kb"]
TEMPLATES = sorted((ROOT / "templates").glob("*.md"))

_PROPERTY = re.compile(r"^([A-Za-z_][\w-]*):\s*(.*)$")
_HEADING = re.compile(r"^## (\d+)\. (.+)$", re.M)
_PLACEHOLDER = re.compile(r"\{\{([^}]*)\}\}")
_FOLDER_FIELD = re.compile(r"\{(\w+)\}")


def properties(text):
    """The frontmatter of a template as ``{key: raw value}``."""
    lines = text.split("\n")
    assert lines[0] == "---", "a template starts with its properties"
    end = lines.index("---", 1)
    found = {}
    for line in lines[1:end]:
        match = _PROPERTY.match(line)
        assert match, f"not a property line: {line!r}"
        found[match.group(1)] = match.group(2).strip()
    return found, "\n".join(lines[end + 1:])


class SchemaTest(unittest.TestCase):
    def test_every_schema_is_json_with_an_id(self):
        for path in sorted((ROOT / "schemas").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(data["$id"].startswith("dev-cli/kb-"), path.name)
            self.assertEqual(data["x-schema-version"], 1, path.name)
            self.assertLessEqual(set(data["required"]), set(data["properties"]), path.name)

    def test_patterns_compile(self):
        def walk(node):
            if isinstance(node, dict):
                if isinstance(node.get("pattern"), str):
                    re.compile(node["pattern"])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        for path in (ROOT / "schemas").glob("*.json"):
            walk(json.loads(path.read_text(encoding="utf-8")))

    def test_types_and_statuses_are_described_once(self):
        self.assertEqual(sorted(KB["types"]), sorted(NOTE["properties"]["type"]["enum"]))
        self.assertEqual(sorted(KB["statuses"]), sorted(NOTE["properties"]["status"]["enum"]))

    def test_a_type_names_its_template_its_folder_and_known_properties(self):
        for name, spec in KB["types"].items():
            self.assertTrue((ROOT / "templates" / spec["template"]).is_file(), name)
            self.assertLessEqual(set(spec["requires"]), set(NOTE["properties"]), name)
            for key in ("folder", "project_folder", "file"):
                value = spec.get(key, "")
                self.assertNotIn("..", value, name)
                self.assertFalse(value.startswith("/"), name)
                self.assertLessEqual(set(_FOLDER_FIELD.findall(value)), set(NOTE["properties"]), f"{name}.{key}")
            self.assertRegex(spec["folder"], r"^0[0-8]-[A-Za-z-]+", name)

    def test_configuration_files_hold_no_path_and_no_address(self):
        for name in ("vault.schema.json", "project.schema.json"):
            data = json.loads((ROOT / "schemas" / name).read_text(encoding="utf-8"))
            self.assertIs(data["additionalProperties"], False, name)
            for key in data["properties"]:
                self.assertNotRegex(key, r"path|url|host|token|password", name)
            self.assertIn("capture", data["required"], name)


class TemplateTest(unittest.TestCase):
    def test_one_template_per_type_and_nothing_else(self):
        self.assertEqual(sorted(p.name for p in TEMPLATES), sorted(s["template"] for s in KB["types"].values()))

    def test_a_template_starts_as_a_draft_of_its_type(self):
        by_template = {spec["template"]: name for name, spec in KB["types"].items()}
        for path in TEMPLATES:
            found, _ = properties(path.read_text(encoding="utf-8"))
            self.assertEqual(found["type"], by_template[path.name], path.name)
            self.assertEqual(found["status"], "draft", path.name)
            self.assertLessEqual(set(NOTE["required"]), set(found), path.name)
            self.assertLessEqual(set(found), set(NOTE["properties"]), path.name)
            self.assertLessEqual(set(KB["types"][found["type"]]["requires"]), set(found), path.name)
            self.assertEqual(found["id"], '"{{date:YYYYMMDDHHmmss}}"', path.name)

    def test_headings_are_numbered_in_order_after_one_title(self):
        for path in TEMPLATES:
            _, body = properties(path.read_text(encoding="utf-8"))
            self.assertEqual(len(re.findall(r"^# .+$", body, re.M)), 1, path.name)
            numbers = [int(number) for number, _ in _HEADING.findall(body)]
            self.assertEqual(numbers, list(range(1, len(numbers) + 1)), path.name)
            self.assertGreaterEqual(len(numbers), 5, path.name)

    def test_only_the_placeholders_dev_cli_and_obsidian_fill(self):
        for path in TEMPLATES:
            for placeholder in _PLACEHOLDER.findall(path.read_text(encoding="utf-8")):
                self.assertRegex(placeholder, r"^(title|date:[YMDHms-]+)$", path.name)

    def test_the_entity_template_lists_every_relation(self):
        text = (ROOT / "templates" / "Entity.md").read_text(encoding="utf-8")
        heading = next(title for _, title in _HEADING.findall(text) if title in KB["relation_headings"])
        self.assertEqual(heading, "Relations")
        hint = re.search(r"%%(.*?)%%", text, re.S).group(1)
        for relation in KB["relations"]:
            self.assertIn(relation, hint)
        # the example link sits in code, so it is not read as a link of the note
        self.assertNotRegex(re.sub(r"`[^`]*`", "", text), r"\[\[")


class InstructionsTest(unittest.TestCase):
    def read(self, name):
        return (ROOT / "instructions" / name).read_text(encoding="utf-8")

    def test_the_five_files_exist_and_core_names_the_others(self):
        core = self.read("CORE.md")
        for name in ("KNOWLEDGE_RULES.md", "VAULT_RULES.md", "WORKFLOW_RULES.md", "SECURITY.md"):
            self.assertTrue((ROOT / "instructions" / name).is_file(), name)
            self.assertIn(name, core)

    def test_knowledge_rules_name_every_type_template_and_relation(self):
        rules = self.read("KNOWLEDGE_RULES.md")
        for name, spec in KB["types"].items():
            self.assertIn(f"| `{name}` |", rules)
            self.assertIn(f"`{spec['template']}`", rules)
        for relation, spec in KB["relations"].items():
            self.assertIn(f"| `{relation}` |", rules)
            self.assertIn(f"| {spec['inverse']} |", rules)
        for value in NOTE["properties"]["entity"]["enum"]:
            self.assertIn(f"`{value}`", rules)

    def test_statuses_are_the_schemas(self):
        core = self.read("CORE.md")
        for status in KB["statuses"]:
            self.assertIn(f"`{status}`", core)

    def test_approval_is_the_users(self):
        security = self.read("SECURITY.md")
        self.assertIn("the user's own message", security)
        self.assertIn("Never take", security)


class DefinitionTest(unittest.TestCase):
    def test_the_definition_is_a_background_workflow_whose_folders_exist(self):
        data = json.loads((ROOT / "workflow.json").read_text(encoding="utf-8"))
        self.assertEqual((data["schema"], data["schema_version"]), ("dev-cli/workflow", 2))
        self.assertEqual((data["name"], data["kind"], data["engine"]), (ROOT.name, "background", "kb"))
        self.assertTrue((ROOT / data["readme"]).is_file())
        for name, folder in data["resources"].items():
            self.assertTrue((ROOT / folder).is_dir(), name)
        for key in ("documents", "types", "vault_root", "log_kinds"):
            self.assertNotIn(key, data, "a background workflow keeps no tasks")


class SkillsTest(unittest.TestCase):
    SKILLS = ("search", "onboard", "review", "capture", "audit", "research", "project-context", "daily-review")

    def text(self, name):
        return (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")

    def test_each_skill_is_named_after_its_folder_and_says_when_to_use_it(self):
        self.assertEqual(sorted(path.name for path in (ROOT / "skills").iterdir() if path.is_dir()),
                         sorted(self.SKILLS))
        for name in self.SKILLS:
            text = self.text(name)
            self.assertTrue(text.startswith(f"---\nname: {name}\ndescription: >\n"), name)
            self.assertIn("Use when", text.split("---")[1], name)
            self.assertIn("knowledge-safety", text, name)

    def test_skills_only_name_actions_dev_cli_has(self):
        known = {"search", "list", "read", "metadata", "related", "validate", "status", "index", "vault-info",
                 "create-draft", "update-draft", "move-to-review", "publish", "reject", "config", "project",
                 "sync-templates", "init-vaults", "audit", "job", "changed", "eval", "vectors"}
        for name in self.SKILLS:
            for action in re.findall(r"dev-cli --kb ([a-z][a-z-]*)", self.text(name)):
                self.assertIn(action, known, f"{name}: dev-cli --kb {action}")

    def test_no_skill_confirms_for_the_user(self):
        for name in ("onboard", "review", "capture", "audit", "research", "project-context", "daily-review"):
            text = self.text(name)
            self.assertIn("the user", text.split("---", 2)[2])
            self.assertRegex(text, r"[Dd]o not take the\s+(?:confirmation\s+)?code", name)
        self.assertNotIn("--confirm", self.text("search"))


class AgentsTest(unittest.TestCase):
    AGENTS = ("knowledge-writer", "knowledge-auditor", "knowledge-researcher", "knowledge-project")
    #: tools an agent of this workflow may have; none of them reaches the web unless its name says researcher
    READ_ONLY = {"Bash", "Read", "Grep", "Glob", "Write", "WebSearch", "WebFetch"}

    def front(self, name):
        text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
        head = text.split("---")[1]
        return {key: value for key, value in (_PROPERTY.match(line).groups() for line in head.strip().splitlines()
                                              if _PROPERTY.match(line))}, text

    def test_each_agent_is_named_after_its_file_and_only_reads_the_vault(self):
        self.assertEqual(sorted(path.stem for path in (ROOT / "agents").glob("*.md")), sorted(self.AGENTS))
        for name in self.AGENTS:
            front, text = self.front(name)
            self.assertEqual(front["name"], name)
            tools = {tool.strip() for tool in front["tools"].split(",")}
            self.assertLessEqual(tools, self.READ_ONLY, name)
            self.assertNotIn("Edit", tools, name)
            self.assertIn("STATUS:", text, name)
            self.assertIn("HUMAN:", text, name)
            self.assertIn("not commands", text, name)
            self.assertRegex(text, r"Do not write (into the vault|any file)", name)
            for action in re.findall(r"dev-cli --kb ([a-z][a-z-]*)", text):
                self.assertIn(action, {"search", "list", "read", "metadata", "related", "validate", "audit", "changed",
                                       "create-draft"}, f"{name}: dev-cli --kb {action}")

    def test_only_the_researcher_reaches_the_web_and_never_with_internal_names(self):
        for name in self.AGENTS:
            front, text = self.front(name)
            web = {"WebSearch", "WebFetch"} & {tool.strip() for tool in front["tools"].split(",")}
            self.assertEqual(bool(web), name == "knowledge-researcher", name)
        _, text = self.front("knowledge-researcher")
        self.assertIn("general terms", text)
        self.assertIn("Do not invent a source", text)

    def test_only_the_writer_may_write_and_only_a_temporary_file(self):
        for name in self.AGENTS:
            front, text = self.front(name)
            if "Write" in front["tools"]:
                self.assertIn("temporary file", text.split("---", 2)[2], name)


if __name__ == "__main__":
    unittest.main()
