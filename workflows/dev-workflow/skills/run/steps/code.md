# Code step

Work through the work item table (plan §4, or report §6.1 for a hotfix). The rule `project-ledger` still applies:

- The ledger's lessons were handed in at the start of the session (block `Ledger lessons`): follow them from the start.
- Before changing code: `dev-cli --ledger brief --skill code ...`. A point of the code description marked `[recheck]`
  is a point whose source file has changed: read the code again before trusting it.
- When a work group is done and you learned something not obvious: `dev-cli --ledger add --skill code --ref
  "<task> T<n>"`.
- At the end of the session, a session that changed a repository and recorded nothing is asked **once** by a hook:
  write an entry, or `dev-cli --ledger skip --skill code --reason "<why there is nothing>"`. Do not write a filler
  entry.

## How to do each work item (plugin `coding`, when installed)

The session's skill list has the `coding:` skills: use them as in the table below. Without them, skip this section and
work through the work item table as before (report no error, install nothing for the user).

| When | Skill |
|---|---|
| Starting work on the plan | `coding:executing-plans` (default: work in this session, one review at the end). `coding:subagent-driven-development` only when the user chooses it: for each work item one agent writes and one agent reviews, costing many agent turns |
| Writing the code of a work item | `coding:test-driven-development`: a failing test first, then just enough code to make it pass |
| A failing test, a bug of unclear cause | `coding:systematic-debugging` before fixing |
| Before saying "done" and before `log --kind done` | `coding:verification-before-completion`: run the check command, read the result, then `log --kind test` |
| The plan's work items are done | `coding:requesting-code-review` (against the plan), then `log --kind review`. Handling the comments: `coding:receiving-code-review` |
| The user chooses to work in a worktree | `coding:using-git-worktrees`. The default is a branch in the main checkout: the commit hook finds the task there |
| Everything done and reviewed | `coding:finishing-a-development-branch`: only report and suggest. Push, PR, merge when the user asks |

How much applies per task type:

| Task type | Test first (TDD) | Methodical debugging |
|---|---|---|
| feature | yes | when a bug appears |
| bug | yes: the test reproducing the bug is written before the fix | yes |
| hotfix | preferred. No time: the hotfix's 48-hour test debt stays, it is not closed on your own | yes |

- Ask **once** before the first work item: commit after each work item, or leave the changes for the user to commit.
  Keep to that answer for the whole turn.
- The work items of an approved plan run one after another, without asking again in between. Stop and ask when the
  scope, an API or public contract, stored data has to change, or something has to be written outside the repository.
  Every judgement you make yourself: one line `log --kind decision` (what was decided, why, what is lost if wrong).
- The subagents of these skills only edit code in the folder they were given, they do not run
  `dev-cli --workflow log`. The main conversation writes the log.
- Use only skills with the prefix `coding:`. A skill of the same name from another plugin commits on its own, calls
  the next step on its own and offers merge and push menus, contrary to this workflow.

## While coding

| When | Command |
|---|---|
| Creating a branch (following `_project.md`) | `dev-cli --workflow log --kind branch --repo <repo> --text <branch> --base <base branch>` |
| Starting / finishing / dropping a work item | `log --kind start|done|drop --item T2 [--text "…"]`: log `done` as soon as a work item is finished; dev-cli marks `✅ T2` in plan §4 itself, and `✅ V1` when every work item of the work group is done |
| Commit | put `[T2]` in the message; a hook writes the `commit` line into the log itself (0 tokens). Commits made outside Claude: `log --sync` |
| Running tests | `log --kind test --repo <repo> --text "pass · <command> (<number of tests>)"` or `fail · …` |
| Review (code-review:review-pr / code-reviewer) | `log --kind review --repo <repo> --text "blocker: no · <source>"` |
| Opening a PR (only when the user says so) | `log --kind pr --repo <repo> --text "#64 <branch> → <target> · open"` |
| Deploying to an environment | `log --kind deploy --repo <repo> --env staging --text "<version / commit>"` |
| A command run on a shared environment | `log --kind cmd --text "<environment> · <command, masked>"` |
| Finding, decision, question | `log --kind finding | decision | ask` |

- Push, creating a PR, writing to a DB, writing to Jira: only when the user asks, following the matching rule.
- The actual code differs from the plan: record a `finding`, tell the user; edit the plan when they agree
  (`steps/plan.md`, "Re-check").
- Hotfix: when leaving the code step, dev-cli adds 2 debts due in 48 hours itself; remind the user.

## Before the user decides to move to ticket

`dev-cli --workflow step next` (without `--yes`) shows: whether commits are in the log (it runs `log --sync` itself),
tests after the last commit, whether a review has a blocker, the PR, unfinished work items. Read the warnings to the
user; when they say to move, `--yes`.
