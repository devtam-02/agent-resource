---
name: requesting-code-review
description: Use when completing tasks, implementing major features, or before handing work over for merge, to verify it meets requirements
---

# Requesting Code Review

Dispatch a code reviewer subagent to catch issues before they cascade. The reviewer gets precisely crafted context for evaluation — never your session's history.

**Core principle:** Review early, review often.

## When to Request Review

**Mandatory:**
- After completing major feature
- Before the work is handed over for merge

**Optional but valuable:**
- When stuck (fresh perspective)
- Before refactoring (baseline check)
- After fixing complex bug

**Executing a plan?** coding:subagent-driven-development reviews each task with its own task reviewer, and both it and coding:executing-plans end with one whole-branch review, by the reviewer picked as in step 2 below. Follow their review steps; don't add a review of your own after each task.

## How to Request

**1. Get the range:**
```bash
BASE_SHA=$(git rev-parse HEAD~1)  # or: git merge-base origin/main HEAD
HEAD_SHA=$(git rev-parse HEAD)
```

Nothing committed (your human partner keeps the commits for themselves):
there is no range. Write the change to a file outside the repository
(`git diff -U10 HEAD > <temp>/review.diff`, plus the new files that
`git status --short` lists) and use the general-purpose reviewer below
with that file in place of the two SHAs.

**2. Pick the reviewer:**

| Reviewer | When |
|---|---|
| `code-review:code-reviewer` (agent of the `code-review` plugin) | the agent is installed and there is a commit range. It reads each changed file with its callers, checks the change against the plan, and writes its findings to a file |
| a `general-purpose` subagent with [code-reviewer.md](code-reviewer.md) | the agent is not installed, there is no commit range, or the change is in a stack that agent does not cover |

**`code-review:code-reviewer`** takes these lines as its prompt:

```text
REPO=<absolute path of the repository>
BASE=<BASE_SHA>  HEAD=<HEAD_SHA>
STACK=<spring | frontend | both>
FILES=<changed source files, largest change first: git diff --numstat BASE...HEAD>
INTENT=<what was built, and the plan task or requirement it must meet, in full>
PLAN=<absolute path of the plan or requirement file; leave the line out when there is none>
OUT=<absolute path of a Markdown file outside the repository>
```

Read `OUT` when it returns. Its levels map to this skill's: 🔴 Critical,
🟡 Important, ⚪ Minor. Check each 🔴 against the code before acting on it.

With `PLAN` (code-review 1.2.0 or later, the part names below as written from 1.3.0; an older agent ignores the line,
so `INTENT` still carries the requirement), `OUT` also has:
- **Against the plan**: each planned item as `done`, `deviates` (done
  another way), `missing` or `out of plan` (not asked for). A
  missing item is fixed or the plan is changed with your human partner;
  a deviation is confirmed or undone.
- **Not assessed**: what the reviewer could not settle from the
  code. You rule on each line (run the check, read the other
  repository, or tell your human partner it stays unverified); none is
  dropped, and none counts as reviewed.

**`general-purpose` with the template** fills these placeholders:
- `[DESCRIPTION]` - Brief summary of what you built
- `[PLAN_OR_REQUIREMENTS]` - What it should do
- `[BASE_SHA]` - Starting commit
- `[HEAD_SHA]` - Ending commit

**3. Act on feedback:**
- Fix Critical issues immediately
- Fix Important issues before proceeding
- Note Minor issues for later
- Push back if reviewer is wrong (with reasoning)

**4. Record it.** With a dev-workflow task (see
[dev-workflow.md](../../references/dev-workflow.md)):

```bash
dev-cli --workflow log --kind review --repo <repo> --text "blocker: no · code-review:code-reviewer, <BASE 7>..<HEAD 7>"
```

`blocker: yes` while a Critical finding is open. Without a task, the
result goes in your message. The reviewer never logs; you do.

## Example

```
[Tasks T1-T3 of the plan are committed: index verification is complete]

You: Let me request code review before I report the branch.

BASE_SHA=$(git merge-base origin/main HEAD)
HEAD_SHA=$(git rev-parse HEAD)

[Dispatch code-review:code-reviewer]
  REPO=/work/indexer
  BASE=a7981ec  HEAD=3df7661
  STACK=spring
  FILES=src/main/java/.../IndexVerifier.java, src/test/java/.../IndexVerifierTest.java
  INTENT=Tasks T1-T3 of 2-plan.md: verifyIndex() and repairIndex() with 4 issue types
  PLAN=<task folder>/2-plan.md
  OUT=<temp>/review.md

[Agent returns]:
  OK indexer: a7981ec..3df7661 · 🔴 0 · 🟡 1 · ⚪ 1
  plan: done 3 · deviates 0 · missing 1 · out of plan 0
  - 🟡 missing: repairIndex() reports no progress (plan T2 step 4)
  - ⚪ magic number (100) for the reporting interval
  not assessed: repair time on a large index (needs a run)

You: [Fix the 🟡 finding, time one repair on the test index, log the review]
```

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I'll just review the diff myself instead of dispatching a reviewer" | You're the coordinator — reviewing the diff inline burns the context window you need to keep driving the work. Dispatch a reviewer subagent: the diff and the evaluation live in its context, and only the findings come back to you. |
| "The reviewer needs my whole session history to understand the change" | Hand it precisely crafted context, never your session's history. That keeps the reviewer on the work product, not your thought process. |

## Red Flags

**Never:**
- Skip review because "it's simple"
- Ignore Critical issues
- Proceed with unfixed Important issues
- Argue with valid technical feedback

**Never, as part of a review:** push, merge, or comment on a pull
request. Those are your human partner's to ask for.

**If reviewer wrong:**
- Push back with technical reasoning
- Show code/tests that prove it works
- Request clarification

See template at: [code-reviewer.md](code-reviewer.md)
