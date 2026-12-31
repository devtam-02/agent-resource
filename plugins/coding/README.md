# coding

Skills that guide an agent through writing code: find out what is wanted, plan, test first, find the root cause,
prove that it works, get it reviewed. Adapted from [Superpowers](https://github.com/obra/superpowers) 7.1.0 by
Jesse Vincent (MIT, see [`LICENSE`](LICENSE)). There is no hook: Claude picks a skill from its description, you
call one with `/coding:<skill>`, and the steps of the [`dev-workflow`](../../workflows/dev-workflow/) workflow name
the ones they need.

| Skill | Use it |
|---|---|
| `brainstorming` | before building: what is wanted and why, two or three approaches, your choice. Can show mockups in a local browser page. |
| `writing-plans` | several steps to do: tasks with files, interfaces, tests, steps |
| `executing-plans` | run the plan in this session, one review at the end |
| `subagent-driven-development` | run the plan with one fresh agent and one review per task; costs more |
| `test-driven-development` | any feature or fix: the failing test first |
| `systematic-debugging` | any bug or failing test: the root cause before the fix |
| `verification-before-completion` | before saying "done", "fixed", "passes" |
| `requesting-code-review` | after a large change, before a merge |
| `receiving-code-review` | review comments came back |
| `finishing-a-development-branch` | the code is done: test, then you choose merge, pull request or keep |
| `using-git-worktrees` | work that must not touch the current checkout |
| `dispatching-parallel-agents` | two or more independent problems |
| `writing-skills` | create, change or test a skill |

## With and without dev-workflow

- **A dev-workflow task is open**: the design goes into `1-report.md`, the tasks into `2-plan.md`, results into
  `3-log.md` through `dev-cli --workflow log`. A skill never starts the next step of the workflow: you do.
- **No task**: the skills work the same and ask where to save a design or a plan.

Scratch files (task briefs, review packages, progress, mockups) live in `<repo>/.dev-cli/coding/`, in folders that
ignore themselves in git.

## Never on its own

No push, merge, pull request, branch deletion or discarded work without your word. Subagents never write to the
vault, a database or Jira.

## Changing it, taking a new upstream version

The unmodified original is in [`upstream/superpowers`](../../upstream/superpowers/UPSTREAM.md);
`python upstream/compare.py <new version>` lists what changed there and which files here it concerns, and
`python upstream/merge.py <new version> --write` merges those changes into our files. After
editing a skill, update `upstream/superpowers/map.json` when a file goes from `kept` to `changed`.

Requirements: `git` and `bash` (Git Bash on Windows) for the plan scripts; `node` only for the mockup page.

## Tests

```bash
pytest plugins/coding/tests                                # or: python -m unittest discover -s plugins/coding/tests
CODING_SERVER_TESTS=1 pytest plugins/coding/tests          # also the tests that start the mockup page on localhost
```

- `test_plugin_text.py`: names, skills named in the text, links, the size of each `SKILL.md`, the upstream map.
- `test_task_brief.py`: the script that cuts one task out of a plan.
- `test_upstream_scripts.py` runs the shell and node tests kept from upstream (the folders beside it), one
  unittest per script. A missing tool (`bash`, `node`, `git`, Graphviz `dot`) skips that test and says why.
- Tests that start the mockup page's server run only with `CODING_SERVER_TESTS=1`. An agent sets it only after the
  user agreed, in that conversation, to a server being started on their machine. Three of them need the npm
  package `ws`: `npm ci` in `tests/brainstorm-server/` (git ignores its `node_modules/`), or `NODE_PATH` set to a
  folder that has `ws`. A process a script leaves running is stopped, and its test fails.
