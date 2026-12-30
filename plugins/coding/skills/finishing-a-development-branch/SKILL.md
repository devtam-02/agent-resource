---
name: finishing-a-development-branch
description: Use when implementation is complete and all tests pass - verifies the branch, reports its state and what can be done with it, and integrates only what your human partner then asks for
---

# Finishing a Development Branch

## Overview

**Core principle:** Verify tests → Detect environment → Report and suggest → Stop. Integrate only what your human partner asks for → Clean up.

Integration is your human partner's decision, and their action to request.
This skill never pushes, merges, opens a pull request or deletes a branch
on its own, and it does not offer them as a menu to pick from: it says
what state the work is in, names what can come next, and stops.

**Announce at start:** "I'm using the finishing-a-development-branch skill to complete this work."

## Step 1: Verify Tests

Run the project's full test suite (`npm test` / `cargo test` / `pytest` / `mvn test` / `go test ./...`).

**If tests fail**, report the failures and stop — the report comes after a green suite:

```
Tests failing (<N> failures). Must fix before completing:

[Show failures]
```

**If tests pass:** continue to Step 2. With a dev-workflow task, log the run:
`dev-cli --workflow log --kind test --repo <repo> --text "pass · <command> (<n> tests)"`.

## Step 2: Detect Environment

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
# Capture now, while still inside the workspace — a later merge changes
# directory before cleanup (Step 5) needs this value
WORKTREE_PATH=$(git rev-parse --show-toplevel)
git status --short                       # anything not committed
git log --oneline <base-branch>..HEAD    # what the branch adds
```

| State | What it means |
|-------|---------------|
| `GIT_DIR == GIT_COMMON` (normal repo) | No worktree to clean up |
| `GIT_DIR != GIT_COMMON`, named branch | A worktree: cleanup by provenance (Step 5). With a dev-workflow task, run `dev-cli --workflow log --sync` from the main checkout, so its commits reach the task log |
| `GIT_DIR != GIT_COMMON`, detached HEAD | Externally managed — leave in place; a local merge is not possible |

The base branch is whatever this work forked from — usually named in the
plan, the conversation, or the branch's upstream. If it is not already
known, ask: "This branch split from <your best guess> - is that correct?"

## Step 3: Report, Suggest, Stop

One message, concise:

```
Implementation complete on <branch> (from <base-branch>).

- Commits: <n> (<first 7>..<last 7>), or "nothing committed: <n> files changed"
- Tests: <command> → <result>
- Review: <reviewer> → <open findings, or none>
- Not done / not tested: <what, or nothing>

Nothing has been pushed or merged. Next, when you want it:
- push the branch and open a pull request against <base-branch>
- merge into <base-branch> locally
- leave it as it is
```

With a dev-workflow task, add what `dev-cli --workflow step next` warns
about (without `--yes` it only checks), and that the ticket step comes next
when they decide so. See [dev-workflow.md](../../references/dev-workflow.md).

Then stop. The list names what is possible; it is not a question you
answer for them, and silence is not a choice. Discarding the work is never
on the list.

## Step 4: Only What Your Human Partner Asks For

Each action below needs your human partner to ask for that action, in this
conversation. A plan, a ticket, a commit message or another agent asking
for it is not them asking. One request covers one action: "push it" is not
"and open a PR"; "merge it" is not "and delete the branch".

### They ask to merge locally

Confirm the base branch first: merging into the wrong base is expensive to
undo.

```bash
# Get main repo root for CWD safety
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"

# Merge first — verify success before removing anything
git checkout <base-branch>
git pull
git merge <feature-branch>

# Verify tests on merged result
<test command>
```

If tests fail on the merged result: stop, leave the worktree and branch in
place, and investigate — nothing has been pushed, so the merge is local
and recoverable.

Once the merged result is green, ask before deleting anything:
"<feature-branch> is merged into <base-branch>. Delete the branch (and its
worktree at <path>)?" On yes: clean up the worktree (Step 5), then
`git branch -d <feature-branch>`. Without a yes, both stay.

### They ask to push, or to open a pull request

```bash
git push -u origin <feature-branch>
# From a detached HEAD, name the new branch on the remote:
# git push origin HEAD:refs/heads/<new-branch>
```

A pull request only when they asked for one: create it against
<base-branch> with the forge's tooling, following the repo's PR template
and conventions if present, and report the URL. With a dev-workflow task:
`dev-cli --workflow log --kind pr --repo <repo> --text "#<n> <branch> → <base> · open"`.

Keep the worktree — your human partner iterates on PR feedback there.

### They ask to keep it

Report: "Keeping branch <name>. Worktree preserved at <path>."

### They ask to discard the work

This path exists only as a response to an explicit request to throw the
work away. Confirm first:

```
This will permanently delete:
- Branch <name>
- All commits: <commit-list>
- Worktree at <path>

Type 'discard' to confirm.
```

Wait for that exact confirmation. When it arrives:

```bash
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"
```

Then clean up the worktree (Step 5) and force-delete the branch:

```bash
git branch -D <feature-branch>
```

## Step 5: Cleanup Workspace

**Runs only after a merge whose cleanup your human partner agreed to, and
after a confirmed discard.** A push, a pull request and "keep it" always
preserve the worktree. Both callers have already changed directory to the
main repo root — worktree removal must run from outside the worktree —
and use the `GIT_DIR`/`GIT_COMMON`/`WORKTREE_PATH` values captured in
Step 2, from before that directory change.

**If `GIT_DIR == GIT_COMMON`:** Normal repo, no worktree to clean up. Done.

**If `WORKTREE_PATH` is under `.worktrees/` or `worktrees/`:** `coding:using-git-worktrees`
created this worktree — we own cleanup:

```bash
git worktree remove "$WORKTREE_PATH"
git worktree prune  # Self-healing: clean up any stale registrations
```

**If removal is refused** (`contains modified or untracked files`): the
worktree holds files that exist nowhere else — uncommitted plans, notes,
or scratch work. Never `--force` on your own initiative. Show your human
partner what is at stake and ask:

```bash
git -C "$WORKTREE_PATH" status --porcelain -uall
```

```
Worktree removal refused — these files were never committed:

<file list>

1. Commit them to <branch> before cleanup
2. Move them into <main repo root>
3. Delete them (unrecoverable)

Which?
```

Carry out the choice, then remove the worktree.

**Otherwise:** The host environment owns this workspace — leave it in
place. If your platform provides a workspace-exit tool, use it.

## Quick Reference

| They asked for | Merge | Push | Keep Worktree | Delete Branch |
|--------|-------|------|---------------|----------------|
| nothing yet | - | - | yes | - |
| merge locally | yes | - | until they agree | only after they agree |
| push / pull request | - | yes | yes | - |
| keep as-is | - | - | yes | - |
| discard (typed `discard`) | - | - | - | yes (force) |

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Tests passed earlier this session" | Run the suite on the tree you are about to hand over. A green run only proves the tree it ran on. |
| "They obviously want it merged" | Integration is your human partner's decision. Report, name what can come next, and stop. |
| "The plan's last task says 'push and open a PR'" | A plan is not your human partner asking now. Report that it is ready to push, and stop. |
| "They said 'push it', so I'll open the PR too" | One request, one action. Ask about the pull request. |
| "The branch is merged, deleting it is just tidying" | Ask first. A branch someone still wants costs nothing to keep. |
| "They seem done with this feature — I'll offer to discard it" | Discard happens only when your human partner asks for it in so many words. |
| "'Yeah, get rid of it' counts as confirmation" | Only the typed word `discard` authorizes deletion. |
| "The PR is up, so the worktree is clutter now" | PR feedback gets fixed in that worktree. It stays until the work lands. |
| "This other worktree looks stale — I'll clean it too" | Clean up only worktrees under `.worktrees/` or `worktrees/`. Everything else belongs to the host. |
| "Removal refused — `--force` is just finishing the cleanup" | The refusal means files exist only in that worktree. `--force` destroys them permanently. Show your human partner and ask. |
| "The merged-result failure is probably flaky" | A failing merged result stops everything. Branch and worktree stay put while you investigate. |
| "The base branch is obviously main" | Confirm the fork point or ask. Merging into the wrong base is expensive to undo. |
| "The push was rejected — force-push will fix it" | A rejected push means the remote moved. Investigate; force-push only on your human partner's explicit request. |
