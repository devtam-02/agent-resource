---
name: capture
description: >
  Save something worth keeping into the user's knowledge base as a structured draft: search first for a note on
  the subject, then prepare a new draft of the right type (or a revising draft of the note that exists), check
  it (`dev-cli --kb validate`), send it to review and tell the user where it is. Never publishes: the user
  approves. Use when the user says "save to the knowledge base", "write this down as knowledge", "capture this", "add
  to the kb", "note this knowledge", "save this to my knowledge base", or when another workflow finished
  something durable (a decision, a root cause, how a part works) and the project's capture switch is on.
argument-hint: "<what to save> [--vault work|personal] [--type T] [--domain D] [--project P]"
---

# Knowledge: save one thing as knowledge (draft)

The result is always **one draft waiting for approval**. Rule: `knowledge-safety`; writing rules:
`instructions/KNOWLEDGE_RULES.md` and `instructions/WORKFLOW_RULES.md` (section Capture) of this workflow.

## 1. Search first

```bash
dev-cli --kb search <words> [--vault work|personal]
dev-cli --kb read <note> [--section "<section>"]
```

- There is a note on the subject: the draft is a **revising draft** of that note (step 3b), do not write a second note.
- There is one and it already says enough: tell the user, stop.

## 2. Choose the vault, the type, the place

- **Vault**: company work goes into `work`, private matters into `personal`. When unclear, ask one question, do not
  guess.
- **Type**: `concept`, `research`, `tutorial`, `architecture`, `decision`, `troubleshooting`, `entity`… (the list and
  what they mean: `KNOWLEDGE_RULES.md`). When unclear, propose one type and say why.
- `--domain`, `--project` (only a project already onboarded into knowledge), `--tag`, `--source` (a URL, a book title,
  a note).

## 3. Write the draft

A short note: write the body yourself to a temporary file outside the vault. A long note, or one that needs many
related notes to be read: give it to the agent `knowledge:knowledge-writer` (vault, type, title, material, path of the
temporary file); it only reads and returns the temporary file.

```bash
# 3a. a new note
dev-cli --kb create-draft --vault <vault> --type <type> --title "<title>" [--domain D] [--project P] \
  [--tag T] [--source "<source>"] --body <temporary file> [--workflow <workflow name>]
# 3b. change a published note
dev-cli --kb create-draft --vault <vault> --revise <note>
dev-cli --kb update-draft <draft> --vault <vault> --body <temporary file>
```

- `--workflow <name>` only when a workflow prepares a draft on its own (not asked for by the user directly): dev-cli
  checks the switch `capture`. Off: stop, do nothing. Not chosen yet: ask the user once, record the answer with
  `dev-cli --kb project <project> --vault <vault> --capture on|off`.
- The command refuses (a missing property, content that looks like a secret, a project not onboarded): fix exactly
  that, do not work around it.

## 4. Check and send to review

```bash
dev-cli --kb validate <draft> --vault <vault>        # until there is no error
dev-cli --kb move-to-review <draft> --vault <vault>
```

Read the draft once more before sending: no secret, no real customer data, no internal URL / host.
An important or long note: give it to `knowledge:knowledge-auditor` to check first, fix what it reports.

## 5. Tell the user and stop

The path of the draft, where it will be published, 2–3 lines of content, what is still uncertain. The user reads it in
Obsidian, then decides (skill `knowledge:review`). To push the vault: the agent `obsidian-vault:vault-syncer`, or
`dev-workflow:vault-sync` while in a task.

## Do not

- Do not publish, do not take the confirmation code from command output: only the user types the code
  (`dev-cli --kb publish`).
- Do not Write / Edit a published note; do not create several drafts for one request; do not create drafts in bulk.
- Save only what lasts: not the progress of a task, not what the code or the git log already says.
- Subagents only read: the main conversation creates the draft.
