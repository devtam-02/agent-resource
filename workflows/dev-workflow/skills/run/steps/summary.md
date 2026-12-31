# Summaries: `1-report_summary.md`, `2-plan_summary.md`

One screen for the user to check a report or a plan quickly. It is the **last part of writing the report / plan**, not
a separate piece of work to ask about: do it every time the content of the report or plan just changed in this turn.

| What just happened | Redo |
|---|---|
| report written, extended, re-checked | `report_summary` |
| plan generated, plan edited | `plan_summary` |
| just read a `diff` of what the user edited in the report / plan | the summary of that document |
| the user says "summarize the report / plan again" | the one named |
| only spelling, links, formatting fixed; `✅` marks set by dev-cli | not needed |

An old task without a summary file yet: create it this time. Hotfix and analysis have no plan, so only
`report_summary`.

## How

1. The report / plan is finished and `check`ed. Give it to the agent `dev-workflow:summary-writer` (one agent per
   document), with everything: the document to prepare, the task type, the path of the full document, the path of the
   summary file, the path of the draft file in the temporary folder, the pending questions `A<n>`.
2. Read the draft and compare it with the full document: conclusion, figures, estimates, codes `V` / `A`. Fix at once
   what is wrong.
3. Write it into the vault with Write / Edit (a subagent may not write into the vault), then
   `dev-cli --workflow check --doc report_summary` (or `plan_summary`).
4. `HUMAN` lines become `log --kind ask`. Where the agent reports that the full document contradicts itself or lacks
   something: look again; if it really is a mistake of the document just written, fix the document and then the summary
   with it.
5. End of turn: point the user to the **summary first**, the full document after.

## The user edits the summary directly

A hook blocks overwriting until `dev-cli --workflow diff --doc report_summary --seen` (or `plan_summary`) has been
read. What they edited is feedback on the full document: say where the report / plan differs and ask whether to change
it accordingly (SKILL.md section 3c). Do not silently overwrite that feedback.
