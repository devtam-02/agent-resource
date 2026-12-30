# The Branch Guard

Part of coding:subagent-driven-development and coding:executing-plans.
Follow it in Setup, before the first edit and before you dispatch Task 1:
every commit of the plan lands on the branch you are on.

**Branch before your first edit.** Run `git branch --show-current`. If it
prints `main` or `master` (or the project's own base branch), create a
branch for this plan before touching any file: `git switch -c <branch>` in
the main checkout, named as the project's rules say (without a rule, the
plan file's basename); a worktree (coding:using-git-worktrees) only when
your human partner chose one. Make every commit there. This is not a
stop: it needs no permission, so do it and keep going. Commit on the base
branch only when your human partner has said in so many words to work
there. "Execute the plan", "implement it" and "go ahead" are requests to
do the work, not consent to put it on the base branch. Name the branch in
your final message; with a dev-workflow task, log it
(`dev-cli --workflow log --kind branch`, see
[dev-workflow.md](../../../references/dev-workflow.md)).

Uncommitted changes that are not yours are a stop: ask before you switch
branches over them.

| Excuse | Reality |
|--------|---------|
| "They said implement it, and the repo is on main, so main is fine" | The request is to do the work, not where to put it. Branch first; they merge when they're ready. |
