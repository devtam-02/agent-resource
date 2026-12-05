# Vault rules: what goes where

## Two vaults, never mixed

| Vault | Holds | Name in dev-cli |
|---|---|---|
| Work | Everything learned and decided at work: projects, systems, the company's domain | `work` (the default vault) |
| Personal | The user's own learning and life: study notes, personal projects | `personal` |

Each is its own git repository (synced on its own) and both have the same layout. A note belongs to one vault; nothing is
copied or linked between them. When it is unclear which vault a piece of knowledge belongs to, ask the user;
do not guess. General technical knowledge learned while doing company work goes to the work vault unless the
user says otherwise.

`dev-cli --kb vault-info` lists the vaults of this machine and their state.

## Layout

```text
00-Inbox/         collected, not sorted yet (the user's quick notes)
01-Daily/         daily notes, one per day
02-Projects/      one folder per project: Overview.md, kb-project.json, its own notes
03-Areas/         long-running responsibilities
04-Knowledge/     published knowledge, one folder per domain
05-Resources/     references kept as they are (files, excerpts)
06-Archives/      no longer current
07-AI-Workspace/  written by agents and tools: Pending-Review/ (drafts), workflows/, code-changes/
08-System/        Templates/, kb.json, approvals.jsonl, dev-ledger/
```

| A note that is | Goes to |
|---|---|
| a draft an agent wrote | `07-AI-Workspace/Pending-Review/` (always, whatever its type) |
| published, general | `04-Knowledge/<domain>/` |
| published, of one project | `02-Projects/<project>/` (`Architecture/`, `Decisions/`, `Entities/`, `Research/`, `Troubleshooting/`, `Knowledge/`) |
| a project's starting point | `02-Projects/<project>/Overview.md` |
| a daily note | `01-Daily/<date>.md` |
| archived | `06-Archives/`, keeping its folders |

dev-cli proposes the destination of a draft from its type, domain and project
(`schemas/note.schema.json`); the user sees it in the publishing plan and may change it.

## System notes are not knowledge notes

`07-AI-Workspace/workflows/`, `07-AI-Workspace/code-changes/` and `08-System/dev-ledger/` are written by
their own tools (`dev-cli --workflow`, the code-review plugin, `dev-cli --ledger`). They keep their own
properties, do not go through drafts and approval, and `validate` does not apply the note schema to them.
They can be found and read (`dev-cli --kb search --kind system`), and linked from knowledge notes.
Never write there with knowledge commands.

Folders left from before the layout (not `00`–`08`) are old knowledge waiting to be sorted: readable and
searchable, not checked against the schema, moved only when the user asks.

## Projects

- A project's folder in `02-Projects/` exists only after the user onboarded the project into the knowledge
  base. No command, hook or agent creates it on its own; when knowledge turns up for a project that has no
  folder, ask the user whether to onboard it.
- `kb-project.json` holds the project's switch `capture`: `true` lets workflows prepare drafts for the
  project, `false` stops them. It is read and changed with `dev-cli --kb project` (or the web page), never
  by editing the file.
- A workflow that works on a project whose choice is not made yet asks the user once, then records the
  answer with `dev-cli --kb project`.

## Configuration files

| File | Holds | Changed with |
|---|---|---|
| `08-System/kb.json` | The vault: its name, the switch `capture` for the whole vault, its domains | `dev-cli --kb config` |
| `02-Projects/<project>/kb-project.json` | One project: `capture`, repositories (names), source workflows, domains | `dev-cli --kb project` |

They follow `schemas/vault.schema.json` and `schemas/project.schema.json`. Where a vault is on the machine
is a dev-cli setting, not in these files.

## Never touched

`.obsidian/` (plugin settings can hold tokens), `.git/`, `.trash/`.
