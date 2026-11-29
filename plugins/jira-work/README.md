# jira-work

Claude Code plugin for Jira work across **several Jira sites** (Server / Data Center). Every call to
Jira goes through [dev-cli](https://github.com/devtam-02/dev-cli) (`dev-cli --jira-tool ...`): the
plugin never calls the Jira API itself, never reads the settings file and never sees a token or a
password. Read-only on Jira for now; log work comes in a later version, behind a confirmation code.

| Piece | What it does |
|---|---|
| Skill `my-work` — `/jira-work:my-work` | My issues on every site, from dev-cli's local copy (SQLite, `dev-cli --jira-tool sync`): today's plan, overdue, in progress, active sprint, new, the rest; issues I reported or watch; issues of followed colleagues (also people who left). A personal **excluded list** for work put aside (`exclude` / `include`, optional end date); followed people (`people`). Points to the `/jira` page of `dev-cli web` for today's plan, notes and setting many issues aside. Writes nothing to Jira. |
| Skill `changes` — `/jira-work:changes` | What changed on my issues on every site — new issues, status and assignee changes, other fields, new or edited comments, issues leaving my scope — as recorded by dev-cli's background scan (`dev-cli --jira-tool watch`, no AI involved), read locally; marks them seen; turns the scan on or off (systemd user timer) and changes its schedule when asked; the `/jira/changes` page for long lists. |
| Skill `jira` — `/jira-work:jira [preset\|keys\|"JQL"] [--site <id>]` | Issues of one site by preset (my open, overdue, updated, worked, sprint, project) or JQL, through `dev-cli --jira-tool scan-issues`: private cache, compact digest with attention flags, one issue in full, JSON/Markdown files. |
| Agent `jira-reader` | `model: haiku`, `effort: low`. One pull and one short answer about a large result, so the digest stays out of the main conversation. |

## Setup

```bash
dev-cli --jira-tool --config      # add the sites: id, name, URL, PAT or user + password, CA bundle
dev-cli --jira-tool sites         # every site: who you are there, Jira version
dev-cli --jira-tool sync          # first copy of your issues
dev-cli --jira-tool watch --install-timer   # background scan for changes, desktop notifications
dev-cli web                                 # the same in the browser: /jira, /jira/changes, /jira/excluded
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
`changes` came with the background scan (0.2.0), the pointers to the web pages with `/jira` (0.3.0); next
are `find` and `stats` (step 5), then `log-work` with its hook and rule (step 6).
