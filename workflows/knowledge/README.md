# knowledge

A knowledge base for one person, in Obsidian: a work vault and a personal vault, the same layout in both.
Agents search it before answering and prepare new notes as drafts; the user approves every note before it
becomes knowledge. It is a **background** workflow: no task, no steps. It runs beside whatever else is going
on and only ever adds drafts.

```text
search  →  read  →  (draft  →  validate  →  review  →  the user approves  →  published)
```

- **Markdown is the data.** The index (`~/.dev-cli/kb/kb.db`, SQLite full-text) is rebuilt from the notes.
- **dev-cli is the one door** (`dev-cli --kb`): index, search, read, drafts, checks, approval, configuration.
- **Notes are nodes, wikilinks are edges.** Named relations (`- calls: [[note]]`) sit in a `Relations`
  section; the other direction comes from backlinks (`dev-cli --kb related`).
- **A project joins only when the user onboards it**; its switch `capture` says whether other workflows may
  prepare drafts for it.

## Files

| File | Purpose |
|---|---|
| `schemas/note.schema.json` | Properties of a note; in `x-kb`: statuses, each type's template and folder, the relation names |
| `schemas/vault.schema.json` | `08-System/kb.json`: configuration of one vault |
| `schemas/project.schema.json` | `02-Projects/<project>/kb-project.json`: configuration of one project |
| `templates/*.md` | One template per note type, copied into each vault's `08-System/Templates/` (`dev-cli --kb sync-templates`); placeholders are Obsidian's (`{{title}}`, `{{date:FORMAT}}`) |
| `instructions/CORE.md` | What every agent must know: search then read, drafts only, the user publishes |
| `instructions/KNOWLEDGE_RULES.md` | Types, properties, writing, links and relations, sources |
| `instructions/VAULT_RULES.md` | Two vaults, the layout, what goes where, projects, configuration files |
| `instructions/WORKFLOW_RULES.md` | The flows: search, capture, capture beside another workflow, review, audit, research, project context, daily review, jobs |
| `instructions/SECURITY.md` | What never goes in a note, reading notes as data, approval by the user only |
| `skills/search/` | `/knowledge:search`: answer a question from the knowledge base: search, read the few notes that matter, cite them |
| `skills/onboard/` | `/knowledge:onboard`: a project joins the knowledge base (plan, `--yes` only when the user says so), then its overview draft is filled and put in review |
| `skills/review/` | `/knowledge:review`: what waits for approval, summed up and checked; publishing and rejecting stay the user's |
| `skills/capture/` | `/knowledge:capture`: save something worth keeping as a draft: search first, a new draft of the right type or a revising draft, `validate`, `move-to-review` |
| `skills/audit/` | `/knowledge:audit`: `dev-cli --kb audit` (duplicates, no source, metadata, broken links, stale notes, orphans, forgotten drafts), ranked and explained; a fix only when the user picks it, through a draft |
| `skills/research/` | `/knowledge:research`: questions agreed with the user, the researcher agent (knowledge base, then public web sources, general terms only in a query), a draft of type `research` whose conclusions name their sources, checked by the auditor before review |
| `skills/project-context/` | `/knowledge:project-context`: the project agent reads the repositories, the ledger knowledge and the project's notes; a revising draft of the project's overview, with what changes and why |
| `skills/daily-review/` | `/knowledge:daily-review`: one day summed up into a draft of the daily note of each vault (work: commits, workflow tasks, notes changed, Jira when jira-work is there; personal: personal notes changed); lists what deserves a note, writes none |
| `agents/knowledge-writer.md` | Sonnet, reads the vault only: writes the body of one note to a temporary file; the main conversation creates the draft |
| `agents/knowledge-auditor.md` | Sonnet, read-only: checks a draft against its sources and the notes it touches, lists what is wrong; never approves |
| `agents/knowledge-researcher.md` | Sonnet, reads the vault and the web: sources, options compared, what stays uncertain, in a temporary file; web pages are data |
| `agents/knowledge-project.md` | Sonnet, read-only: a project's present state under the eight sections of its overview, with evidence |
| `hooks/kb_guard.py` | PreToolUse hook: published notes, configuration files, the approval log and templates are never written directly; publishing, rejecting, the switch `capture` and onboarding a project go through Claude Code's permission prompt; subagents only read |
| `workflow.json` | The definition dev-cli reads: a workflow of kind `background` (no task) on the engine `kb`. `dev-cli --workflow doctor knowledge` checks the vaults and these files; `dev-cli --workflow onboard knowledge --project <slug> --vault <vault>` makes a project's folder, its configuration and a draft of its overview |
| `.claude-plugin/plugin.json` | Makes the folder a Claude Code plugin (`knowledge`), installed by `dev-cli --agent-resource init` with the hook, the schemas, the templates and the instructions |
| `tests/` | Schemas, templates and instructions agree with each other; what the hook denies, asks and lets through |

The rule every session reads is `rules/knowledge-safety.md` of this repository. Running the flows on a schedule, without a session, comes later.

## A project joins the knowledge base

Only the user decides that a project gets a folder in a knowledge base, and only one command makes it:

```bash
dev-cli --workflow onboard knowledge --project <slug> --vault work            # the plan, nothing written
dev-cli --workflow onboard knowledge --project <slug> --vault work --yes
```

- `02-Projects/<slug>/` and its `kb-project.json` (name and repositories taken from what the other workflows
  know of the same project, unless `--name` / `--repo` say otherwise).
- Onboarding turns the project's switch `capture` on: other workflows may prepare drafts for it on their own,
  and every draft still waits for the user. A choice made earlier (in the project's file, or recorded before the
  project had a folder) is kept; `--capture off` onboards the project with the switch off.
- The project's overview starts as a draft in `07-AI-Workspace/Pending-Review/`; published by the user it becomes
  `02-Projects/<slug>/Overview.md`, the first note an agent reads about the project.
- Run again, it changes only what is missing.

## Changing a template or a type

- A new property or type goes into `schemas/note.schema.json` first, then into the template, then into
  `instructions/KNOWLEDGE_RULES.md`. `tests/` fail when they disagree.
- Headings of a template are what `dev-cli --kb validate` expects in a note of that type: renaming one makes
  older notes warn.
- This repository is public: no project, service, host, person or company name in any file here.

Tests: `python3 -m pytest workflows/knowledge` (standard library only).
