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
                    self.assertIn("The session's skill list has", text, relative)
                    self.assertIn("as before", text, relative)


# (old name, name the templates write now). Documents written under the old names are still in users' vaults.
HEADINGS = (
    ("Tóm tắt", "Summary"),
    ("Trạng thái", "Status"),
    ("Repo và nhánh", "Repositories and branches"),
    ("Tiến độ", "Progress"),
    ("Cần quyết", "To decide"),
    ("Nợ", "Debts"),
    ("Gần đây", "Recent"),
    ("Bối cảnh và phạm vi", "Context and scope"),
    ("Yêu cầu", "Requirements"),
    ("Hiện tượng", "Symptoms"),
    ("Câu hỏi cần trả lời", "Questions to answer"),
    ("Luồng hiện tại", "Current flow"),
    ("Phân tích", "Analysis"),
    ("Nguyên nhân", "Cause"),
    ("Phát hiện", "Findings"),
    ("Kết luận và việc tiếp theo", "Conclusion and next steps"),
    ("Hướng xử lý đề xuất", "Proposed approach"),
    ("Câu hỏi mở", "Open questions"),
    ("Nguồn", "Sources"),
    ("Kết luận", "Conclusion"),
    ("Cần làm gì", "What is needed"),
    ("Lỗi gì, vì sao", "What is wrong and why"),
    ("Đã tìm ra gì", "What was found"),
    ("Hướng đề xuất", "Proposed approach"),
    ("Cần bạn kiểm", "For you to check"),
    ("Mục tiêu và tiêu chí xong", "Goal and done criteria"),
    ("Phạm vi", "Scope"),
    ("Giải pháp", "Solution"),
    ("Việc", "Work items"),
    ("Thứ tự và nhánh", "Order and branches"),
    ("Thay đổi ngoài code", "Changes outside the code"),
    ("Kiểm thử", "Testing"),
    ("Rủi ro và hoàn tác", "Risks and rollback"),
    ("Quyết định", "Decisions"),
    ("Thay đổi kế hoạch", "Plan changes"),
    ("Mục tiêu", "Goal"),
    ("Sẽ làm gì", "What will be done"),
    ("Cần chú ý", "Watch out for"),
    ("Tóm tắt thay đổi", "Summary of changes"),
    ("Ghi chú của người", "User notes"),
    ("Human notes", "User notes"),      # the first English name, in tickets written before the rename
    ("Đang mở", "Open"),
    ("Quy ước git", "Git conventions"),
    ("Cấu hình và upcode", "Configuration and deployment"),
    ("Không làm", "Never"),
    ("Ghi chú", "Notes"),
    # The index writes the number of days of `index_document.done_days`: the full title of the value shipped.
    ("Xong trong 30 ngày qua", "Done in the last 30 days"),
    # The ticket's stage titles for the environments and stages of `defaults`.
    ("Chặng staging → uat", "Stage staging → uat"),
    ("Chặng uat → production", "Stage uat → production"),
)
# The `##` headings of each template, in order, without their number. Both branches of an `if` are listed, and a
# title picked per task type is listed once for each type. `Repo` is a name that did not change.
TEMPLATE_HEADINGS = {
    "00-task.md.j2": [
        "Summary", "Status", "Repositories and branches", "Progress", "To decide", "Debts", "Recent",
    ],
    "1-report.md.j2": [
        "Summary", "Context and scope", "Requirements", "Symptoms", "Questions to answer", "Current flow",
        "Analysis", "Cause", "Cause", "Findings", "Conclusion and next steps", "Proposed approach",
        "Open questions", "Sources",
    ],
    "1-report_summary.md.j2": [
        "Conclusion", "What is needed", "What is wrong and why", "What is wrong and why", "What was found",
        "Proposed approach", "For you to check",
    ],
    "2-plan.md.j2": [
        "Goal and done criteria", "Scope", "Solution", "Work items", "Order and branches",
        "Changes outside the code", "Testing", "Risks and rollback", "Decisions", "Plan changes",
    ],
    "2-plan_summary.md.j2": ["Goal", "What will be done", "Watch out for", "For you to check"],
    "3-log.md.j2": [],
    "4-ticket.md.j2": [
        "Summary of changes", "Scope", "Stage {{ s.source }} → {{ s.target }}", "User notes", "Sources",
    ],
    "_index.md.j2": ["Open", "Done in the last {{ done_days }} days"],
    "_project.md.j2": ["Repo", "Git conventions", "Configuration and deployment", "Never", "Notes"],
}
LOG_LABELS = (
    ("due", "hạn", "due"),
    ("from", "từ", "from"),
    ("edit_user", "người dùng sửa", "edited by the user"),
    ("edit_sync", "từ máy khác", "from another machine"),
)


def no_key_twice(pairs):
    keys = [key for key, _ in pairs]
    twice = sorted({key for key in keys if keys.count(key) > 1})
    if twice:
        raise ValueError(f"key written twice: {twice}")
    return dict(pairs)


def bare(title):
    """A title as dev-cli compares it: without its leading number, case ignored."""
    return re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", title.strip()).lower()


def template_headings(path):
    """The `##` titles a template writes: number (digits or a Jinja expression) stripped, a per-type title expanded."""
    found = []
    for title in re.findall(r"^## +(.+?) *$", path.read_text(encoding="utf-8"), re.M):
        title = re.sub(r"^(?:\{\{[^{}]*(?:loop\.index|stages \| length)[^{}]*\}\}|\d+)\. +", "", title)
        per_type = re.fullmatch(r"\{\{ \{(.+)\}\[type\] \}\}", title)
        found += re.findall(r"'\w+': '([^']*)'", per_type.group(1)) if per_type else [title]
    return found


class AliasTest(unittest.TestCase):
    aliases = DEFINITION.get("aliases", {})

    def test_no_key_is_written_twice(self):
        # json.loads keeps the last of two keys in silence: one old name would be lost.
        json.loads((WORKFLOW / "workflow.json").read_text(encoding="utf-8"), object_pairs_hook=no_key_twice)

    def test_no_name_means_two_things(self):
        headings = self.aliases.get("headings", {})
        olds = [bare(old) for names in headings.values() for old in names]
        self.assertEqual(sorted({old for old in olds if olds.count(old) > 1}), [])
        self.assertEqual(sorted(set(olds) & {bare(title) for title in headings}), [])

    def test_every_old_heading_is_an_alias_of_its_new_name(self):
        headings = self.aliases.get("headings", {})
        missing = [(old, new) for old, new in HEADINGS if old not in headings.get(new, [])]
        self.assertEqual(missing, [])

    def test_every_old_log_label_is_an_alias_of_its_key(self):
        labels = self.aliases.get("log_labels", {})
        for key, old, new in LOG_LABELS:
            self.assertIn(old, labels.get(key, []), key)
            self.assertEqual(DEFINITION["log_labels"][key], new, key)

    def test_the_templates_write_the_new_names(self):
        folder = WORKFLOW / "templates"
        paths = {path.name: path for path in folder.glob("*.j2")}
        self.assertEqual(sorted(paths), sorted(TEMPLATE_HEADINGS))
        for name, expected in TEMPLATE_HEADINGS.items():
            with self.subTest(template=name):
                self.assertEqual(template_headings(paths[name]), expected)

    def test_the_section_kept_in_a_ticket_is_one_its_template_writes(self):
        # dev-cli carries these sections over when a ticket is generated again; a title the template does not
        # write would be looked for and never found.
        kept = DEFINITION["documents"]["ticket"]["keep_sections"]
        self.assertEqual(kept, ["User notes"])
        for title in kept:
            self.assertIn(title, TEMPLATE_HEADINGS["4-ticket.md.j2"])

    def test_every_new_name_is_a_heading_of_a_template(self):
        written = {title for titles in TEMPLATE_HEADINGS.values() for title in titles}
        # The index and the ticket write these titles with an expression.
        written |= {"Done in the last 30 days"}
        missing = sorted({new for _, new in HEADINGS if not new.startswith("Stage ")} - written)
        self.assertEqual(missing, [])

    def test_the_default_stages_have_their_old_title(self):
        environments = DEFINITION["defaults"]["environments"]
        # As dev-cli's render.stages pairs them: each target with the environment before it.
        titles = [f"Stage {environments[environments.index(target) - 1]} → {target}"
                  for target in DEFINITION["defaults"]["ticket_stages"]
                  if target in environments and environments.index(target) > 0]
        self.assertTrue(titles)
        old_names = {new: old for old, new in HEADINGS}
        for title in titles:
            self.assertIn(title, old_names)
            old = old_names[title]
            self.assertEqual(old.split(" ", 1)[1], title.split(" ", 1)[1])
            self.assertIn(old, self.aliases.get("headings", {}).get(title, []), title)

if __name__ == "__main__":
    unittest.main()
