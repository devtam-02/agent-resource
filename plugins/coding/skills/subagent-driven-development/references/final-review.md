# Final Review and Finish

Part of coding:subagent-driven-development. Every task in the plan is
complete.

Before building the review package, finish the plan's own closing sections.
The last task's brief ends at the first plan-level heading after that task
(`task-brief` names it on stderr when it stops), so nothing from that heading
to the end of the plan was in any task brief. Read those sections in the plan
and run every check they name, comparing each `Expected:` line (dispatching a
fix subagent if a check fails) before starting the final review. Notes the
author wrote about writing or handing off the plan (self-review, execution
handoff) are not steps.

The final whole-branch review gets a package too: run
`bash scripts/review-package PLAN_FILE MERGE_BASE HEAD` by its absolute path,
from the working tree you're executing in (MERGE_BASE = the commit the
branch started from, e.g. `git merge-base main HEAD`) and include the
printed path in the final review dispatch, so the final reviewer reads
one file instead of re-deriving the branch diff with git commands. Dispatch
on the most capable available model (see SKILL.md's Model Selection). The
reviewer is chosen as coding:requesting-code-review says: the
`code-review:code-reviewer` agent when it is installed (it reads the range
MERGE_BASE..HEAD itself and writes its findings to a file outside the
repository), otherwise a general-purpose subagent with
[code-reviewer.md](../../requesting-code-review/code-reviewer.md) and the
package path. Either one gets the plan and spec paths, the plan's Review
Focus if it has one, and a pointer to the ledger's deferred-minor and
parked lines so it can triage which must be fixed before the work is
handed over.

If the final whole-branch review returns findings, dispatch ONE fix subagent
with the complete findings list — not one fixer per finding.
Per-finding fixers each rebuild context and re-run suites; a real
session's final-review fix wave cost more than all its tasks combined.
Then run exactly one scoped re-review of the fix wave
(`bash scripts/review-package PLAN_FILE FIX_BASE HEAD` by its absolute path,
from the working tree you're executing in, over the fix range,
[re-review-prompt.md](../re-review-prompt.md)).
Adjudicate any residual findings as in the fix loop's breaker
(references/fix-loop.md): park with rulings, or rule on the load-bearing
ones and ledger what you decided. Only the stops named at the top of
SKILL.md stop you here. There is no second fix wave — residual
load-bearing findings reach your human partner in the report
finishing-a-development-branch writes.

With a dev-workflow task, log the review once the fix wave is over
(coding:requesting-code-review, "Record it"): `blocker: yes` while a
load-bearing finding is still open, `blocker: no` otherwise.

### Finish

Before you delete anything, collect every ledger line containing `Ruling:` —
preflight rulings, parked findings, breaker adjudications, all of them — into
your final message under "Rulings I made", in the order you made them, each
with what it costs if wrong, and every `minor (deferred)` line under
"Deferred minors". Both lists are exhaustive: if the ledger holds a
ruling, the list holds it. That list is the only place the decisions you
took on your human partner's behalf reach them — they read it and rework
whatever you got wrong. A ruling that dies with the workspace was a decision
made in secret.

When the final whole-branch review is clean and its fixes are committed
on the branch, delete this plan's workspace (`rm -rf <workspace>`: that
one directory, nothing above it) — the git history is the record now.
Sibling directories belong to other plans; leave them alone.

Then use coding:finishing-a-development-branch: it verifies, reports,
suggests what your human partner can ask for next, and stops. This run
pushes, merges and deletes no branch.
