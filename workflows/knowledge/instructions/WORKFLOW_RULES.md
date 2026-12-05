# Workflow rules: the flows

The knowledge workflow is a **background** workflow: it has no task of its own. It runs beside whatever the
user is doing (a question, a dev-workflow task) and only ever adds drafts.

## Search (available)

1. `dev-cli --kb search <words>`: Vietnamese words work with or without accents. Narrow with `--type`,
   `--domain`, `--tag`, `--vault`; nothing found, try fewer or other words before saying there is nothing.
2. Read the few notes that matter (`read`, `--section` for a long note); follow the graph with `related`
   when the question is about how things connect.
3. Answer from the notes: say which note each point comes from (`[[note#section]]`), set out the options
   the notes give, and explain how they apply to the problem at hand. Say plainly what the notes do not
   cover. A `draft` or `review` note is not approved knowledge: say so when using one.

## Capture (drafts and approval; skill `capture`)

1. **Search first**: is there a note on the subject already? Then the draft revises it.
2. Choose the vault (ask when unclear), the type, the domain, the project if any.
3. `create-draft` from the type's template; fill it following `KNOWLEDGE_RULES.md`.
4. `validate` until it passes: properties, links, sections, nothing that looks like a secret.
5. `move-to-review`, then tell the user the path of the draft and, in two or three lines, what it says.
6. Stop. The user reads it in Obsidian (and may edit it), then approves (`publish` with their code, or the
   web page), asks for changes (`update-draft`) or rejects (`reject`).

One request, a few drafts. Never prepare drafts in bulk without being asked. A long note may be written by the
`knowledge-writer` agent into a temporary file and checked by the `knowledge-auditor` agent before review: both
only read the vault, the main conversation creates and changes the draft.

## Capture beside another workflow

When a workflow (for instance dev-workflow) finishes something worth keeping (a decision, a root cause,
how a system part works):

- the project's `capture` is `true`: prepare the draft as above and mention it in the end-of-request summary;
- `false`: do nothing;
- not chosen yet: ask the user once, record the answer with `dev-cli --kb project`.

Only what is durable becomes a draft: not the task's progress, not what the code or the git log already says.

## Review

`dev-cli --kb list --status review` shows what waits. For each draft the user decides; the agent may sum it
up, compare it with the notes it touches, and run `validate`, never approve.

## Audit (skill `audit`)

1. `dev-cli --kb job start --kind audit --subject "..."`, then `dev-cli --kb audit [--vault NAME] --json`: seven
   groups (duplicates, no_source, metadata, broken_links, stale, orphans, forgotten_drafts). It reads only.
2. Rank what matters (content before form), explain each finding, propose one concrete fix for each.
3. The user picks. A fix to a published note is a revising draft (capture); a forgotten draft goes through
   review. Nothing is fixed, moved or deleted on the agent's own initiative.
4. `dev-cli --kb job done <id> --detail "..."`.

## Jobs

A flow that runs for a while, or ends without a draft, records itself: `dev-cli --kb job start --kind
capture|research|daily|audit|project-context --subject "..." [--vault NAME]`, then `job done <id>` or
`job fail <id> --detail "..."`. A draft made for that job names it (`create-draft --job <id>`) instead of
opening its own. `dev-cli --kb status` and `job list` show them. The record is local to the machine.

## Later flows (not in this release)

Research to knowledge (a research agent gathers sources, a knowledge agent writes, an auditor checks),
daily review (the day summed up into `01-Daily/`) and project context (`Overview.md` kept up to date) follow
the same rule: they end with drafts waiting for the user.
