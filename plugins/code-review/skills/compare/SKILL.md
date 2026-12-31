---
name: compare
description: >
  Compare two branches of a service before merging one into the other, by default staging into
  release (both can be named). Lists the commits the target is missing with what each does, and
  separates the ones already there (cherry-picked), reverts, and hotfixes only on the target that need
  merging back. Then judges what the merge would really change, from a trial merge: Kafka topics,
  groups and message classes; database migrations (Flyway, Liquibase); config keys, required keys and
  environment files compared with each environment's config; dependencies; API; merge conflicts;
  sensitive business code. Always writes the result to a Markdown file (review-reports/*.md) from a
  fixed template. Read-only: never checks
  out, merges or pushes. Use when the user says "compare staging with release", "which commits on staging
  are not on release yet", "list the commits missing on release", "assess merging staging into release",
  "what does merging staging into release affect", "which commits are only on release", "compare staging and
  release".
argument-hint: "[source branch=staging] [target branch=release] [--service <name>] [--send-telegram]"
effort: medium
---

# Compare branches before merging (by default staging → release)

Answer in this order:

1. **Which commits are still missing on the target branch**, and what each commit does. Cherry-picked commits do not count.
2. **What merging really changes, and how far it reaches**: Kafka, migration, config, dependency, CI/CD,
   API, conflicts, sensitive business areas.
3. **What has to be done**: before the merge, before the deploy, after the merge.

Template: `references/report-template.md`. Checklist: `references/checklist.md` (read at Step 4).

```bash
D="${CLAUDE_PLUGIN_ROOT}/scripts"
# if empty: D="$(dirname "$(find ~/.claude -path '*code-review*/scripts/branch_compare.py' | head -1)")"
```

`$TMP` = the session scratchpad (or `mktemp -d`). **Do not write temporary files into the repo.**

## Step 1 — The two branches

The source defaults to `staging`, the target to `release`; if the user names other branches, use those. Run
inside the service's repo; if it is not a git repo, ask for the path (one question).

```bash
git fetch origin <source> <target>     # only updates origin/<branch>, does not touch the working tree
```

Cannot fetch (network, permissions): carry on with the refs at hand, write the date of each branch's head commit in the report.

## Step 2 — Scan (one command)

```bash
python3 "$D/branch_compare.py" --source <source> --target <target> \
  --out "$TMP/compare.json" --patch-file "$TMP/merge.patch" --format text
```

A bare name prefers `origin/<name>`. What is printed is the summary; details are in `compare.json`:

- `range`: ref, sha, date, merge-base; `merge` (trial merge: `clean` / `conflict` + files / `unknown`);
  `diff_basis` (`merge-result` = target → trial merge result; `merge-base` when a trial is not possible);
  `diff_from`/`diff_to`; `counts`; `dialect`; `env_check_keys`; `report_name`.
- `commits.missing`: commits to bring over, with `tickets`, `categories`, `flags`, `areas`; `copies` = the
  duplicates with the same content in the source (a branch merged twice), listed in `commits.duplicates`, counted once.
- `commits.maybe_on_target` (same title, different content), `already_on_target` (same content or
  cherry-pick -x), `reverted` (commit/revert pairs within the batch), `no_net_effect` (merging changes no file
  of the commit).
- `target_only` (hotfixes on the target; `back_merge_effect` = whether a back-merge is needed), `partial_tickets`,
  `conflicts` (file + the commits of both sides), `target_only_migrations`.
- `findings` on the real change: the rules of `pr_scan.py` (SQL per DB, Liquibase, Flyway, config,
  Kafka, Java) plus `config-required-key`, `config-target-env-file`, `config-source-env-file`,
  `config-staging-value`, `kafka-topic-declared`, `message-field-*`, `message-schema-changed`,
  `dependency-snapshot`, `version-changed`. Also `config_changes`, `required_keys`, `migrations`.

Exit 2: read the error line (usually a branch not fetched). DB detected wrongly: `--dialect mariadb|postgresql|...`.
Target environments other than uat/prod: `--target-envs uat,prod`.

## Step 3 — Cross-check the environment configuration

When there are `config_changes`, `env_check_keys` or Kafka flags:

```bash
python3 "$D/env_overrides.py" --service <service> --scan "$TMP/compare.json" \
  --keys "<range.env_check_keys>" --envs staging,uat,production --format md
```

The key × environment table ("overridden: `value`" or "—") is the table of section 2.3. A required key that is
"—" on uat/production → 🔴. Needs the app-config-review plugin (`APP_CONFIG_*`); without it write "environment
configuration not cross-checked". Service name: the folder in the config repo (`spring.application.name` or the repo name).

## Step 4 — Read selectively, grade by the checklist

1. **Missing commits**: subject + body; when the title is vague or flagged, `git show --stat <sha>` then the changed part.
2. **Migrations** in `migrations`: read the whole file (`git show <diff_to>:<file>`).
3. **Files with high/medium flags**: the real change `git diff <diff_from> <diff_to> -- <file>`.
4. **Conflicts**: the source side `git diff <merge_base> <source_sha> -- <file>`, the target side
   `git diff <merge_base> <target_sha> -- <file>`; say clearly whether the logic is the same or different.
5. **`maybe_on_target`**: `git show` both commits; when the content matches, class it as "already there".
6. **`partial_tickets`, `areas`**: whether the missing part is something the part already there needs.

Patch above ~500 lines: concentrate on 1–4 and say so. No checkout, stash, reset, merge, push. Do not build
or run tests unless asked; if they are not run, say so in the report.

## Step 5 — Write the report to a Markdown file (mandatory)

The result is always **one `.md` file** written exactly per `references/report-template.md`, even when the user
only asks a quick question or no commit is missing (the report then says clearly "`<target>` already has all commits of
`<source>`"). Do not output `.txt`, `.html` or answer only in the chat; in the chat give only a few lines of summary with
the file path.

- **Section 1** lists all of `missing`, `maybe_on_target`, `target_only`, `partial_tickets`. `already_on_target`,
  `no_net_effect`, `reverted` are merged into a short table (above 10 rows write the number + a few examples).
- **Section 2** follows the 8 groups of the checklist; an empty group says "None", do not drop the item.
- **Section 3** the work to do: before the merge, before/during the deploy (# / task / where: Infra, DBA, Dev), after the merge
  (back-merge hotfixes).
- **Conclusion**: Can be merged / Merge after handling / Should not be merged yet, with the things that must be settled.

Grading:

- 🔴 always: a merge conflict nobody has resolved; `migration-existing-changed`, `lb-include-changed`,
  `flyway-duplicate-version`, `kafka-replay-risk` (or a new group + an environment set to earliest);
  `config-required-key` that the target environment does not have (table of Step 3); removing/changing a message field when the consumer is in
  another service; a ticket partly brought over where the missing part is a migration or config; a confirmed hardcoded secret.
- DROP/TRUNCATE/RENAME/column type change: 🔴 or 🟡 with the condition to check, after reading the statement.
- Other flags: check before grading; without evidence do not report them as defects. Every conclusion has evidence
  (file, line, key, table, topic). No guessing beyond the diff. No remarks about the commit authors.

**Save the file**: `review-reports/<range.report_name>` in the repo (name of the form
`compare-<source>-to-<target>-<repo>-<YYYYMMDD>.md`), or a folder the user names but still with the
`.md` extension. This is the only file the skill writes into the repo; no `git add`, no commit. Report the full path.

## Step 6 — Telegram (only when the user asks)

Do not send on your own. When the user says "send to Telegram" or passes `--send-telegram`: write a plain-text version
under ~1500 characters (branches, number of missing commits, the 🔴 items, work outside the repo, conclusion, report path; no
secret values), send it once through the `dev-tools:telegram` skill (or the subagent
`dev-tools:telegram-sender`). "Sent" only when the command exits 0. Send the `.md` file only when told so clearly.

## Do not

- No checkout, merge, cherry-pick, rebase, push; do not create or merge a PR.
- Do not print secret values, tokens or URLs with passwords into the chat, the report or Telegram.
- Do not conclude from a flag without having read the statement or the code.
- Do not drop any section of the template; when empty write "None".
