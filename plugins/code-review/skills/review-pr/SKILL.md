---
name: review-pr
description: >
  Review a pull request (Bitbucket Server/DC, or any two git branches) of a Spring Boot service, a
  front-end app (React/Next.js, Vue/Nuxt, Angular, Svelte) or a repository with both: for each commit,
  what it does; how far the change reaches (impact); config keys and database migrations (Flyway,
  Liquibase YAML/XML/SQL) compared with what each environment overrides; Kafka risks; for front-end,
  routes and screens, API calls, environment variables, dependencies and front-end security rules; and
  a deep line-by-line code review by the code-reviewer agent (Opus). Reads the PR (title, author, merge
  status, CI builds) from Bitbucket when configured, scans the git range locally, never checks out,
  merges, approves, comments or pushes. Writes the report from a fixed Markdown template and, only when
  asked, sends that Markdown file to Telegram through dev-tools. Use when the user asks to review a PR
  or a branch range, or says "review PR", "review pull request", "check this PR", "review PR #13",
  "review the feature branch into staging", "review front-end code", "does this PR have a migration",
  "what config does this PR change", "send the review result to Telegram".
argument-hint: "<PR link | --pr <number> | --base <target branch> --head <source branch>> [--send-telegram]"
effort: medium
---

# Review PR (Spring Boot and front-end)

Three mandatory questions, in this order:

1. **What each commit does** — list by commit, grouped by subject.
2. **How far the impact reaches** — API, business, data, Kafka, runtime, rollback.
3. **Is there a config or database change** — which key, which environment overrides it, which migration, what risk.

Then the code: the `code-review:code-reviewer` agent (Opus) reads each changed file and looks for real defects (Step 3b).
Template: `references/report-template.md`. Checklist: `references/checklist.md`. The plugin's scripts:

```bash
D="${CLAUDE_PLUGIN_ROOT}/scripts"
# if empty: D="$(dirname "$(find ~/.claude -path '*code-review*/scripts/pr_scan.py' | head -1)")"
```

Temporary folder for JSON/patch: the session scratchpad (or `mktemp -d`), **do not write into the repo**.

## Step 1 — Identify the PR and the two branches

- **A PR link or PR number is given** and Bitbucket is configured (`python3 "$D/bitbucket_pr.py" doctor` reports `auth: ok`):
  ```bash
  python3 "$D/bitbucket_pr.py" info "<PR link>" --format text      # or: info --pr 13
  python3 "$D/bitbucket_pr.py" info "<PR link>" > "$TMP/pr.json"
  ```
  Take: title, author, source/target branch, source head commit, `merge` (canMerge, conflicted, vetoes),
  `builds` (CI), reviewers. GET only; no approve, comment or merge.
- **Only the source branch name is given**: `bitbucket_pr.py find --source <branch> [--target <target>]` to find the PR number.
- **Bitbucket not configured** (exit 3) or the user gave two branches only: carry on with the two branches. The PR/CI
  cells of the report say "no information (Bitbucket not read)". When a branch is unclear, ask **one** question, do not guess.
- Exit 4: the PR or repo does not exist. Exit 5: network/TLS; for an internal CA declare `BITBUCKET_CA_BUNDLE`,
  **never turn certificate checking off**.

## Step 2 — Fetch and check the commits

```bash
git fetch origin <source branch> <target branch>     # only updates remote-tracking refs
```

With `pr.json`: run `info` again with `--repo .` and look at `local.matches`. `false` means
`origin/<source>` differs from the PR's head commit (someone just pushed) — fetch again or say which commit is being reviewed.

## Step 3 — Scan the git range

```bash
python3 "$D/pr_scan.py" --base origin/<target> --head origin/<source> [--pr <number>] \
  --patch-file "$TMP/pr.patch" > "$TMP/scan.json"
python3 "$D/pr_scan.py" --base origin/<target> --head origin/<source> [--pr <number>] --format text
```

`scan.json` has:
- `range`: commits, files, ±lines, authors, dates, `dialect` (the DB detected: mariadb/mysql/postgresql/...),
  `merge` (local trial merge: `clean` / `conflict` + files / `unknown`), `touches_build`, `report_name`.
- `commits`: each commit, `categories`, `flags`.
- `findings` sorted by level: SQL per DB, Liquibase operations, master changelog, Flyway (duplicate/out-of-order
  version), old migration modified, new migration not included yet, config (ddl-auto, actuator,
  secret, Kafka group/offset/topic, timeout, profile), Java (JPA, transaction, endpoint, Kafka listener,
  hardcoded topic, soft delete, security).
- `config_changes`, `migrations`, `dependencies` (Maven/Gradle; `package.json` with old → new version).
- `range.stack`: `spring`, `frontend`, `node` (one repo can have several). `frontend`: `routes` (pages,
  screens), `api_clients`, `config` (next/vite/tsconfig…), `i18n`, `env_keys` (environment variables newly
  read), `api_calls` (API paths added/removed). `fe-*` flags: XSS, `eval`, token in web storage, public variable
  with a secret's name, hardcoded URL, `target=_blank` without `rel`, login guard added/removed, major dependency upgrade.
- `review_files`: changed source files (no tests, no generated files), most changed first — the input of Step 3b.

If the DB is detected wrongly, run again with `--dialect mariadb|postgresql|...`. The script prints no secret values.
Exit 2: read the error line (usually a ref not fetched).

## Step 3a — Read the project ledger

Get the lessons already known about the files about to be reviewed: confirmed rules, old `hot` entries, flags that were false before (`fp`).

```bash
dev-cli --ledger brief --project "<repo>" --skill review-pr --sections architecture,pitfalls \
  --files <review_files, comma separated> --out "$TMP/ledger-brief.md"
```

- No ledger yet, or no `dev-cli`: skip this step, do not pass `LEDGER` in Step 3b.
- The brief is only a hint. Every conclusion still needs evidence in the diff. A point marked `[recheck]` is one whose source file
  has changed since it was written: check it against the code all the more.

## Step 3b — Deep code review (subagent, runs in parallel)

Right after Step 3, if `review_files` is not empty, call `code-review:code-reviewer` (model Opus, effort high
as in the agent definition) **in the background**, then carry on with Steps 4–5 while waiting:

```text
REPO=<absolute path of the repo>
BASE=<range.merge_base>  HEAD=<range.head_sha>
STACK=<range.stack>
FILES=<review_files: paths, most changed first; at most ~60 lines>
INTENT=<PR title + description, or the commit subjects>
LEDGER=<absolute $TMP>/ledger-brief.md   (only when Step 3a created the file)
OUT=<absolute $TMP>/code-review.md
```

Do not read the same files yourself while the agent is running. When the agent is done: read `OUT`, **re-check each 🔴 item
in the code** (`git show <head>:<file>` around the cited line) and drop items without evidence; write the rest
into section 4 of the report, together with the agent's "Not read", "Not assessed" and "Questions for the author"
lines as they are (drop no line, do not turn "not assessed" into "no defects"). If the agent reports an error (missing
input, cannot read): write "code not reviewed in depth" and the reason.

A PR that belongs to a task with a plan (the user gives the plan path): add the line `PLAN=<absolute path of the plan>`;
`OUT` then also has an "Against the plan" table (which items are done, deviates, missing, out of plan); put that table into section 4.
Without a plan, do not pass `PLAN`.

## Step 4 — Cross-check the environment configuration

When `config_changes` touches a packaged file (`application*.properties|yml`) or there is a Kafka flag:

```bash
python3 "$D/env_overrides.py" --service <service> --scan "$TMP/scan.json" \
  --keys spring.kafka.consumer.auto-offset-reset --format md
```

The result is a key × staging/uat/production table: "overridden: `value`" or "—" (the value in the code is used).
This is the table of section 3.2 of the report. Conclude from it:
- a key changed in the code that **every environment overrides** → the change has no effect (say so);
- a new key without a default that an environment does not have → the app may not start;
- a new Kafka group + an environment that sets `auto-offset-reset=earliest` → the whole topic history is read again (🔴).

Needs the app-config-review plugin (`APP_CONFIG_*`). Without it: leave the table out, write "environment configuration
not cross-checked". Service name: the folder in the config repo (`spring.application.name` or the repo name).

Front-end: every key in `frontend.env_keys` must be present where build/deploy is configured (`.env.example`,
`.env.<environment>`, Helm values, Dockerfile `ARG`/`ENV`, pipeline). `NEXT_PUBLIC_*`/`VITE_*`/
`REACT_APP_*` variables are baked in at build time: changing a value needs a rebuild, not only a restart.

## Step 5 — Read selectively

Do not read the whole diff when it is large. Priority:

1. **Every migration** in `migrations`, the whole file (`git show origin/<source>:<file>`). For a master changelog:
   include order, whether an existing include was changed.
2. **Config files** with changes, together with the override table of step 4.
3. **Commits with a** `high`/`medium` flag: `git show <sha> -- <file>`.
4. Changed **controllers, entities, Kafka consumers**: the changed part (`git show -U5 <sha> -- <file>`).
5. The calling side of an API whose contract changed (another repo) only when the user has that repo; otherwise state "client not checked".
6. **Front-end**: `frontend.routes` (which screens change, login/permission guards), `frontend.api_calls` and
   `api_clients` (paths, payloads against the backend), `fe-config` (next/vite config, middleware), `i18n`
   files (are the new keys there in every language), `package.json` (major bumps, new libraries).

Above ~500 lines of diff: say that the review concentrates on 1–4.
Do not use `git checkout`, `stash`, `reset`, `merge`, `push`. Do not build or run tests unless the user
asks; if they are not run, say so in the report.

## Step 6 — Write the report

Follow `references/report-template.md` exactly:

- **Head of the report**: the PR / Branches / Scope / Authors / Merge / CI table, then a summary paragraph.
  - *Merge*: from Bitbucket (`merge`) if available, with the result of the local trial merge (`range.merge`); state
    `touches_build` (does it touch `pom.xml`/Gradle).
  - *CI*: `builds.summary`; on "no build status" write ⚠️ no evidence yet of a green build/test.
- **1. What each commit does** — grouped by subject, one line per commit (1 sentence, business or
  technical, with the requirement code if the commit has one). Do not copy the commit message verbatim.
- **2. Impact assessment** — items by level 🔴 / 🟡 / 🟢 / ⚪. Each 🔴 has "To do before deploy".
  Code problems (bug, performance, convention) go here, with `file:line` or the method name.
- **3. Config and database migration** — 3.1 migrations (table + details of high-risk files + SQL to check
  the data before running), 3.2 config (key diff + override table per environment), 3.3 front-end (screens,
  API calls, environment variables, dependencies), 3.4 work outside the repo (# / task / where: Infra, DBA, Dev). If there is
  nothing, write "None"; do not drop the section.
- **4. Code review** — the re-checked defect table of Step 3b (level / file:line / problem / consequence / suggestion),
  with "Not read", "Not assessed" and "Questions for the author" (with `PLAN`, also the "Against the
  plan" table). 🔴 items here also go to section 2.
- **Conclusion** — overall assessment, Approve / Request Changes / Needs Discussion, the things that must be settled.

Grading rules:

- 🔴 always: `fe-xss-html` or `fe-public-secret` confirmed in the code, `migration-existing-changed`, `lb-include-changed`, `flyway-duplicate-version`,
  `kafka-replay-risk` (or a new group + an environment set to earliest per step 4), `ddl-auto` create,
  `actuator-exposed`, a confirmed hardcoded secret, merge conflict.
- `DROP`/`TRUNCATE`/`RENAME`/column type change/`dropTable`/`dropColumn`/`renameColumn`/`modifyDataType`:
  🔴 or 🟡 with the condition to check; confirm by reading the statement, the flag is only a hint.
- New UNIQUE, new NOT NULL, `PERSISTENT` generated column, index on a large table: 🟡, with SQL to check for
  duplicate/NULL data and a note on the maintenance window.
- Other `medium` flags: check before grading; without evidence that it is wrong, do not report it as a defect.
- Every conclusion has evidence: file, line, key name, table name, topic name. No guessing beyond the diff.
- Constructive tone, speak about the code, not about the person who wrote it.

**Save the file**: `review-reports/<range.report_name>` in the repo (or the folder the user names). This is
the only file the skill writes into the repo; no `git add`, no commit. Report the full path. Files in `$TMP`
need not be kept.

## Step 6b — Write lessons to the ledger

After the report is written, add **one** entry to the project ledger (dev-cli picks where it is stored: the vault, or `.dev-cli/`
of the repo when there is no vault).
The entry takes its content only from the 🔴/🟡 items **re-checked in the code**, and records only what the next review needs to know:

- `hot`: a place that keeps breaking, starting with the path;
- `pitfall`: a kind of defect that repeats;
- `fp`: a `pr_scan` or agent flag confirmed to be false;
- `env`: per-environment configuration that is easy to get wrong.

With nothing worth remembering, **add no entry**: dev-cli refuses an entry with no line (a summary alone, or
`- —`), and a `hot` line whose path is not in the repo. Reuse a `#tag` already in the brief when it is the same kind.

```bash
printf '%s\n' "<summary ≤80 characters>" "- hot: <path> — <why> #tag" |
  dev-cli --ledger add --project "<repo>" --skill review-pr --ref "PR #<number>" --entry -
```

- The command prints `promotion candidate`: ask the user whether to make it a rule, per the `project-ledger` rule (the
  confirmation code is typed back by the user).
- The command prints `warning: nearly the same summary as <id>`: the entry was written; it is a repeated defect, say so in the
  answer and next time reuse that entry's `#tag`.
- A format error: fix it and run once more. Other errors: write one line in the answer, do not block the report.

## Step 7 — Send to Telegram (only when the user asks)

Do not send on your own. Only when the user says "send to Telegram", "send the result", "send the report", or passes
`--send-telegram`: send **the report `.md` file itself** from Step 6, do not compose a summary message.

1. The report must already be saved to disk (`review-reports/<range.report_name>`, absolute path). Before sending,
   check that the file holds no secret value, token or URL with a password (`grep -nEi 'password|secret|token|://[^/ ]+:[^@ ]+@'`
   may show only key names or `<secret>`); if it does, fix the report first.
2. Send exactly once through the `dev-tools:telegram` skill:
   ```bash
   python3 "<dev-tools path>/skills/telegram/scripts/send_telegram.py" send "<absolute path of the .md file>" --yes
   ```
   add `--topic <id>` if the user names a topic, `--group <chat id | @username>` if the user
   clearly names a group other than the saved one; or call the subagent `dev-tools:telegram-sender` with
   the absolute path of the file and the sentence "the user asked to send this file". The dev-tools path:
   `${CLAUDE_PLUGIN_ROOT}/../dev-tools` or `find ~/.claude/plugins -path '*dev-tools*/skills/telegram/scripts/send_telegram.py' | head -1`.
3. "Sent" only when the command exits 0 and prints `sent.`. If it is refused (file name looks like a secret file, over 50 MB…),
   do not use `--force`; report the reason and ask again.
4. Send an additional summary message only when the user clearly says they want the message too.

## Do not

- No checkout, merge, rebase, push; no approving, commenting on, declining or merging the PR on Bitbucket.
- Do not print tokens, secret values or URLs with passwords into the chat, the report file or Telegram.
- Do not turn TLS checking off when calling Bitbucket.
- Do not conclude from a flag without having read the statement/code.
- Do not drop the Config or Database section; when empty write "None".
- No remarks about the commit authors.
