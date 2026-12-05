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

## Capture (drafts and approval)

1. **Search first**: is there a note on the subject already? Then the draft revises it.
2. Choose the vault (ask when unclear), the type, the domain, the project if any.
3. `create-draft` from the type's template; fill it following `KNOWLEDGE_RULES.md`.
4. `validate` until it passes: properties, links, sections, nothing that looks like a secret.
5. `move-to-review`, then tell the user the path of the draft and, in two or three lines, what it says.
6. Stop. The user reads it in Obsidian (and may edit it), then approves (`publish` with their code, or the
   web page), asks for changes (`update-draft`) or rejects (`reject`).

One request, a few drafts. Never prepare drafts in bulk without being asked.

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

## Later flows (not in this release)

Research to knowledge (a research agent gathers sources, a knowledge agent writes, an auditor checks),
daily review (the day summed up into `01-Daily/`), knowledge audit (duplicates, missing sources, broken
links, stale notes, forgotten drafts) and project context (`Overview.md` kept up to date) follow the same
rule: they end with drafts waiting for the user.
