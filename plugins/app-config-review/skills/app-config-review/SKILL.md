---
name: app-config-review
description: >
  Inside a code repository, review the configuration of one environment against the code that will
  run with it: config read from the Git config repositories (via app-config-access), code read from
  the matching branch (staging -> branch staging, uat -> branch release, otherwise the current code or
  a branch the user names). First looks for missing keys and for anything that stops the application
  from starting, then wrong values: wrong types, unresolved placeholders, plain-text and shared
  secrets, risky settings, staging pointing at production, drift between environments. Read-only.
  Use when the user, in a service repository, asks to review or check the config of an environment,
  or says "review the staging config", "check the uat config against the code", "is anything missing
  in the production config", "is any config missing", "will the app start", "check the config before
  deploying".
argument-hint: "--env staging|uat|production|... [--code current|<branch>] [--service name] [--compare uat,production]"
---

# Review configuration against the code

Goals, in exactly this order of priority:

1. **Is any config missing** — the code reads a key that the environment's configuration does not have.
2. **Which ones stop the app from starting** — a missing required key, a wrong value type, a placeholder nothing
   defines.
3. The rest: wrong/suspicious values, leaked secrets, pointing at the wrong environment.

Read only: never edit code, never check out, never edit/commit the config repository.

## Input

Arguments when called with `/app-config-review:app-config-review`: `$ARGUMENTS`

- `--env <environment>` is required. The user says "staging", "uat", "prod/production"... → use the exact folder
  name in the config repository (check with `app_config.py envs <service>` when unsure).
- Which code is read depends on the environment:

  | Environment | Code |
  |---|---|
  | `staging` | branch `staging` |
  | `uat` | branch `release` |
  | other (`production`, ...) | **must be specified**: `--code current` (the code that is open, uncommitted changes included) or `--code <branch>` |

  The user says "the current code" → `--code current`; names a branch → `--code <branch>` (overrides the table above).
  The environment is not in the table and the user has not said → **ask** whether to use the current code or which branch, do not guess.
  The table can be changed with the key `APP_CONFIG_CODE_BRANCHES` (default `staging:staging,uat:release`) in `~/.dev-cli/.env`.
- `--service` only when the script does not recognize it by itself (it tries `spring.application.name`, `artifactId`, the repository folder name).
- `--compare uat,production` when the user wants a comparison with other environments.
- Invoked by Claude itself → take the information above from the request; the current folder must be the service's code repository.

## Workflow

1. **Run the script** from the code repository folder (the script is in `scripts/` next to this SKILL.md file; the
   library that reads configuration is shared with the skill `app-config-access` in the folder next door):

   ```bash
   python3 "<skill folder>/scripts/config_review.py" --env <env> [--code current|<branch>] --json
   ```

   Always add `--md review-reports/config-review-<service>-<env>-<YYYYMMDD>.md`: the script creates the folder itself and
   writes a **draft** of the report exactly after `references/report-template.md`. The draft holds findings not yet
   checked and the script's own cell wording; step 3 edits it into the final report. The report is a `.md` file, not
   `.txt`; do not write another file in its place. It is the only file the skill may write into the code repository;
   never `git add` or commit it.

   The branch is `git fetch`ed on its own and then read through git objects: the working tree and the checked-out branch
   are not changed. Exit 1 = there is an `error` (not a broken script); 2 bad arguments/`--code` missing/several services;
   3 not configured (run `app_config.py doctor`, see the skill `app-config-access`); 4 branch/service not found;
   5 git/network error.
2. **Confirm**, starting with those with `startup: yes` (saying the app cannot start is the heaviest conclusion,
   it must be certain): read the place where the code uses that key (`used` in the result, read on the right branch:
   `git show origin/<branch>:<file>`) and the configured value (`app_config.py show ...`). Check whether the key is
   really required — there may be `@ConfigurationProperties`, a default somewhere else, or it is only
   `${...}` in a log/SQL string that the script misread. If wrong, drop it from the table and say that it was removed.
   Then move to the suspicious `error` and `warn` ones. `references/rules.md` says when each rule is right or wrong.
   Never turn an unverified finding into a conclusion.
3. **Report** in English, **briefly**, after the standard template `references/report-template.md`: the opening
   part, exactly the 3 parts below (**one table per part**), notes. The data comes from `sections.missing`,
   `sections.wrong`, `sections.actions` of `--json` (the script has sorted them: what stops the app from starting
   comes first).

   **Edit the `.md` draft in place** (Edit), do not rewrite it from scratch:
   - remove the rows that step 2 ruled out, record them under "Removed after checking";
   - rewrite the `cause`/`action`/`state` cells in plain English, one sentence per cell;
   - merge keys with the same error into one row;
   - update the **Start-up** line and the **Total** line when the numbers change after the removals.

   Opening part (4 bullets): service and environment, commit of the config repository, branch + commit of the code read
   (or "current code, with uncommitted changes"), environments compared with, and the start-up conclusion: *"N errors stop
   the app from starting"* / *"no error blocks start-up"* / *"not checked because the code was not read"*.

   **1. Missing config**

   | Key | Blocks start-up | Why it is missing | Current state | Read by code at |
   |---|---|---|---|---|

   - `Blocks start-up`: `Yes` (`startup: yes`), `Maybe` (`maybe`), `No` (empty).
   - If no key is missing, write one line "No key is missing." and drop the table.

   **2. Wrong or suspect config**

   | Key | Blocks start-up | Cause | Current state | Used at |
   |---|---|---|---|---|

   - `Cause` is a short rendering of `cause`, one sentence.
   - `Current state` comes from `state`. **Never print a secret value**: keep the `<secret>` /
     "plain text..." that the script returns.
   - Several keys with the same error (for example 5 plain text secrets) are merged into one row, the Key column lists the keys.

   **3. What to do**

   | # | When | What to do | Key |
   |---|---|---|---|

   - `When`: `before deploy` → "Before deploy", `high` → "Soon", `later` → "Later".

   In chat, answer with the content of the final report (after editing) and the full path of the `.md` file.

   After the 3 tables, if needed, add at most 3 bullets for the `Notes` part (keys that use the code's
   default value, keys nothing reads...). Many `possibly-unused` keys: remind to declare `APP_CONFIG_LIBRARY_PREFIXES`.
   A systemic problem (every service stores passwords in plain text) is said **once**. Do not copy the whole
   output of the script.
4. **Real fixes** only when the user clearly asks: they edit in the config repository, or work on a clone of
   their own, not in the cache folder.

## Do not

- **Never print a secret value** (the script prints only the key name and `file:line`; the same when reading the real file).
- Never check out, stash, reset or switch branch in the code repository; never edit/commit/push the config repository.
- Never conclude "the configuration is fine" when the script could not read the code (`--no-code`) or skipped a compared
  environment: state exactly the scope that was checked.
- Never send the results to an outside service when the user did not ask.
