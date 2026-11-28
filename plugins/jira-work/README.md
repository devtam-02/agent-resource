# jira-work

Claude Code plugin for Jira work across **several Jira sites** (Server / Data Center). Every call to
Jira goes through [dev-cli](https://github.com/devtam-02/dev-cli) (`dev-cli --jira-tool ...`): the
plugin never calls the Jira API itself, never reads the settings file and never sees a token or a
password. Read-only on Jira for now; log work comes in a later version, behind a confirmation code.

| Piece | What it does |
|---|---|
| Skill `my-work` — `/jira-work:my-work` | My issues on every site, from dev-cli's local copy (SQLite, `dev-cli --jira-tool sync`): today's plan, overdue, in progress, active sprint, new, the rest; issues I reported or watch; issues of followed colleagues (also people who left). A personal **excluded list** for work put aside (`exclude` / `include`, optional end date); followed people (`people`). Writes nothing to Jira. |
| Skill `jira` — `/jira-work:jira [preset\|keys\|"JQL"] [--site <id>]` | Issues of one site by preset (my open, overdue, updated, worked, sprint, project) or JQL, through `dev-cli --jira-tool scan-issues`: private cache, compact digest with attention flags, one issue in full, JSON/Markdown files. |
| Agent `jira-reader` | `model: haiku`, `effort: low`. One pull and one short answer about a large result, so the digest stays out of the main conversation. |

## Setup

```bash
dev-cli --jira-tool --config      # add the sites: id, name, URL, PAT or user + password, CA bundle
dev-cli --jira-tool sites         # every site: who you are there, Jira version
dev-cli --jira-tool sync          # first copy of your issues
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
`changes` (changes found by the background scan, step 3), `find` and `stats` (step 5), `log-work`
with its hook and rule (step 6).
