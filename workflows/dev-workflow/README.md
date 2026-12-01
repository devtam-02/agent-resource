# dev-workflow

One developer takes one task from analysis to production:

```text
report  →  plan  →  code + log  →  ticket  →  done
```

| Task type | Steps | Documents |
|---|---|---|
| feature | report → plan → code → ticket | task, report, plan, log, ticket |
| bug | report → plan → code → ticket | task, report, plan, log, ticket |
| hotfix | report (with a short plan) → code → ticket; two follow-up debts due in 48 hours | task, report, log, ticket |
| analysis | report | task, report, log |

- **Where the work lives:** the Obsidian vault, `dev-workflow/<project>/<YYYY-MM-DD-slug>/`:
  `00-task.md` (state), `1-report.md`, `2-plan.md`, `3-log.md` (append-only), `4-ticket.md` (upcode guide),
  `assets/`.
- **You stay in charge:** every document can be reviewed and edited in Obsidian at any time. The agent proposes,
  you decide what comes next ("write the plan from the report", "re-check the report against my plan", "move
  to code"). Nothing is locked, nothing moves on by itself.
- **Who changed what:** each project has a local git repository (outside the vault, no remote, never pushed).
  Agent edits are committed as the agent; your edits show up as changes git sees, by section, and are committed
  as yours once the agent has read them. History and undo of an agent edit come with it.
- **Scripts do the mechanical part** (`dev-cli --workflow`): folders, state, the commit log (a hook, no tokens),
  checks, the facts of the ticket. Read-only subagents gather; the main conversation writes.
- **Before a project can use it:** every repository of the project has its dev-cli ledger knowledge
  (`/dev-tools:project-onboard`), then `dev-cli --workflow onboard dev-workflow --project <slug> --repo …`.

## Files of this workflow

| File | Purpose |
|---|---|
| `workflow.json` | the definition dev-cli reads (fixed name): task types, steps, checks, documents, actions, required plugins |
| `STANDARDS.md` | how each document is written; `dev-cli --workflow standards dev-workflow <doc>` prints one part |
| `templates/*.md.j2` | the documents `dev-cli --workflow new` creates |

Uses: `dev-tools` (project-onboard, log-analyst, sql-explorer), `obsidian-vault`, `code-review`,
`app-config-review` and `jira-work` (optional). Spec: dev-cli `instructions/WORKFLOWS_INSTRUCTIONS.md`.

Status: dev-cli runs all of it (spec steps 1a–1c): tasks, log, generated blocks of `00-task.md` from
`templates/blocks/`, onboarding, checks, steps, the project's document history (`diff`, `history`, `undo`),
commits in the log (`log --commit` for the hook, `log --sync`), the ticket (`ticket --facts`, `ticket --write`).
The Claude Code side of this workflow (skills, read-only agents, the hooks) comes next.
