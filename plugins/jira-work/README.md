# jira-work

Claude Code plugin for Jira work across **several Jira sites** (Server / Data Center). Every call to
Jira goes through [dev-cli](https://github.com/devtam-02/dev-cli) (`dev-cli --jira-tool ...`): the
plugin never calls the Jira API itself, never reads the settings file and never sees a token or a
password. It writes to Jira in two ways only, log work and creating issues from drafts, each behind a dry
run and a confirmation code the user types back.

| Piece | What it does |
|---|---|
| Skill `my-work` — `/jira-work:my-work` | My issues on every site, from dev-cli's local copy (SQLite, `dev-cli --jira-tool sync`): today's plan, overdue, in progress, active sprint, new, the rest; issues I reported or watch; issues of followed colleagues (also people who left). A personal **excluded list** for work put aside (`exclude` / `include`, optional end date); followed people (`people`). Hours logged this week and the hours still missing (`worklog`), leave days and holidays (`leave`, kept on this machine). Points to the `/jira` pages of `dev-cli web` for today's plan, notes, setting many issues aside and the week grid. Writes nothing to Jira. |
| Skill `changes` — `/jira-work:changes` | What changed on my issues on every site — new issues, status and assignee changes, other fields, new or edited comments, issues leaving my scope — as recorded by dev-cli's background scan (`dev-cli --jira-tool watch`, no AI involved), read locally; marks them seen; turns the scan on or off (systemd user timer) and changes its schedule when asked; the `/jira/changes` page for long lists. |
| Skill `find` — `/jira-work:find` | Old issues of a person on every site, deactivated accounts too, through `dev-cli --jira-tool find`: assigned (now or before), reported, logged work, commented; narrowed by words, project, dates. Asks which person when several match; never picks one itself. |
| Skill `stats` — `/jira-work:stats` | `dev-cli --jira-tool stats` explained: hours by day, week, project, issue or status against required hours (leave days off), log ratio up to today, issues done and their lead time; one colleague or every followed person. dev-cli computes, the skill only reads the numbers. |
| Skill `log-work` — `/jira-work:log-work` | Log work through `dev-cli --jira-tool log-work`: one issue, or a whole day proposed from `log-work --suggest` (the day's plan, your own Jira changes, commits in `JIRA_LOGWORK_REPOS`, issues in progress) within the hours still missing. Dry run first, the table shown, then the code the user types back; each line checked on Jira (duplicate, permission) before it is written; results per line (written, already there, not sent, maybe sent, refused). |
| Skill `create-task` — `/jira-work:create-task` | Create issues through `dev-cli --jira-tool create-task`: the request becomes drafts saved on the machine (project, type, summary, description, parent — an issue on Jira or another draft —, assignee, estimate, due, labels, priority, the project's required custom fields found with `--fields`); the table shown, then the code the user types back; parents created first, each draft looked for among the user's recent issues so nothing is created twice. Drafts not confirmed stay saved: the `/jira/tasks` page of `dev-cli web` lists, edits, copies, deletes and creates them; asked to change one, the skill edits it in place (a plan item with `"id"`, only the fields that change) instead of drafting it again. Finds a parent with `--find-parent` (read only). |
| Hook `jira_guard.py` | `ask` before `log-work --confirm` and `create-task --confirm` (Claude Code shows what will be written); `deny` for changing commands inside the plugin's subagents; `deny` for writes to a Jira REST API by hand (curl, httpie, requests…) and for reading `JIRA_*_TOKEN` / `JIRA_*_PASSWORD` or `~/.dev-cli/.env`. |
| Skill `jira` — `/jira-work:jira [preset\|keys\|"JQL"] [--site <id>]` | Issues of one site by preset (my open, overdue, updated, worked, sprint, project) or JQL, through `dev-cli --jira-tool scan-issues`: private cache, compact digest with attention flags, one issue in full, JSON/Markdown files. |
| Agent `jira-reader` | `model: sonnet`, `effort: low`. One question, one short answer about a large result: a pull from Jira (`jira_pull.py`) or dev-cli's local data (`my-work`, `changes`, `worklog`, `find`, `stats`, the task drafts list). Used by `jira`, `my-work`, `changes`, `find`, `stats` when the result is long. |
| Agent `jira-parent-finder` | `model: sonnet`, `effort: medium`. For a list of work items: the parent each should go under (open stories and tasks, parents of the user's sprint sub-tasks, word searches) with reason and confidence, and the project's required fields with allowed values. Used by `create-task` from 3 items up. |
| Agent `work-evidence` | `model: sonnet`, `effort: medium`. What the user worked on over a range of days: hours logged and missing, `log-work --suggest` of each day, the user's commits, reports and notes of the vault (through obsidian-vault's script); work items with evidence and effort hints. Used by `log-work` (several days) and `create-task` (tasks for work already done). |
| Subagents only read | The main conversation writes plans and drafts, shows them and waits for the code; the hook denies changing commands inside the three agents. |

## Setup

```bash
dev-cli --jira-tool --config      # add the sites: id, name, URL, PAT or user + password, CA bundle
dev-cli --jira-tool sites         # every site: who you are there, Jira version
dev-cli --jira-tool sync          # first copy of your issues
dev-cli --jira-tool watch --install-timer   # background scan for changes, desktop notifications
dev-cli --jira-tool leave --import holidays.txt   # holidays of the year (leave --add for your own days off)
dev-cli web                                 # the same in the browser: /jira, /jira/worklog, /jira/tasks, /jira/stats ...
```

Settings live in dev-cli's `~/.dev-cli/.env` (`JIRA_SITES`, `JIRA_SITE_<ID>_*`; see dev-cli's
`config/.env.example`). The plugin's own keys, unchanged from dev-tools: `JIRA_ISSUES_DEV_CLI` (path to
dev-cli when it is not on PATH), `JIRA_ISSUES_CACHE` (cache folder of the `jira` skill).

## Moving from dev-tools:jira

`/dev-tools:jira` is now `/jira-work:jira`; agent `dev-tools:jira-reader` is `jira-work:jira-reader`.
`dev-cli --agent-resource init` installs this plugin and the slimmer dev-tools (1.4.0). Nothing to
clean: dev-tools stays installed, it only lost these two pieces.

## Roadmap

Spec: dev-cli `instructions/JIRA_WORK_INSTRUCTIONS.md`. Each step of dev-cli brings its skill here:
`changes` came with the background scan (0.2.0), the pointers to the web pages with `/jira` (0.3.0), `find`,
`stats` and the missing hours in `my-work` with `worklog`/`leave` (0.4.0), `log-work` with its hook and the
`jira-safety` rule of agent-resource (0.5.0), `create-task` with the task drafts page (0.6.0), the read-only subagents `jira-parent-finder` and `work-evidence` and the wider `jira-reader` (0.7.0), saved
drafts edited in place by `create-task` (0.8.0).
