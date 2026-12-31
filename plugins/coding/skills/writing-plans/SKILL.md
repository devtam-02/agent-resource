---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code
---

# Writing Plans

## Overview

Write implementation plans for an engineer who has not seen this codebase or this spec. Assume they write idiomatic code in the project's language once they know the exact interface and the exact test, and that they will make a reasonable choice wherever the plan leaves one open. What they cannot know is what you decided: which files, which names and signatures, which values from the spec, which tests prove each task. Document those. Give them the whole plan as bite-sized tasks. DRY. YAGNI. TDD. One commit per task.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

**Context:** the plan is executed on a branch in the main checkout, or in a worktree when your human partner chose one (`coding:using-git-worktrees`).

## Where the Plan Goes

Run `dev-cli --workflow show --brief` in the repository.

- **A dev-workflow task is active:** the plan is the task's `2-plan.md`,
  in the sections its template already has (see With a dev-workflow Task,
  below). The spec is the task's `1-report.md`. No separate plan file.
- **No task:** ask once where to save it, suggesting
  `docs/coding/plans/YYYY-MM-DD-<feature-name>.md`. Their answer wins.
  Commit it only when they ask.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during brainstorming. If it wasn't, suggest breaking this into separate plans — one per subsystem. Each plan should produce working, testable software on its own.

## File Structure

Before defining tasks, map out which files will be created or modified and what each one is responsible for. This is where decomposition decisions get locked in.

- Design units with clear boundaries and well-defined interfaces. Each file should have one clear responsibility.
- You reason best about code you can hold in context at once, and your edits are more reliable when files are focused. Prefer smaller, focused files over large ones that do too much.
- Files that change together should live together. Split by responsibility, not by technical layer.
- In existing codebases, follow established patterns. If the codebase uses large files, don't unilaterally restructure - but if a file you're modifying has grown unwieldy, including a split in the plan is reasonable.

This structure informs the task decomposition. Each task should produce self-contained changes that make sense independently.

## Task Right-Sizing

A task is the smallest unit that carries its own test cycle and is worth a
fresh reviewer's gate. When drawing task boundaries: fold setup,
configuration, scaffolding, and documentation steps into the task whose
deliverable needs them; split only where a reviewer could meaningfully
reject one task while approving its neighbor. Each task ends with an
independently testable deliverable.

## Step Granularity

**Each step is one action with a checkable result:**
- "Write the failing test" - step
- "Run it to make sure it fails" - step
- "Implement the minimal code to make the test pass" - step
- "Run the tests and make sure they pass" - step
- "Commit" - step

## Plan Document Header

**A plan saved as its own file starts with this header** (in `2-plan.md` the
same content goes into the template's sections):

```markdown
# [Feature Name] Implementation Plan

> **For agentic workers:** implement this plan task by task with coding:executing-plans (the default) or coding:subagent-driven-development (when your human partner chose it), and only once they ask for it. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** [One sentence describing what this builds]

**Architecture:** [2-3 sentences about approach]

**Tech Stack:** [Key technologies/libraries]

**Spec:** [path to the spec/design doc this plan implements — the plan
argues from the spec, so the spec travels with it; executors read both]

## Global Constraints

[The spec's project-wide requirements — version floors, dependency limits,
naming and copy rules, platform requirements — one line each, with exact
values copied verbatim from the spec. Every task's requirements implicitly
include this section.]

## Review Focus

[The five input classes or failure modes the spec implies but no task's
tests exercise that are most likely to bite a person using this software
— one line each, naming the input or condition and the behavior a
reasonable person would expect, most likely first. The spec is a vision
document: it says what the software must do, not everything it will
meet, and its silence on an input is not permission for that input to
break the program. Write the list here, once, with the spec in front of
you. Then, for each line, add the test that pins it to the task that
owns the code, in that task's own step style.]

---
```

## Task Structure

````markdown
### Task N: [Component Name]

**Files:**
- Create: `exact/path/to/file.py`
- Modify: `exact/path/to/existing.py`
- Test: `tests/exact/path/to/test.py`

**Interfaces:**
- Consumes: [what this task uses from earlier tasks — exact signatures]
- Produces: [what later tasks rely on — exact function names, parameter
  and return types. A task's implementer sees only their own task; this
  block is how they learn the names and types neighboring tasks use.]

- [ ] **Step 1: Write the failing test**

```python
def test_specific_behavior():
    result = function(input)
    assert result == expected
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/path/test.py::test_name -v`
Expected: FAIL with "function not defined"

- [ ] **Step 3: Implement `function(input: InputType) -> ResultType` in `exact/path/to/file.py`**

One line on the approach when the signature and the test leave a choice
(which library call, which data structure); a code block only for an
algorithm they do not determine.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/path/test.py::test_name -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/path/test.py src/path/file.py
git commit -m "add specific feature [TN]"
```
````

**The heading is a contract.** The helper scripts of the executing skills
find a task by its heading: `#`s, the English word `Task`, the ID, then a
colon or a space. The ID is `N` (`### Task 3:`) or `T<n>` (`### Task T3:`,
always with a dev-workflow task). Translate the name after the colon, never
the word `Task`. A task block runs to the next task heading, or to the
next heading above its own level (`## 5. ...` after `### Task T9`); inside
a block use bold titles or `####`.

**The commit step** names the files and the message, in the project's
commit format; with a dev-workflow task the message ends with `[T<n>]`.
Whether the executor commits after each task is asked once at execution
time: the step says what the commit is, not that it must happen. A plan
never contains a push, a merge, a pull request or a branch deletion.

## What a Step Contains

A step is done when the implementer can write exactly one reasonable thing
from it. That is the whole requirement: unambiguous, not complete. Each kind
of step carries what makes it unambiguous and nothing more:

- **A test step:** the test's name and its assertions, as code, with the
  spec's exact values in them.
- **A code step:** the exact signature (name, parameters, return type), the
  file it lives in, and the specific values the spec pins. The implementer
  writes the body. A body appears only for an algorithm the signature and
  tests do not determine, or for exact copy the spec fixes.
- **A verification step:** the command to run and the output that means it
  passed.
- **A reference to another task:** that task's Interfaces block says what
  to use; the plan does not repeat that task's code.

A plan is the set of decisions the implementer cannot make alone. A plan
longer than the code it describes has written the code instead. Lines that
decide nothing ("TBD", "handle edge cases", "add appropriate validation",
"write tests for the above", a type or function no task defines) are the
opposite failure, and the self-review catches both.

## Self-Review

After writing the complete plan, look at the spec with fresh eyes and check the plan against it. This is a checklist you run yourself — not a subagent dispatch.

**1. Spec coverage:** Skim each section/requirement in the spec. Can you point to a task that implements it? List any gaps.

**2. Step scan:** Every step must let the implementer write exactly one reasonable thing, and no step may carry more than that: a line that decides nothing is a gap, a function body the signature and tests already determine is a transcript. Fix both.

**3. Type consistency:** Do the types, method signatures, and property names you used in later tasks match what you defined in earlier tasks? A function called `clearLayers()` in Task 3 but `clearFullLayers()` in Task 7 is a bug.

**4. Review Focus:** For each input class or failure mode the spec implies, is there a task whose tests exercise it? The five uncovered ones most likely to bite a person go in the Review Focus section, and each line there gets its test added to the owning task. An empty section means you checked and found none, not that you skipped the check.

**5. Proportion:** Compare the plan's length to the spec's. A plan several times longer than the spec it implements is a transcript of the program, not a plan. If code blocks are most of the document, replace bodies with signatures, test names and assertions, and check that each step is still unambiguous.

If you find issues, fix them inline. No need to re-review — just fix and move on. If you find a spec requirement with no task, add the task.

## With a dev-workflow Task

`dev-cli --workflow standards dev-workflow plan` gives the writing rules
(language, limits: 60 KB); the report (§3, §5, §6) is the spec. The plan
template's sections take the content like this:

| This skill | `2-plan.md` |
|---|---|
| Goal | §1, with the "done when" criteria |
| Architecture, Tech Stack | §3, with a link to the report: do not copy it |
| Global Constraints, Review Focus | §3, as two paragraphs titled in bold (`**Global Constraints**`, `**Review Focus**`) |
| File Structure | §3 or §4, as a short list |
| the tasks | §4: the two tables first (work groups `V<n>`, then work items `T<n>`, which are this skill's tasks, with estimates), then one `### Task T<n>: <name>` block per row of the work item table |
| branch, order | §5 |
| configuration, database, Kafka, API changes | §6, one line each. They are listed, never executed by the plan |
| test commands | §7 |
| decisions already made | §9 |

- Steps in a task block are numbered (`**Step 1: ...**`), without
  checkboxes: the plan holds no progress. The `✅` in §4 is set by dev-cli
  when a task is logged done.
- Hotfix tasks have no plan: the short plan is the report's §6.1.
- Open questions: `dev-cli --workflow log --kind ask`, not a "TBD" in the plan.

More in [dev-workflow.md](../../references/dev-workflow.md).

## Execution Handoff

After saving and self-reviewing the plan:

1. With a dev-workflow task: `dev-cli --workflow check --doc plan`, and fix
   what it reports.
2. Link the plan for your human partner to read, and say in a few lines
   what it contains: the tasks, the order, what is not in it.
3. Say how it can be executed, with your recommendation:
   - **Inline (default)** - coding:executing-plans. I implement every task
     myself in this session, then one fresh reviewer checks the whole
     branch. Cheapest and fastest; no independent review until the end.
   - **Subagent-driven** - coding:subagent-driven-development. A fresh
     subagent implements each task and a fresh reviewer checks it before
     the next one starts. Most thorough; costs a fresh context per task
     and per review, and needs a commit per task.

   Recommend subagent-driven only with a reason from the plan: many tasks,
   tasks that depend on each other's interfaces, a shipped mistake that
   would be expensive.
4. Stop. Do not load an executing skill, create a branch or touch code.

**"Plan written to `<path>`. Please review it: does it capture what you
want? When you want it implemented, tell me, and say if you prefer
subagent-driven over inline."**

Writing the plan is not a request to run it. Execution starts when your
human partner asks for it; with a dev-workflow task that is also when they
move the task to the code step, which you never do for them.
