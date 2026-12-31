# Document standards of dev-workflow

> Applies to every file in `<vault>/workflows/dev-workflow/`: `_project.md`, `00-task.md`, `1-report.md`,
> `1-report_summary.md`, `2-plan.md`, `2-plan_summary.md`, `3-log.md`, `4-ticket.md`, `_index.md`. The agent reads
> the part it needs with `dev-cli --workflow standards dev-workflow <doc>`: the command prints section 1, section 2
> and the section of `<doc>`, not the whole file. `dev-cli --workflow check` checks what a machine can check; the
> rest is the writer's responsibility.
> Spec: dev-cli `instructions/WORKFLOWS_INSTRUCTIONS.md`. This file belongs to the workflow `dev-workflow` in
> agent-resource (`workflows/dev-workflow/`); dev-cli only reads it.

<!-- standards:common -->
## 1. Who writes what

**The user can edit every text document** (report, plan, ticket, project, the "Summary" section of a task) directly
in Obsidian, at any time. There is no lock: after editing, **the user decides what comes next** (for example: after
editing the plan, they tell the agent to re-check the report). The agent does not move to another step on its own,
and does not redo a document the user just edited.

Each project has a **local git repository** (outside the vault, no remote): after the agent writes, dev-cli commits
under the agent's name (when the agent used Write / Edit itself, it calls `dev-cli --workflow seen --doc <doc>` right
after); a file changed outside dev-cli is an edit by the user, dev-cli commits it under the user's name, writes an
`edit` line naming **which sections** changed and marks it "not seen". Before continuing, the agent runs
`dev-cli --workflow diff --doc <doc> --seen` for each document `show --brief` reports as changed, and reads the diff
instead of reading the whole file again. A hook blocks the agent from writing into a document that has unseen
changes.
History of each document: `dev-cli --workflow history --doc <doc>`.

On the agent's side: subagents write no file in the vault, they read and return content (section 9); the main
conversation or dev-cli writes.

| Document | File | Who writes | How | Limit |
|---|---|---|---|---|
| project | `_project.md` | dev-cli (frontmatter, generated blocks) + user | `onboard`; the user edits the text sections | 8 KB |
| task | `00-task.md` | dev-cli; the user edits "Summary" | the agent uses commands (`summary`, `step`, `log`); generated blocks are rebuilt after every command | 16 KB |
| report | `1-report.md` | agent (main conversation) + user | Write / Edit or Obsidian, then `check` | 60 KB |
| report_summary | `1-report_summary.md` | agent + user | `summary-writer` drafts, the main conversation checks and writes; redone every time the report changes | 5 KB |
| plan | `2-plan.md` | agent + user | Write / Edit or Obsidian, then `check` | 60 KB |
| plan_summary | `2-plan_summary.md` | agent + user | like `report_summary`, redone every time the plan changes | 5 KB |
| log | `3-log.md` | dev-cli (command `log`, commit hook); the user can add lines by hand | **append only**, old lines are not changed | 300 characters / line |
| ticket | `4-ticket.md` | dev-cli writes the first version from the agent's draft; after that agent + user | `ticket --write` the first time and when the user asks to regenerate (the old version is kept); between the two it is edited freely | 50 KB |
| index | `_index.md` | dev-cli | regenerated after every command that changes state | |

The hooks of the plugin `dev-workflow` bind only the agent: they block the agent from using Write / Edit directly on
`00-task.md`, `3-log.md`, `_index.md` (to keep the form dev-cli reads), and block every write into the workflow folder
when the command comes from a subagent. Nothing blocks the user editing in Obsidian.

## 2. Common standards

### 2.1. Language and style

- English. Technical terms keep their original form when they are real names (`outbox`, `consumer`, class names,
  table names, configuration keys).
- Short sentences, a clear subject, active voice. One idea per line. No introduction, no conclusion, no restating of
  the assignment.
- From 3 items up with the same properties: use a table, not a long bullet list.
- No emoji, except `⚠` before a real warning.
- Write for a reader two weeks later, with no context: full names (service, environment, branch), do not write "as
  above", "yesterday's bug".

### 2.2. Dates and times

- Frontmatter and log: ISO, machine time, no seconds: `2026-12-01`, `2026-12-01T10:30` (the log uses a space:
  `2026-12-01 10:30`).
- Prose may write `01/12/2026`. A time range in logs or figures: always with the date, not only the time.

### 2.3. Names and codes

| Thing | Form | Example |
|---|---|---|
| Project | `[a-z0-9-]`, at most 24 characters | `shop` |
| Original task | `YYYY-MM-DD-HHMM_0-<slug>` (date and time of creation + `_0`), slug `[a-z0-9-]` without accents, at most 48 characters | `2026-12-01-0930_0-fix-duplicate-send` |
| Follow-up task (`new --from`) | date and time of the original task + `_<n>` (next number: `_1`, `_2`…) | `2026-12-01-0930_1-follow-up-bug` |
| Requirement (report, feature) | `R<n>` | `R2` |
| Analysis question (report, analysis) | `C<n>` | `C1` |
| Work group (plan §4): a group of work items, one Jira task, work logged on it | `V<n>`, never changed, never reused | `V1` |
| Work item (plan §4, hotfix: report §6.1) | `T<n>`, never changed, never reused | `T3` |
| Decision (plan §9) | `D<n>` | `D2` |
| Question waiting for a person to decide (log `ask`) | `A<n>`, given by dev-cli | `A1` |
| Debt (log `debt`) | `N<n>`, given by dev-cli | `N1` |

A task is called by its exact full name (or `<project>/<task>`), not by a prefix: `2026-12-01-0930-fix` does not match
`2026-12-01-0930_0-fix-duplicate-send`. Old tasks in the form `YYYY-MM-DD-<slug>` (no time) or `YYYY-MM-DD-HHMM-<slug>`
(no `_0`) keep their names.

### 2.4. Evidence and references

| Thing | How to write it | Example |
|---|---|---|
| Code | `repo:path/to/file:line` | `shop-api:src/main/java/.../OrderService.java:142` |
| Commit | `repo@hash7` | `shop-api@a1b2c3d` |
| PR | `repo#number` | `shop-api#64` |
| Jira | key | `APP-123` |
| Application log | `log(service, environment, from–to, "pattern")` | `log(shop-worker, uat, 2026-12-01 09:00–10:00, "duplicate key")` |
| Figure | value, time of measurement, source | `412 duplicate records (counted 2026-12-01 10:05, read query in assets/count-duplicates.sql)` |
| Vault note | wikilink with the full path, plus the section | `[[code-changes/shop-api/20261201-0930-release~staging#Database]]` |
| File in the task | wikilink with the full path | `[[dev-workflow/shop/2026-12-01-fix-duplicate-send/2-plan#4. Work items]]` |

- Every conclusion in a report carries **(F)** (fact, with evidence right after it) or **(S)** (inference). Without
  evidence it is (S), even when you are sure.
- Do not copy content that already exists elsewhere (code-changes report, report, plan): link to it.
- Hashes, branches and PRs come from `dev-cli --workflow show` / `ticket --facts`, they are not typed by hand.

### 2.5. Sensitive data

The vault is synced to git. **Never write**:
- tokens, passwords, private keys, cookies, connection strings with a password, URLs with `user:password`;
- customer data: phone numbers, identity document numbers, account numbers, voucher codes, customer names. Use
  counts, or mask (`09xx…123`), or an internal code that does not identify the person;
- the content of `.env` files, secret values in configuration: replace with `<secret>`.

Internal hosts: write them only when the upcode needs them and only in the ticket; name the service or the environment
instead of the URL when possible. `check` blocks patterns that look like secrets (the `no_secrets` check, the same
filter as dev-cli telegram and ledger).

### 2.6. Length and attached files

- Follow the limits in section 1. Above them `check` warns; to reduce: link instead of copying, move long parts to
  `assets/`.
- `assets/` in the task folder: `.sql` (statements for the DBA, read queries), `.json`, `.csv`, long masked logs,
  images. File name `<topic>.<extension>`, without accents. Text only links to them:
  `[[dev-workflow/shop/<task>/assets/count-duplicates.sql]]`.

### 2.7. Sections and blocks

- **Do not rename, reorder or delete a required section** (the `##` headings of the template): dev-cli reads the file
  by heading. Adding subsections (`###`) is fine.
- A section that does not apply: keep the heading, write `Not applicable: <reason>`.
- Hints `<!-- hd: ... -->`: the template's guidance. When a section is written, **delete that section's hint**. While a
  hint remains, `check` treats the section as not written.
- Generated blocks `<!-- workflow:<name> -->` … `<!-- /workflow:<name> -->`: owned by dev-cli, hand edits are
  overwritten.
- A sample table row with only the code (`| T1 | | | |`) and the other cells empty: `check` treats it as not written.

### 2.8. Markdown

- Pipe tables; a wikilink with an alias inside a table must be written with `\|`.
- Code blocks always name a language (`bash`, `sql`, `yaml`, `json`, `mermaid`).
- Checklist `- [ ]` / `- [x]` for work a person must do (ticket, debts).
- No HTML outside comments. No nested frontmatter (Obsidian only understands flat properties).

<!-- /standards:common -->

<!-- standards:project -->
## 3. `_project.md`: project profile

**Purpose:** what every task of the project needs to know and cannot be derived from the code: which repositories
belong to the project, git conventions, how to upcode, its own prohibitions. This replaces the "Conventions for
continuing work" section that each context file used to copy.

**Frontmatter** (written by dev-cli at `onboard`, changed by running `onboard` again):

| Key | Type | Meaning |
|---|---|---|
| `workflow`, `project`, `name` | text | |
| `repos` | list | repository (folder) names; the paths on the machine are in `~/.dev-cli/workflows/projects.json` |
| `jira_site`, `jira_project` | text | default Jira site and project for `create-task` |
| `environments` | list | order of the environments, default `[staging, uat, production]` |
| `ticket_stages` | list | the stages the ticket must have, default `[uat, production]` |
| `onboarded`, `updated` | date | |

**Sections:** Repo (generated block: base branch, date of the ledger knowledge) · Git conventions · Configuration and
deployment · Never · Notes.

**Rules:**
- "Git conventions" comes from the ledger knowledge (section Conventions) and `git log`, **confirmed by the user**
  before it is written.
- Do not write machine paths, tokens, or URLs with a password. Repository paths on the machine are in `projects.json`.
- "Notes" belongs to the user; the agent adds to it only when told to.

<!-- /standards:project -->

<!-- standards:task -->
## 4. `00-task.md`: state

**Purpose:** one screen showing where the task is and what it needs next. Resuming only needs this file (through
`show --brief`), not the report or the plan.

**Frontmatter** (written by dev-cli; when the user edits it, the next `refresh` reads the new value):

| Key | Value |
|---|---|
| `workflow`, `project`, `task`, `type`, `title` | fixed at `new` |
| `status` | current step: `report` / `plan` / `code` / `ticket` / `done` / `dropped` |
| `repos`, `jira` | lists, added with `--workflow repo add` / when the Jira task is created |
| `from` | original task (a task created from an analysis) |
| `report_done`, `plan_done`, `code_done`, `ticket_done` | when the task left that step (the user said to move) |
| `env_staging`, `env_uat`, `env_production` | time of the latest deploy to the environment, from the log `deploy` |
| `created`, `updated` | |

**Sections:** links (generated block) · Summary · Status · Repositories and branches · Progress · To decide · Debts ·
Recent.
Every section except "Summary" is a generated block, rebuilt from the frontmatter and `3-log.md` after every command.

**Rules:**
- "Summary" is 2–4 lines: what the work is, why, the wanted result. Do not copy the report. The agent sets it with
  `dev-cli --workflow summary --text -` (stdin); the user edits it directly in Obsidian.
- The agent changes the step, adds a question, adds a debt with commands (`step`, `log --kind ask`,
  `log --kind debt`), not by editing the file.
- The Status section has a column "Recently edited documents": the files and sections the user changed compared with
  the last commit in the project's git repository, not yet seen by the agent. dev-cli writes an `edit` line into the
  log when it finds one; the agent looks with `diff`, then `--seen` removes the "not seen" mark.

<!-- /standards:task -->

<!-- standards:report -->
## 5. `1-report.md`: report

**Purpose:** understand the problem correctly before doing it: requirements (feature), symptoms and cause (bug,
hotfix), answers (analysis). The plan is based on the report; a reviewer reads the report to understand why the code
changed.

**Required sections by type:**

| § | Feature | Bug | Hotfix | Analysis |
|---|---|---|---|---|
| 1 | Summary | Summary | Summary | Summary |
| 2 | Context and scope | same as left | same as left | same as left |
| 3 | Requirements (table R) | Symptoms | Symptoms | Questions to answer (table C) |
| 4 | Current flow | Current flow | Current flow | Current flow |
| 5 | Analysis | Cause | Cause | Findings |
| 6 | Proposed approach | Proposed approach | Proposed approach + **6.1 Short plan** (table T) | Conclusion and next steps |
| 7 | Open questions | same as left | same as left | same as left |
| 8 | Sources | same as left | same as left | same as left |

**Rules:**
- Write "Summary" last.
- §3 bug / hotfix: when it can be reproduced, write the steps; when it cannot, say so and give evidence from logs and
  figures. State the impact in numbers (how many customers, transactions, records), not in adjectives.
- §4: only the relevant part of the flow; each step has a code reference. From 4 parties up, draw a `mermaid`
  sequence.
- §5: one line per conclusion, marked (F) / (S). Bug: the root cause, do not stop at the symptom; add a line "why it
  was not caught earlier" (test, review, monitoring).
- §6: 1–3 options, each option: what to do, pros, cons, risk, size (S / M / L). Name the recommended option. Hotfix:
  table 6.1 is the plan (ID T, repository, work item, estimate, check, rollback).
- The report is the design of the task. What was clarified with the user before writing (including with the skills
  `coding:brainstorming`, `coding:systematic-debugging` when the plugin `coding` is installed) lives here: what they
  want and why in §3, the root cause in §5, the options considered and the one they chose in §6. There is no separate
  design file in the repository.
- §6 analysis: a short answer to each C with a confidence (high / medium / low); next steps name the type so a new
  task can be opened with `new --from`.
- §7: each question is also recorded with `log --kind ask` (so it shows in 00-task); once answered,
  `log --kind answer`.
- §8: also list the sources that could **not** be read, and why.
- A new finding after moving to a later step: add it to §5 with the date (`(added 03/12)`), write
  `log --kind finding`.
- The user asks to "re-check the report" (usually after editing the plan): read the plan's `diff` (the part the user
  just edited) and the log, fix the places where the report is no longer true, date each fix, tell the user what
  changed; do not edit the plan to follow on your own.

**`check` checks:** the sections for the type are all there, no `hd:` hint left, tables R / C / T have at least one
filled row, §5 has at least one (F), no secret patterns, file size.

<!-- /standards:report -->

<!-- standards:report_summary -->
## 5a. `1-report_summary.md`: report summary

**Purpose:** the user quickly checks that the report is what they meant without opening the full version. Every task
type has one.

**Required sections:** Conclusion · a second section by type (feature: What is needed; bug, hotfix: What is wrong and
why; analysis: What was found) · Proposed approach · For you to check.

**Rules:**
- At most about 20 lines of content, readable in one minute. **One idea per line, at most about 25 words**; do not join
  several ideas with `;`, no long lists in brackets. Write as if telling someone who has not read the full version: say
  the work and the result in everyday words; name a class, table, configuration key or error code only when the user
  must recognize it to check. No tables, no code blocks, no diagrams. The details left out are in the full version.
- Say only what the report has; figures and codes match the report. Where the report says (S), write "(not sure)".
- "For you to check": pending questions (`A<n>`), the place most likely to be wrong, places that are only inferred;
  one point per line, naming the section of the report to open. With more than 5, pick those that block the work or
  cost the most if wrong, the last line says "<n> more question(s): section To decide of 00-task". With none, write
  "None".
- Hotfix: "Proposed approach" also lists the work items of the short plan (§6.1) and the total estimate.
- When the report's content changes, redo this document in the same turn. When the user edits the report in Obsidian:
  this document is stale until the agent's next turn. When the two differ, **the report is right**.
- It is for a person to read: the agent does not use it in place of the report when writing the plan, the code or the
  ticket.

**`check` checks:** the sections for the type are all there, no hint left, no secret patterns, file size.

<!-- /standards:report_summary -->

<!-- standards:plan -->
## 6. `2-plan.md`: plan

**Purpose:** the way of doing it that the user agreed to. The code follows the plan; the ticket and Jira take their
work items from the plan.

**Required sections:** 1 Goal and done criteria · 2 Scope · 3 Solution · 4 Work items · 5 Order and branches ·
6 Changes outside the code · 7 Testing · 8 Risks and rollback · 9 Decisions · 10 Plan changes.

**Rules:**
- The plan **contains no progress and no diary**: progress is in `00-task.md` (built from the log), the diary is in
  `3-log.md`. This way the plan does not grow and only changes when the way of doing changes. The only exception: the
  `✅` mark in the ID column of §4 (`✅ T3`, `✅ V1`) that dev-cli sets from the log at every
  `log --kind start|done|drop --item`, so that the user opens the plan and sees which items are done; do not write
  this mark by hand.
- §1 done criteria are measurable (which test, which figure, which environment).
- §4 Work items: two tables.
  - **Work groups** `V<n>`: gather the work items with one common purpose (one feature, one screen, one flow) into one
    large work group. Each work group is one Jira task, the user logs work on it to keep it short. Estimate = the sum of
    its work items; the column "Includes" lists the `T`.
  - **Work items** `T<n>`: each row is one piece of work doable in ≤ 2 days, the column "Work group" names the `V`
    that holds it. Commits, the log `done` and Progress follow `T`.
  - Estimate `2h`, `1d` (8 hours a day, the same meaning as jira-work). IDs are never changed or reused; to drop one,
    write `~~T3~~` and give the reason in §10. The Jira column is filled once the task is created
    (jira-work:create-task), usually only on `V` rows; dev-cli reads this table to build Progress. An old plan with
    only one `T` table is still valid.
  - **Work item blocks** (optional), after the two tables: `### Task T<n>: <name>`, one block for each work item that
    one table row is not enough for another person to do. The block names the files to create or change, numbered
    steps, the check command and the expected result. The word `Task` and the ID are written exactly so (the skills
    `coding:executing-plans`, `coding:subagent-driven-development` find work by this heading), the ID matches the `T`
    table. Inside the block use bold or `####`, no checkboxes (`- [ ]`): progress does not live in the plan. A dropped
    item (`~~T3~~`): delete its block. `check` does not check these blocks.
- §5 branches follow the convention in `_project.md`; state the base branch of each repository.
- §6: one row for each configuration, database, Kafka or API change, with a backward compatibility column. When there
  is none, write "None" for each kind. The ticket relies on this section so that no upcode step is forgotten.
- §7: the test command of each repository; the check scenario on staging with the expected result.
- §8: each risk has a concrete rollback.
- §9: decisions taken (D, who decided, date). Questions not yet decided stay in the log (`ask`).
- §10: append only. When the agent changes the direction of the plan, it adds a line `- vN · date · what changed ·
  why`. When the user edits in Obsidian, they record it if they want; dev-cli still writes an `edit` line into the log.
- The user asks to "re-check the plan" (usually after editing the report, or when the real code differs from the
  plan): read the `diff` of the report and the log, propose the fixes, make them when the user agrees.
- The user edits the §4 tables: `diff` prints the changes by ID (`T3 estimate 1d → 2d`, `added T5`, `removed T2`);
  when an item already created in Jira has its estimate changed or is dropped, remind the user (Jira does not change
  by itself).

**`check` checks:** all 10 sections, no hint left, the §4 tables have at least one row with ID / repository / work item
/ estimate, IDs are not duplicated, estimates have the right form, with work groups `V` every live `T` belongs to an
existing `V` and every `V` has at least one `T`, the repositories in §4 are in the task's `repos`, §10 has a line for
the current version, no secret patterns, file size.

<!-- /standards:plan -->

<!-- standards:plan_summary -->
## 6a. `2-plan_summary.md`: plan summary

**Purpose:** before saying to move to code, the user quickly checks what will be done, how long it takes and what to
watch out for. Only for the types that have a plan (feature, bug).

**Required sections:** Goal · What will be done · Watch out for · For you to check.

**Rules:**
- At most about 20 lines of content, readable in one minute. **One idea per line, at most about 25 words**; do not join
  several ideas with `;`, no long lists in brackets. Write as if telling someone who has not read the full version: say
  the work and the result in everyday words; name a class, table, configuration key or error code only when the user
  must recognize it to check. No tables, no code blocks, no diagrams. The details left out are in the full version.
- Say only what the plan has; codes, repositories and estimates match plan §4.
- "What will be done": one line for each work group `V` with its repository and estimate, the last line is the total;
  do not list each `T`. An old plan without `V`: gather the `T` into 2–5 lines by purpose, each starting with its code
  range (`T1–T6`).
- Total estimate: add every work item still in the plan, including finished ones, except struck-through ones
  (`~~T3~~`); 8 hours is one day.
- "Watch out for": changes outside the code (§6; when there are none, say clearly that there are none), one or two of
  the largest risks with their rollback (§8): first what cannot be rolled back, then what loses data or stops a
  service.
- "For you to check": pending questions (`A<n>`), decisions worth another look, unsure assumptions; one point per
  line, naming the section of the plan. With more than 5, pick those that block the work or cost the most if wrong, the
  last line says "<n> more question(s): section To decide of 00-task". With none, write "None".
- Do not write progress. When the plan's content changes, redo this document in the same turn (the `✅` mark set by
  dev-cli does not require it). When the two differ, **the plan is right**; the agent does not use this document in
  place of the plan when writing code or the ticket.

**`check` checks:** all sections, no hint left, no secret patterns, file size.

<!-- /standards:plan_summary -->

<!-- standards:log -->
## 7. `3-log.md`: log

**Purpose:** every event of the task in time order, one source of truth from which `00-task.md`, the ticket and log
work are built. Resuming reads the last 20 lines.

**Line form** (written by dev-cli, nobody writes it by hand):

```text
- YYYY-MM-DD HH:MM · <kind> · <field 1> · <field 2> … [#tag …]
```

| Kind | Fields | Who writes | Example |
|---|---|---|---|
| `step` | old step → new step · note | dev-cli (`step`) | `step · plan → code · the user said to code` |
| `edit` | document · changed sections (+/− lines) · edited by the user / from another machine | dev-cli (`refresh`), one line per change | `edit · plan · §4 Work items (+2 −1), §8 Risks and rollback (+1) · edited by the user` |
| `branch` | repository · branch · from the base branch | `log --kind branch` | `branch · shop-api · feat/duplicate-send · from origin/staging` |
| `commit` | repo@hash · branch · [T] · subject | hook / `log --sync` | `commit · shop-api@a1b2c3d · feat/duplicate-send · [T2] · block duplicate send` |
| `test` | repository · pass/fail · command or summary | main | `test · shop-api · pass · ./mvnw test (212 test)` |
| `review` | repository · blocker: yes/no · source | main | `review · shop-api · blocker: no · code-review:review-pr` |
| `pr` | repo#number · branch → target · state | main | `pr · shop-api#64 · feat/duplicate-send → staging · open` |
| `deploy` | repository · environment · version/commit | main | `deploy · shop-api · staging · a1b2c3d` |
| `start` / `done` / `drop` | [T] · note | main | `done · [T2] · tested on staging` |
| `note` | content | main | `note · the DBA agreed to run the index on the morning of 03/12` |
| `finding` | content · evidence | main | `finding · consumer acks before writing · shop-worker:…/Listener.java:88 #ack-before-write` |
| `decision` | D · content · who decided | main | `decision · D3 · use a Redis lock instead of ShedLock · the user` |
| `ask` / `answer` | A · content | dev-cli gives A / main | `ask · A1 · create the index before or after the deploy?` |
| `debt` / `debt-done` | N · content · due time | dev-cli gives N / main | `debt · N1 · add a test · due 2026-12-03 10:30` |
| `cmd` | environment · command run on a shared environment (masked) | main | `cmd · uat · restart shop-worker` |
| `jira` | key · action | main | `jira · APP-130 · created from T2` |
| `sync` | source · number of lines added | dev-cli | `sync · git · +2 commit(s)` |

**Rules:**
- One event per line, at most 300 characters; longer content goes to `assets/` and is linked.
- **Do not change or delete old lines** (neither the agent nor the user). For a wrong entry, add a line
  `note · correction of line 2026-12-01 10:30: …`.
- A commit that refers to a work item carries `[T<n>]` in the commit message or in `log --item`; dev-cli uses it to
  build Progress.
- `#tag` reuses the ledger's tag when it is the same kind of lesson (dev-cli suggests `ledger add` when it meets a
  tagged `finding`).
- Do not write secrets or customer data (section 2.5), including in `cmd`.

**`check` checks:** every line has the right form, the kind is in the list, time does not go backwards, no duplicated
commit hash, no secret patterns. Lines the user adds by hand must also have the right form; a badly formed line is
reported, not deleted.

<!-- /standards:log -->

<!-- standards:ticket -->
## 8. `4-ticket.md`: upcode guide

**Purpose:** the person doing the upcode (maybe not yourself) follows it step by step without having to ask again:
branch / PR, configuration, database, deploy order, check after deploy, rollback, for each stage.

**Required sections:** 1 Summary of changes · 2 Scope · one section **Stage `<source>` → `<target>`** for each stage
in the project's `ticket_stages` (each stage has 7 subsections: Preconditions · Branch and PR · Configuration ·
Database · Deploy order · Check after deploy · Rollback) · Human notes · Sources.

**How it is generated:**
1. `dev-cli --workflow ticket --facts --out <tmp>`: repositories, branches, commits (from git), PRs, deploys, the
   plan's work items, changed configuration / migration files, the latest code-changes report of each repository in
   the vault.
2. The agent `ticket-writer` reads the facts, plan §6, the code-changes reports and the app-config-review results; it
   returns the ticket draft.
3. The main conversation reviews it, then `dev-cli --workflow ticket --write <file>`: checks it, keeps "Human notes"
   of the old version, writes atomically, commits into the project's git repository (the old version is in history),
   adds a log line.
4. After that the user (and the agent) edit the file directly. Regenerate (steps 1–3) only when the user asks, for
   example after new commits; a request to "check the ticket" means the agent fixes each mismatch and does not
   regenerate the whole file.

**Rules:**
- §1 in business words, no class names: a business analyst and a tester can read it.
- §2 comes from the facts, do not type hashes by hand.
- Configuration: copy-ready blocks by service, secrets are `<secret>`; uat and production are **proposals only**
  (someone with the right commits them), unless `_project.md` says otherwise.
- Database: the statements are in `assets/*.sql`; the ticket records the order, who runs them (DBA), the time, the
  read queries to check before and after. No write statement is run by the agent (rule db-write-safety).
- Deploy order: configuration and database before code; the receiver (consumer) before the sender when a message
  changes; a backward-compatible migration before the code; name the stop point if a step fails.
- Check after deploy: concrete, doable right away (log patterns that must and must not appear, figures, read queries,
  actions to try), with a person who checks.
- Rollback: for each step, with what is lost by rolling back (data already written, messages already sent).
- Every change in plan §6 must appear in at least one stage; when missing, `check` blocks.
- Do not write anything that is not in the facts, the plan or a report: when unclear, write
  `⚠ needs confirmation: …` and `log --kind ask`.

**`check` checks:** all sections and all stages, no hint left, every repository in the facts has a row in §2, every row
of plan §6 is mentioned, no secret patterns, the ticket is newer than the last commit.

<!-- /standards:ticket -->

<!-- standards:handback -->
## 9. What a subagent returns

Every subagent used in dev-workflow (from this plugin or borrowed from another plugin through the prompt) returns
exactly the following frame, so that the main conversation logs the same way and knows at once what needs a person:

```text
STATUS: done | partial | blocked
FILES: <main files read, draft files written in the temporary folder, or "none">
HUMAN: <questions the user must decide, one per line, or "none">
---
<content in exactly the sections requested, following the standard of that document>
```

- `partial` / `blocked`: say what is missing, and why.
- Each `HUMAN` line becomes a `log --kind ask`.
- The content has no lead-in ("Below is…") and does not repeat the assignment.

<!-- /standards:handback -->

<!-- standards:gates -->
## 10. Before moving to the next step

Moving to the next step is **the user's decision** ("the report is done, make the plan", "move to code", clicking
"Move to <step>" on the Workflows page). The agent only proposes. When the user says to move, the agent runs
`dev-cli --workflow step next`: dev-cli runs the checks of the step, prints warnings, then moves. Only one thing
blocks: **secret patterns** in a document.

| Step | The writer checks first | dev-cli warns |
|---|---|---|
| report | §1 written last; (F)/(S) complete; open questions recorded with `ask`; `1-report_summary.md` matches the report | missing sections, hints left; hotfix: table T empty; `ask` still unanswered |
| plan | §4 has every estimate; §6 has all 4 kinds; §7 has the test commands; `2-plan_summary.md` matches the plan | missing sections, errors in table T, `ask` left |
| code | tests pass after the last commit; review has no blocker; the PR is open | commits not synced into the log, review has a blocker, branch / PR / test missing, work items not `done` |
| ticket | already on production; the checks after deploy are ticked | ticket older than the last commit, missing sections, no `deploy · production` yet, debts not finished |

The agent reads the warnings to the user before moving; when the user still says to move, it moves.

<!-- /standards:gates -->
