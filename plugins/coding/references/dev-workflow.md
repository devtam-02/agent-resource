# The coding skills and dev-workflow

Part of the `coding` plugin. Read it before a coding skill writes a
document, commits, reviews, or finishes work. It says where things go when
the repository has a dev-workflow task, and what changes when it has none.

## 1. Is there a task?

Run `dev-cli --workflow show --brief` from the repository you work in.

| Output | Meaning |
|---|---|
| first line starts with `dev-workflow ·` | a task is active: section 2 |
| "no active task", or `dev-cli` is not installed | no task: section 3 |

With a task, the first line ends with the step (`step report`, `plan`,
`code`, `ticket`); `vault:` is the task's folder, relative to the vault root
(`dev-cli --workflow doctor dev-workflow` prints the root as `vault:`);
`items:` is the state of the plan's tasks.

Creating a task, switching to another one and moving a step (`new`, `use`,
`step ... --yes`) are your human partner's decisions. Suggest, and stop.

## 2. With a task

| What the skill produces | Where it goes |
|---|---|
| design (spec) | `1-report.md` of the task: requirements in §3, analysis in §5, the approaches and the chosen one in §6, open questions in §7 |
| implementation plan | `2-plan.md`: the solution in §3, the work in §4 (the two tables, then one `### Task T<n>: <name>` block per task), tests in §7, decisions in §9 |
| progress ledger, briefs, review packages | scratch, git-ignored (`.dev-cli/coding/sdd/<plan>/`); milestones go to the task log |
| a ruling | the ledger, and one `decision` line in the task log |
| a review result | one `review` line in the task log |

Before writing a document: `dev-cli --workflow standards dev-workflow report`
(or `plan`), and follow it: language, sections of the template, 60 KB limit.
After writing: `dev-cli --workflow check --doc report` (or `plan`).
`00-task.md`, `3-log.md` and `_index.md` change only through dev-cli. A
document your human partner edited is read first (`dev-cli --workflow diff
--doc <file> --seen`).

Log lines, one event each, run from the repository:

| When | Command (`dev-cli --workflow ...`) |
|---|---|
| a question only your human partner can answer | `log --kind ask --text "<the whole question>"` before asking; `log --kind answer --ref A<n> --text "<answer>"` after |
| start, finish or drop a plan task | `log --kind start` / `done` / `drop`, with `--item T<n>`. Log `done` at once: dev-cli ticks the plan |
| a commit | the message carries `[T<n>]`; a hook logs it. A commit made in a worktree or outside Claude: `log --sync`, from the main checkout |
| a test run that backs a claim | `log --kind test --repo <repo> --text "pass · <command> (<n> tests)"`, or `fail · ...` |
| a ruling | `log --kind decision --text "<what> · <why> · <cost if wrong>"` |
| the code differs from the plan | `log --kind finding --text "<what> · <evidence>"`; tell your human partner; the plan changes when they agree |
| a review | `log --kind review --repo <repo> --text "blocker: no · <source>"`, or `blocker: yes · ...` |

The plan holds no progress: no checkboxes ticked by hand, no log. The `✅`
in §4 is set by dev-cli.

## 3. Without a task

The skills work the same, with these differences:

- **Documents.** Ask once where the design and the plan go. Suggest
  `docs/coding/specs/YYYY-MM-DD-<topic>-design.md` and
  `docs/coding/plans/YYYY-MM-DD-<feature>.md`; your human partner's answer
  wins. Commit them only when asked.
- **No log lines.** Questions, rulings, test runs and review results go in
  your messages and in the final report.
- **Task headings** may be `### Task 1: <name>` or `### Task T1: <name>`.

## 4. Rules with or without a task

- **Stop at a step boundary.** Design approved: say the plan is next, and
  stop. Plan written: say execution is next, and stop. Every task done and
  reviewed: report, and stop. No skill starts the next step's skill on its
  own. Inside the code step, the tasks of the approved plan run one after
  another without check-ins.
- **Commits.** Ask once, before the first task: commit after each task, or
  leave the changes uncommitted for your human partner. Keep to the answer
  for the whole run. With a task the message carries `[T<n>]`.
- **Never on your own:** push, merge, open a pull request, delete a branch
  or a worktree, rewrite history. Do one of them only when your human
  partner asks for that action, in this conversation.
- **Ask first, every time:** a write to a database, to Jira, to the
  knowledge base or anywhere else outside the repository; Docker or a local
  server; a change of scope, of a public API or contract, or of stored data
  beyond what the plan says.
- **Subagents** change code only in the working tree they were given. They
  never push, never write outside it, and never run
  `dev-cli --workflow log`: the main conversation logs.
- **Branch.** A branch in the main checkout, named as the project's rules
  say. A worktree only when your human partner chooses one.
