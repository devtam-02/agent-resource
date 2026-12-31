# Report step: write, extend, re-check `1-report.md`

Before writing: `dev-cli --workflow standards dev-workflow report`.

## Clarify before writing (plugin `coding`, when installed)

The session's skill list has `coding:brainstorming`: use it according to the task type. Without it, skip this section
and follow the sections below as before (report no error, install nothing for the user).

| Task type | Skill | When |
|---|---|---|
| feature | `coding:brainstorming` | the requirement still has gaps that change the outcome: the purpose or scope is unclear, or there are several quite different ways to do it. The requirement is clear: write the report right away |
| bug | `coding:systematic-debugging` | always, before writing §5. Add `coding:brainstorming` only when there are several ways to fix |
| hotfix | `coding:systematic-debugging` | always. No brainstorming |
| analysis | `coding:brainstorming` | to make clear the questions that need answers (table C) |

- The result lives in the report, there is no separate design file: what the user wants and why goes to §3, the
  analysis and the root cause to §5, the options and the chosen option to §6, open questions to §7.
- Every question to the user still follows SKILL.md section 3c: `log --kind ask` before asking, `answer` when answered.
- In the report step, `coding:systematic-debugging` stops at the root cause with evidence (reading code, logs,
  reproducing). Fixing the code is the work of the code step.
- A skill stops at the step boundary: when the report is written, suggest the next thing and stop, do not call the
  skill of the next step yourself.
- Use only skills with the prefix `coding:`. A skill of the same name from another plugin writes documents into the
  repository's `docs/` and calls the next step itself, contrary to this workflow.

## Gather (give to subagents, read-only)

Delegate in parallel when needed, one clear question per agent, saying clearly that it must answer in the
`STATUS / FILES / HUMAN` frame:

| Need | Agent |
|---|---|
| The current flow in the code, what needs changing, the cause with `repo:path:line` | `dev-workflow:workflow-scout` (one agent per repository or per question) |
| Application logs of one service on one environment | `dev-tools:log-analyst` (one agent per service × environment) |
| DB data (read-only) | `dev-tools:sql-explorer` |
| Old notes in the vault that are related | `obsidian-vault:vault-reader` |

Give the agent: the question, the repository (path), the environment, the time range, the path of the task in the
vault. Every `HUMAN` line of a result becomes a `log --kind ask` and is asked following SKILL.md section 3c.

## Write

- Follow exactly the sections of the template (do not rename, do not delete a section; a section that does not apply
  gets the reason). Remove the `<!-- hd: … -->` hint of each section written.
- Every conclusion in §5 is tagged (F) with evidence, or (S). Bug: the root cause and why it was not caught earlier.
- Hotfix: §6.1 Short plan is the plan (table T: ID, Repo, Work item, Estimate, Check, Rollback).
- Analysis: §6 answers every question C; the next work is **proposed** as follow-up tasks (`new --from <task>`),
  created only when the user chooses (SKILL.md section 3b).
- Write §1 Summary last; update the task's `summary` when needed.
- Done: `dev-cli --workflow check --doc report` and fix the reasonable warnings.
- Last: make `1-report_summary.md` following `steps/summary.md` (agent `dev-workflow:summary-writer`).

## Re-check (the user edited the plan, or there are new findings)

1. `dev-cli --workflow diff --doc plan --seen` (or the document the user just edited): read just the changed part.
2. Find where the report no longer holds with that change (usually §3, §5, §6). Edit only those places, note the date
   at the edit (`(edited 03/12)`), do not rewrite the whole report.
3. Redo `1-report_summary.md` following `steps/summary.md`.
4. Tell the user: which sections were edited, why; which documents may need another look. Do not edit the plan
   yourself.
