# Plan step: `2-plan.md` (feature, bug)

Before writing: `dev-cli --workflow standards dev-workflow plan`. Hotfix has no plan: the short plan is in report §6.1.

## Generate the plan from the report

The session's skill list has `coding:writing-plans` (plugin `coding`): write the plan with that skill. It puts the
content into the template's sections (the table in the skill's section "With a dev-workflow Task") and stops when the
plan is written. Execution is the code step, decided by the user. Without the plugin: follow the steps below as before.
With or without it, the steps below are still requirements of the plan.

1. Read report §3, §5, §6 (only those sections) and `_project.md` (git conventions, configuration and deployment,
   never).
2. Write the plan following the template:
   - §3 Solution: the option chosen in report §6 and why; link, do not copy the report.
   - §4 Work items: first group the things with one common purpose into **work groups** `V1`, `V2`… (usually 2–5 work
     groups; each work group is one Jira task so that log work stays tidy), then split each work group into **work
     items** `T1`… ≤ 2 days, the column "Work group" naming the `V` that holds it. The estimate of a `V` = the sum of
     its `T`. IDs never change afterwards, estimates `2h` / `1d`.
     Table `T` is the source of progress and of the ticket; table `V` is the source for Jira.
   - After the two tables of §4, a work item whose one table row is not enough for someone else to do it has a block
     `### Task T<n>: <name>`: the files to create or edit, numbered steps, the check command and the expected result.
     Keep the word `Task` and the ID (the execution skills find the work by this heading). The block has no checkbox
     and no progress.
     Feature: a full block. Bug: a short block (test reproducing the bug, the place to fix, how to check). A work item
     that is just one command or one configuration line: no block needed.
   - §5 branches following `_project.md`; §6 one row per configuration / DB / Kafka / API change ("None" when there
     is none); §7 test commands; §8 risks with rollback; §9 settled decisions.
   - The plan holds no progress or diary (the `✅` marks in §4 are set by dev-cli itself on `log --kind done`).
3. Questions not settled: `log --kind ask`. `dev-cli --workflow check --doc plan`.
4. Make `2-plan_summary.md` following `steps/summary.md` (agent `dev-workflow:summary-writer`).
5. Suggest the user look at the summary first, then the plan in Obsidian, edit it if they want, then decide when to
   move to code.

## Re-check (the user edited the report, or the actual code differs from the plan)

1. `dev-cli --workflow diff --doc report --seen` (or read the new `finding` / `commit` lines in the log).
2. Propose the edits of the plan (which section, what changes) to the user; edit when they agree. A big change of
   direction: add one line to §10 `- vN · date · what changed · why`. A dropped work item: `~~T3~~`, do not reuse the
   ID.
3. The plan was edited: redo `2-plan_summary.md` following `steps/summary.md`.

## Jira (only when the user asks)

The **Work groups** table of §4 is the list for the skill `jira-work:create-task`: one task per `V`, summary = work
group, estimate = the sum, the description lists its `T`, parent = the issue in the task's `jira` (or proposed by
`jira-work:jira-parent-finder`). Create a sub-task for each `T` only when the user asks. The drafts, the confirmation
code the user types back, the hook: exactly the rule `jira-safety`. After creation: fill the Jira column of the `V`
row and `log --kind jira --text "<key> · from V1"`. Log work afterwards goes to the key of the `V`. An old plan without
`V`: one task per `T` as before.
