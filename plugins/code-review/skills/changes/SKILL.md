---
name: changes
description: >
  List what changed between two revisions (tags, branches or commits) of one or more Spring services:
  first the business flows BA/Test must accept (business words, no class names), then for developers a
  copy-ready config block, commits grouped by ticket, API (endpoints served and Feign calls, request/
  response fields, breaking changes), Kafka, database (schema per table, migrations, data changes and
  seeds, entity mismatches), dependencies, and links between services (a changed endpoint another
  service calls, a shared topic). Writes one note per service into the Obsidian vault set in
  ~/.dev-cli/.env (<dir>/<repo>/<yyyymmdd-HHMM>-<from>~<to>.md), then runs the vault's sync. One subagent per service (Sonnet), publishing on Sonnet. Read-only on the repositories. Use when
  the user says "list the changes between 2 tags", "what changed from v1.4 to v1.5", "what does this release change",
  "compare tags", "business, configuration, database changes between", "technical changelog", "changes between
  staging and release of the services", "what changed between". For merge risk before merging one branch
  into another, use code-review:compare instead.
argument-hint: "[from=auto] [to=HEAD] [--services a,b | --all <directory>]"
effort: medium
---

# Changes between two revisions (tags, branches, commits)

Two groups of readers: BA/Test need to know which business flows to accept (section 1), developers need the changes to configuration, API, Kafka,
database, schema, seeds (sections 2–9, short, in tables). One report per service following
`references/changes-template.md`, written into Obsidian; with several services, one more summary note. Unlike `compare`: it does not ask "is the merge safe" but "what has
changed from A to B".

```bash
D="${CLAUDE_PLUGIN_ROOT}/scripts"
T="${CLAUDE_PLUGIN_ROOT}/skills/changes/references/changes-template.md"
# if empty: D="$(dirname "$(find ~/.claude -path '*code-review*/scripts/ref_changes.py' | head -1)")"
#           T="$(dirname "$D")/skills/changes/references/changes-template.md"
```

`$TMP` = the session scratchpad (or `mktemp -d`); `OUT="$TMP/changes"`. Do not write files into the repo.

## Step 0 — Vault

```bash
python3 "$D/obsidian_note.py" check
```

Exit 3 (not configured or wrong path): stop, tell the user to add to `~/.dev-cli/.env`:

```text
OBSIDIAN_VAULT=<vault folder, the one holding .obsidian/>
BRANCH_COMPARE_OBSIDIAN_DIR=code-changes        # optional, subfolder in the vault
```

Only when the user agrees, write into the repo's `review-reports/` for now instead of the vault.

## Step 1 — Scope

- **Revisions**: `from` and `to` are tags, branches or commits. Only one revision given ("what does release v1.5 change"): `to` is
  that one, `from=auto` (the tag just before). Nothing given: ask one question.
- **Services**:
  - one service: the repo you are in, or the repo the user names;
  - several services: a list of names or "everything in <directory>":

    ```bash
    python3 "$D/ref_changes.py" --discover <directory> --from <from> --to <to> --format text
    ```

    Run the `ok` lines that have commits. Put `skip` lines in the summary with the reason; put `same` lines and `0 commits` lines there too.
- **The run's stamp** (`STAMP`), taken once for all services: `python3 "$D/obsidian_note.py" stamp`
  (form `yyyymmdd-HHMM`). Note name: `<STAMP>-<from>~<to>.md` in the folder named after the repo.

## Step 2 — Fetch

Each repo, only updates refs, does not touch the working tree:

```bash
git -C <repo> fetch origin --tags --quiet [<from branch> <to branch>]
```

Fetch failed: use the refs at hand, note it in the summary.

## Step 3 — One subagent per service (in parallel)

Call `code-review:service-changes`, **one subagent per service, all in the same turn** (more than 6
services: batches of 6). Model: as the agent definition says (Sonnet, effort high). For a service with a very large diff
(`range.added + range.removed` above ~15,000 lines in a `ref_changes.py --format text` run first, or a
sync/squash commit of tens of thousands of lines) call the agent with `model: opus` (leaving the agent's default effort): it reads
more before concluding and reports fewer false things. If the user names a model/effort, follow that. Prompt for
each subagent:

```text
REPO=<absolute path>
FROM=<from>  TO=<to>
SCRIPTS=<absolute D>
TEMPLATE=<absolute T>
OUT=<absolute OUT>
[DIALECT=<mariadb|postgresql|...> if the user names one]
Write the change report of this service following the template.
```

Do not do the subagent's work yourself while it is running. Result: a line `OK <repo>` (paths of `.md`, `.json`)
or `FAILED <repo>: <reason>`. No `.md` file counts as an error; do not make up content in its place.

Check each report quickly before writing it to the vault: all 8 sections, no secret values (`grep -nEi
'password|secret|token' <file>` may show only key names or `<secret>`), the commit count matches the JSON.

## Step 4 — Summary of the run (several services)

```bash
python3 "$D/ref_changes.py" --cross "$OUT"/*.json --format text > "$OUT/cross.md"
```

Write `$OUT/summary.md` (no front matter; the "Business flows to accept" part per service is extracted by
`obsidian_note.py index` itself from section 1 of the reports, do not copy it here):

- 3–5 lines for the whole run: business flows to accept across services, work to do;
- **Links between services**: the `cross.md` table (changed endpoints another service calls through Feign; shared
  topics), add "what to do" to each row;
- **Breaking changes and deploy work** grouped by service, deploy order if there are dependencies (the provider first);
- **Could not run**: `skip`/`FAILED` services and the reason.

One service: write no summary (the service report is enough).

## Step 5 — Write into Obsidian

Call `code-review:vault-publisher` (model Sonnet):

```text
SCRIPTS=<absolute D>
STAMP=<the run's stamp>
REPORT=<OUT>/<repo>.md JSON=<OUT>/<repo>.json      (one line per service)
[SUMMARY=<OUT>/summary.md                          (only with several services)]
```

The subagent writes each note, the summary note (if any), then runs the vault's sync command in Obsidian
(`obsidian_note.py sync`: Obsidian's CLI runs the command `git-vault-sync:sync`, then waits for the notes to be committed).
Obsidian not open (exit 5): the notes are still in the vault, tell the user to open Obsidian (a plugin with sync on
startup enabled will sync by itself). Do not run git in the vault yourself.

Notes are at `<vault>/<BRANCH_COMPARE_OBSIDIAN_DIR>/<repo>/<STAMP>-<from>~<to>.md` (the repo folder is created
if missing); the summary at `<vault>/<BRANCH_COMPARE_OBSIDIAN_DIR>/_tong-hop/<STAMP>-<from>~<to>.md`.
Service notes have the properties `repo, from, to, commits, breaking, migrations, findings_high, tags` (queryable
with Dataview). Running again with the same stamp overwrites the skill's own notes; notes written by someone else are not
overwritten (exit 4, report it).

## Step 6 — Answer

In the chat only a few lines: one line per service (commits, breaking, migrations, high warnings), the most important link between
services, the path of the summary note, the sync state (committed/pushed, or not yet and why). Telegram only when the user asks (skill
`dev-tools:telegram`).

## Do not

- No checkout, merge, rebase, push, commit; write nothing into the repo; no build, no tests.
- Do not print secret values, tokens or URLs with passwords into the chat, the report or the vault.
- Do not conclude from a flag without having read the code; no guessing beyond the diff; no remarks about the commit authors.
- Do not delete or rename notes in the vault; do not write outside the configured folder.
