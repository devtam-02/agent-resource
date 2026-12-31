# dev-workflow

One developer takes one task from analysis to production:

```text
report  →  plan  →  code + log  →  ticket  →  done
```

| Task type | Steps | Documents |
|---|---|---|
| feature | report → plan → code → ticket | task, report, report_summary, plan, plan_summary, log, ticket |
| bug | report → plan → code → ticket | task, report, report_summary, plan, plan_summary, log, ticket |
| hotfix | report (with a short plan) → code → ticket; two follow-up debts due in 48 hours | task, report, report_summary, log, ticket |
| analysis | report | task, report, report_summary, log |

- **Where the work lives:** the Obsidian vault, `workflows/dev-workflow/<project>/<YYYY-MM-DD-HHMM_0-slug>/` (a task made from it: `_1`, `_2`…):
  `00-task.md` (state), `1-report.md`, `2-plan.md`, `3-log.md` (append-only), `4-ticket.md` (upcode guide),
  `assets/`.
- **Quick check:** `1-report_summary.md` and `2-plan_summary.md` say the same in one screen, in plain words: the
  conclusion, what will be done, what needs your eyes. They are redone each time the agent writes or changes the
  report or the plan; when they differ, the full document is right.
- **You stay in charge:** every document can be reviewed and edited in Obsidian at any time. The agent proposes,
  you decide what comes next ("write the plan from the report", "re-check the report against my plan", "move
  to code"). Nothing is locked, nothing moves on by itself.
- **Who changed what:** each project has a local git repository (outside the vault, no remote, never pushed).
  Agent edits are committed as the agent; your edits show up as changes git sees, by section, and are committed
  as yours once the agent has read them. History and undo of an agent edit come with it.
- **Scripts do the mechanical part** (`dev-cli --workflow`): folders, state, the commit log (a hook, no tokens),
  checks, the facts of the ticket. Read-only subagents gather; the main conversation writes.
- **The vault is synced after every request** (agent `vault-sync`).
  - The remote's new commits are always pulled first.
  - Then Git Vault Sync runs through Obsidian. When Obsidian is closed or the plugin fails, the changes are
    committed and pushed with git instead, never forced.
  - When pulling would conflict, nothing is changed. You choose: keep both, keep this machine's, take the
    remote's, or later.
- **With the `coding` plugin (optional):** the steps name its skills, each step's guide says when.
  - report: `coding:brainstorming` finds out what is wanted and compares approaches; `coding:systematic-debugging`
    finds the root cause of a bug or a hotfix. The result is the report itself, no design file in the repository.
  - plan: `coding:writing-plans` adds one `### Task T<n>: <name>` block per task below the two tables of §4.
  - code: `coding:executing-plans` runs the approved plan in the session, with test first
    (`coding:test-driven-development`), evidence before "done" (`coding:verification-before-completion`) and a
    review against the plan (`coding:requesting-code-review`).
  - Without the plugin the steps work as before. With it, the workflow's rules still hold: a skill stops at the
    end of its step, and commits, pushes and pull requests stay your decisions.
- **Before a project can use it:** every repository of the project has its dev-cli ledger knowledge
  (`/dev-tools:project-onboard`), then `dev-cli --workflow onboard dev-workflow --project <slug> --repo …`.

## Files of this workflow

| File | Purpose |
|---|---|
| `workflow.json` | the definition dev-cli reads (fixed name): task types, steps, checks, documents, actions, required plugins |
| `STANDARDS.md` | how each document is written; `dev-cli --workflow standards dev-workflow <doc>` prints one part |
| `templates/*.md.j2`, `templates/blocks/` | the documents `dev-cli --workflow new` creates; the parts of `00-task.md` dev-cli rebuilds |
| `.claude-plugin/plugin.json` | the Claude Code side, installed by `dev-cli --agent-resource init` like a plugin |
| `skills/run/` | `/dev-workflow:run`: create or resume a task, do the one thing asked; `steps/` holds one guide per step, loaded only for the current one |
| `skills/onboard/` | `/dev-workflow:onboard`: doctor, ledger knowledge first, onboard, fill `_project.md` with the user |
| `agents/workflow-scout.md` | Sonnet, read-only: code, config and notes for the report |
| `agents/ticket-writer.md` | Sonnet, read-only: the ticket draft from `ticket --facts`, written to a temporary file |
| `agents/summary-writer.md` | Sonnet, read-only: the one-screen summary of the report or the plan, written to a temporary file |
| `agents/vault-sync.md` | Sonnet, in the background after every request: syncs the vaults through `scripts/vault_sync.py`, one line for each repository |
| `scripts/vault_sync.py` | For the repository of every vault (the one of `OBSIDIAN_VAULT`, then those `dev-cli --kb vault-info --json` names; each vault is the root of its own repository): pull first (nothing done when that would conflict: exit 7 with the options); Git Vault Sync, never for a vault below a git root; when it fails (not a conflict), `git commit` + `git push` of the pending notes, never forced, never a plugin's settings (`.obsidian/plugins/*/data.json`) or secret-looking files. One line for each repository; a conflict in one does not stop the others |
| `hooks/workflow_hook.py` | every `dev-cli --workflow new` the agent runs goes through Claude Code's permission prompt (type, title, source task, `--use` shown), so no task is created without the user; commits into the log (no tokens); the agent's writes recorded as the agent's; no hand edits of `00-task.md` / `3-log.md` / `_index.md`; no overwrite of user edits not read yet; subagents never write; one line at session start when the repository has a task |
| `tests/` | the hook's and the sync script's tests (`python3 -m pytest workflows/dev-workflow/tests`) |

Uses: `dev-tools` (project-onboard, log-analyst, sql-explorer), `obsidian-vault`, `code-review`,
`app-config-review`, `jira-work`, `knowledge` and `coding` (optional). Spec: dev-cli `instructions/WORKFLOWS_INSTRUCTIONS.md`.

Limits: an agent edit of `_project.md` is not recorded as the agent's (no task to attach it to), so it shows as the
user's edit in the project's history.
