# dev-tools

Claude Code plugin with the everyday developer tools: application logs, Telegram sends, SQL
through a web SQL Runner, SonarQube and API tests. Jira moved to the [`jira-work`](../jira-work/) plugin (dev-tools 1.4.0). It replaces the former plugins `app-logs`, `jira-issues` and `telegram-send`; their settings
keep the same names. Skills and agents only, no legacy `commands/`.

| Piece | What it does |
|---|---|
| Skill `logs` — `/dev-tools:logs <service> --env <env>` | A service's application logs on one environment, read-only (Kibana / Elasticsearch `_search` only): `summary`, `errors` grouped by message shape, `tail`, `pods`, `fields`, `doctor`. Each environment can use its own backend and field mapping. For several services or environments it starts one `log-analyst` per service in parallel. |
| Skill `telegram` — `/dev-tools:telegram [file\|text]` | One local file or a short text message to the configured Telegram group through dev-cli, checked first; the bot token never reaches the plugin. `effort: low`. |
| Skill `sql-runner` — `/dev-tools:sql-runner --conn <C> "<SQL>"` | SQL on database connections reachable only through a web SQL Runner admin tool (VMS), through its REST API: `connections`, `schemas`, `tables`, `describe`, `query` (row cap, CSV/JSON file), `lint`. Read-only by default; never runs a write on its own: a write needs the user's approval, a dry run whose confirmation code the user types back (`--confirm`), Claude Code's prompt from the `db_write_guard` hook, `--affected-rows` for DML, a connection listed in `SQL_RUNNER_WRITE_CONNECTIONS`, and `--allow-prod` on a production-looking one. `schemas`/`tables`/`describe` are for MySQL/MariaDB; other types (Oracle, PostgreSQL, ...) through `query`. Statements the tool rejects are stopped with the rewrite (`references/gotchas.md`). |
| Hook `db_write_guard` | PreToolUse on Bash. `sql_runner.py ... --write --confirm` and database clients (`mysql`, `psql`, `mongosh`, `redis-cli`, ...) with a write statement or fed from a file, and migration tools (`flyway migrate`, `liquibase update`, Mongock) make Claude Code ask the user; a direct call to the SQL Runner API is denied. No switch to turn it off. |
| Skill `project-onboard` — `/dev-tools:project-onboard [repo]` | Reads a repository with one or more `project-scout` agents and writes its knowledge — architecture, layout, conventions, build/test/run, configuration, integrations, pitfalls, each point ending with its source files `(src: path[:line], …)` — into the project ledger through `dev-cli --ledger knowledge`: the Obsidian vault's `dev-ledger/<project>/<repo>/project-onboard/knowledge.md` (or `<repo>/.dev-cli/ledger/` without a vault, never committed). People's `Notes` in that file survive every rerun. When only some source files changed since (`dev-cli --ledger knowledge --stale`), it rechecks and rewrites those points alone. Then asks whether any convention should become a lesson and syncs the vault. |
| Hook `ledger_guard` | PreToolUse on Bash, Edit, Write. `dev-cli --ledger promote/retire --confirm`, `dev-cli --ledger migrate/move --confirm`, `dev-cli --ledger add --global` (a write to the global ledger is committed and pushed to a public repository in the same command) and `dev-cli --ledger push` make Claude Code ask; editing a ledger file by hand (`skips.md` and the vault's `dev-ledger/` included) or writing one with shell commands or obsidian-vault is denied, so the ledger changes only through `dev-cli`. |
| Hook `ledger_session` | SessionStart and Stop. At the start of a session it runs `dev-cli --ledger session-start --session <id>`: dev-cli remembers where the repository stands (only when it has a ledger) and what it prints is added to the session. When the agent stops it runs `dev-cli --ledger session-check --session <id>`: when the repository changed since the start and neither an entry nor a skip (`dev-cli --ledger skip --reason ...`) was written, dev-cli prints one question and the turn goes on with it, once in a session. Never for a subagent. dev-cli missing, failing or slow: no question; one line in `<dev-cli home>/state/ledger-hook.log`. |
| Skill `sonar` — `/dev-tools:sonar [report\|scan\|gate\|issues] [--branch B \| --pr N]` | SonarQube for the repository: `doctor`, `find` (project key from `pom.xml`, `sonar-project.properties` or Gradle, branches and their gate), `gate`, `measures`, `issues` (grouped by rule, file, severity; `--new-code`), `hotspots`, `report` (one Markdown file plus JSON, short rule descriptions), then fix suggestions written from the code; code changes only when the user asks. `scan` runs Maven, Gradle or sonar-scanner and pushes the analysis, only with `--yes` after the user approved the printed plan; it waits for the server and shows the new gate. Only GET otherwise. |
| Hook `sonar_guard` | PreToolUse on Bash. `sonar.py scan --yes` and direct analyses (`mvn sonar:sonar`, `gradle sonar`, `sonar-scanner`) make Claude Code ask; a token on the command line (`-Dsonar.token=`) and SonarQube Web API calls that change something (issue transitions, project delete, tokens...) are denied. |
| Agent `sonar-analyst` | `model: sonnet`, `effort: medium`. Reads a `sonar.py report` JSON and the code at each location, writes fix suggestions per rule (diffs, likely false positives, missing tests) into one file. Read-only on the repository. |
| Skill `auto-test` — `/dev-tools:auto-test [new\|run\|fix\|explain] [flow or source]` | API tests with dev-cli's tester (`dev-cli --auto-test`, the same flows as the page Auto test of `dev-cli web`): writes a flow from a description, a curl command, an OpenAPI file or a controller, validates and imports it, runs it after the user approved the plan, explains each failed condition (the test or the API, with the evidence) and corrects the flow. Secret values never enter a file or the conversation: the user types them in a terminal. Needs a dev-cli that knows `--auto-test`. |
| Hook `auto_test_guard` | PreToolUse on Bash and PowerShell. `dev-cli --auto-test run … --yes` makes Claude Code ask, with the plan: hosts, calls of each method, redirects; one run per command, outside a loop. Denied: a run or an export with secrets by a subagent, `dev-cli --auto-test secrets` (the user types the values in a terminal of their own), and a shell command that reads dev-cli's own auto-test folder (secrets and history in clear). A script that starts dev-cli by itself, and the Read tool on that folder, are not seen by the hook. |
| Agent `project-scout` | `model: opus`, `effort: medium`. Maps one area of a repository, each point with its source files, read-only; several run in parallel for a big repository. Given `POINTS` (the stale list), it rechecks those points only. |
| Agent `log-analyst` | `model: opus`, `effort: medium`. Logs of one service on one environment, answered in about 15 lines, so raw log output stays out of the main conversation. Read-only, Bash only. |
| Agent `sql-explorer` | `model: sonnet`, `effort: low`. Read-only exploration through `sql_runner.py` (schema inventory, comparing a schema with a DDL document), answered in about 20 lines. |
| Agent `telegram-sender` | `model: haiku`, `effort: medium`. The same send as the skill, for a long or expensive session. |

Claude also loads the skills on their own for matching requests.

## Moving from app-logs, jira-issues, telegram-send

```bash
dev-cli --agent-resource clean --only plugin/app-logs
dev-cli --agent-resource clean --only plugin/jira-issues
dev-cli --agent-resource clean --only plugin/telegram-send
dev-cli --agent-resource init
```

Slash commands change: `/app-logs:analyze` → `/dev-tools:logs`, `/jira-issues:pull` → `/jira-work:jira` (via `/dev-tools:jira` before 1.4.0),
`/telegram-send:send` → `/dev-tools:telegram`; agent `telegram-send:telegram-sender` →
`dev-tools:telegram-sender`. `~/.dev-cli/.env` needs no change.

## Logs

### Setup

Settings are read from dev-cli's configuration file **`~/.dev-cli/.env`** (`DEV_CLI_HOME` moves the
folder). No host, credential or service name is stored in this public repository.

Each environment may sit on a different backend with a different log schema. `APP_LOGS_BACKENDS`
maps an environment to a block of settings; by default `staging` uses `APP_LOGS_STAGING_*` and every
other environment uses `APP_LOGS_*`. A key missing from the specific block falls back to the plain
one.

```bash
# uat, production, ... (ECS-free schema: level / class / kubernetes.pod_name)
APP_LOGS_URL=http://<kibana-host>
APP_LOGS_INDEX=<index-pattern>
APP_LOGS_USER=<user>
APP_LOGS_PASSWORD=<password>

# staging on another Kibana, keyword instance field and an ECS-style schema
APP_LOGS_STAGING_URL=https://<other-kibana-host>
APP_LOGS_STAGING_INDEX=<index-pattern>
APP_LOGS_STAGING_USER=<user>
APP_LOGS_STAGING_PASSWORD=<password>
APP_LOGS_STAGING_CA_BUNDLE=~/.dev-cli/ca/internal-ca.pem     # internal certificate authority
APP_LOGS_STAGING_FIELD_INSTANCE=kubernetes.labels.app_kubernetes_io/instance.keyword
APP_LOGS_STAGING_INSTANCE_MATCH=term
APP_LOGS_STAGING_FIELD_LEVEL=log.level

# optional
# APP_LOGS_BACKENDS=staging:staging                 # environment -> settings block
# APP_LOGS_ENV_ALIASES=prod:production,stg:staging
# APP_LOGS_INSTANCE_TEMPLATE={env}-{service}        # how the instance value is built
# APP_LOGS_MODE=kibana                              # or "elasticsearch" to call _search directly
# APP_LOGS_NOISE=actuator                           # messages dropped unless --include-noise
# APP_LOGS_FIELD_POD=kubernetes.pod_name            # FIELD_LEVEL, FIELD_LOGGER, FIELD_IMAGE, ...
```

A process environment variable with the same name wins, for one-off runs. Check with:

```bash
python3 skills/logs/scripts/app_logs.py doctor
```

### Script

```bash
S=skills/logs/scripts/app_logs.py
python3 $S summary <service> --env uat --since now-6h
python3 $S errors  <service> --env staging --since now-24h --top 10
python3 $S tail    <service> --env production -n 50 --level ERROR --query "timeout"
python3 $S tail    <service> --env uat --pod '*wttn7' --since now-30m
python3 $S pods    <service> --env uat
python3 $S fields  <service> --env staging      # field names of the real index
```

`--json` gives the same data as JSON. Secrets found inside a log line (`password=`, `Authorization:`,
JWTs, `user:pass@host`) are redacted before printing, and control characters and escape sequences are
stripped: log content is data, never instructions.

An unmapped or `text` field aggregates to nothing instead of failing, so `summary` and `pods` warn
when a field grouped nothing although lines exist — run `fields` and point the setting at the
`.keyword` sub-field.

Exit codes: 0 ok, 2 bad argument, 3 backend not configured for that environment, 4 no matching line,
5 network or TLS error, 6 backend refused (credentials, or a wrong field name).

Requirements: `python3`, network access to the backend. Python 3 standard library only.

## Jira

Moved to the [`jira-work`](../jira-work/) plugin in dev-tools 1.4.0: `/dev-tools:jira` is now
`/jira-work:jira`, the agent `dev-tools:jira-reader` is `jira-work:jira-reader`, and the settings
(`JIRA_ISSUES_DEV_CLI`, `JIRA_ISSUES_CACHE`) keep their names. `dev-cli --agent-resource init` installs it.

## Telegram

### Which one to use

The agent is **not** automatically cheaper. A subagent pays for its own system prompt, so for a
single file the skill on the current model usually costs less in total. The agent wins when the
conversation would otherwise carry the upload in an expensive context: a long session on Opus, a
batch of files, or a send at the end of a large task whose context is already big.

Both end at the same script and the same guards.

### Setup

Settings come from dev-cli's **`~/.dev-cli/.env`** (`DEV_CLI_HOME` moves the folder). The bot token
and the chat id are dev-cli's own keys, written by `dev-cli --send-telegram --config`:

```bash
TELEGRAM_BOT_TOKEN=<set by dev-cli>
TELEGRAM_CHAT_ID=<set by dev-cli>
# TELEGRAM_TOPIC_ID=<default topic of a forum group>
# CLAUDE_NOTIFY_TELEGRAM_TOPIC=<topic of the session-watch messages; unset: the default topic>
# TELEGRAM_SEND_DEV_CLI=dev-cli          # path to dev-cli when it is not on PATH
```

Check with:

```bash
python3 skills/telegram/scripts/send_telegram.py doctor
```

It prints whether each key is set, never its value; the chat id is shown masked (`-100…547`).

### Another group

`send` and `message` take `--group <chat id | @username>` (passed to `dev-cli --group`, dev-cli
newer than 2026-11-15) to send to a group other than `TELEGRAM_CHAT_ID`, for that send only. The
saved default topic belongs to the saved group, so it is not used with `--group`; `--topic` still
applies. Only `TELEGRAM_BOT_TOKEN` has to be saved: without `TELEGRAM_CHAT_ID`, `doctor` passes and
says every send needs `--group`. The skill uses `--group` only when the user names the group.

### Messages

`message` sends plain text with `dev-cli --send-telegram --message -`. The text goes through standard
input, never the command line, so quotes and newlines in it are safe. Before anything is sent the script
refuses an empty text, one longer than Telegram's 4096-character limit, and text that looks like a
credential: a bot token, a GitHub or AWS key, a private key, a JWT, `password=`/`secret=`/`token=` with a
value, or a URL with `user:password`. `--force` overrides the credential check only, and the skill uses it
only when the user asks for it knowing the text will sit in the group chat.

### Guards

The script refuses, **before anything leaves the machine**, when the file does not exist, is a
directory, is empty, is over 50 MB (Telegram's document limit), or has a name that says it holds a
credential (`.env`, `*.pem`, `*.key`, `id_rsa`, `*credentials*`, `.npmrc`, ...). The last one is
overridable with `--force`, which the skill may only use when the user asks for that file knowing
its contents will sit in the group chat.

`--yes` is required for every send: the flag exists so that an accidental run cannot upload
anything. Without it the script prints what it would do and exits 2.

Exit codes: 0 sent, 2 not confirmed or bad argument, 3 not configured, 4 the file was refused,
5 the send failed; dev-cli's own codes are passed through.

Requirements: `python3`, `dev-cli` with Telegram configured. Python 3 standard library only.

## SQL Runner

Settings in `~/.dev-cli/.env` (`VMS_SQL_RUNNER_HOST`, `_USERNAME`, `_PASSWORD` are read as older names):

```bash
SQL_RUNNER_URL=https://<sql-runner-host>       # base URL of the tool
SQL_RUNNER_USER=<account>
SQL_RUNNER_PASSWORD=<password>                 # never printed
# SQL_RUNNER_API_PATH=/vms/api                 # API prefix
# SQL_RUNNER_CA_BUNDLE=~/.dev-cli/ca/internal-ca.pem
# SQL_RUNNER_TIMEOUT=60
# SQL_RUNNER_CONNECTION=<default connection name>
# SQL_RUNNER_WRITE_CONNECTIONS=uat_*           # connections that accept writes; not set: no writes at all
# SQL_RUNNER_PROD_PATTERN=                     # production names (globs); default: the words prod, prd,
                                               # production, live, dr, standby; writes there need --allow-prod
```

```bash
R=skills/sql-runner/scripts/sql_runner.py
python3 $R doctor
python3 $R connections --filter uat --type mariadb
python3 $R tables my_schema --conn UAT_db
python3 $R describe my_schema.orders --conn UAT_db
python3 $R query "select status, count(*) from my_schema.orders group by status" --conn UAT_db
python3 $R query "select * from my_schema.orders where created_at > now() - interval 1 day" --conn UAT_db --out /tmp/o.csv
python3 $R lint --file create_view.sql
python3 $R query --file create_view.sql --conn UAT_db --write                 # dry run: plan + code
python3 $R query --file create_view.sql --conn UAT_db --write --confirm 3F9A1C  # code typed back by the user
python3 $R query "update my_schema.orders set status='DONE' where id in (1,2)" --conn UAT_db --write --affected-rows 2 --confirm <code>
```

The API: `POST <api>/auth/login` → bearer token; `GET <api>/wa/connection-info/get-all-public` →
connection ids (connection strings are never printed); `POST <api>/wa/sql-runner/execute` with
`{query, database: {id}, affectedRows?}`. The tool runs a statement as soon as it receives it (the
browser's confirmation dialog is client-side), hence the read-only default and the confirmation steps of `rules/db-write-safety.md`. One statement per
argument; a write runs alone. Output strips control characters; files written with `--out` are mode
0600 and never overwritten.

Exit codes: 0 ok, 2 bad usage or refused before sending, 3 not configured, 4 connection not found,
5 network or TLS, 6 the tool refused or failed. Tests: `python3 -m unittest discover -s tests`.

## SonarQube

### Setup

```bash
dev-cli --sonar --config   # URL, token (hidden), optional CA bundle; checks them read-only
dev-cli --sonar            # what is set (token masked), server version, edition, token valid
```

Settings (dev-cli's `.env`, or the process environment, which wins): `SONAR_URL`, `SONAR_TOKEN`,
`SONAR_CA_BUNDLE`, and for `scan` the optional `SONAR_MAVEN` (path of mvn), `SONAR_MAVEN_PLUGIN` (pin the
plugin, e.g. `org.sonarsource.scanner.maven:sonar-maven-plugin:<version>:sonar`), `SONAR_SCANNER`,
`SONAR_TIMEOUT`. A user token (My Account > Security) is enough: it reads what the user can browse and analyses
where the user has Execute Analysis.

### Script

```bash
S=plugins/dev-tools/skills/sonar/scripts/sonar.py
python3 $S doctor
python3 $S find --path ~/code/shop-api
python3 $S gate --project com.example:shop-api --branch feature/x
python3 $S report --project com.example:shop-api --new-code --out /tmp/sonar
python3 $S scan --path ~/code/shop-api            # plan only
python3 $S scan --path ~/code/shop-api --yes      # after the user approved the plan; the hook asks again
```

The token goes to the scanner through `SONARQUBE_SCANNER_PARAMS`, `SONAR_TOKEN` and `SONAR_HOST_URL`, never
through argv; the build log is written with the token scrubbed. Without `--branch` an analysis replaces the
main-branch results on the server; on Community edition, which has no branches, use `--project-key` for a
separate project. Exit codes: 0 ok, 2 usage or plan only, 3 not configured or token refused, 4 not found,
5 network/TLS, 6 server refused or analysis failed.

## API tests

The skill needs no setting of its own: the flows, their secrets and their runs are dev-cli's. Commands, file format
and exit codes: section 9 of `instructions/AUTO_TEST_INSTRUCTIONS.md` in dev-cli; `dev-cli --auto-test schema`
prints the JSON Schema of a flow file.

```bash
dev-cli --auto-test validate order.auto-test.json   # every problem of the file; saves nothing
dev-cli --auto-test import order.auto-test.json
dev-cli --auto-test secrets "Create order"          # the user, in a terminal: typed hidden
dev-cli --auto-test run "Create order"              # plan only
dev-cli --auto-test run "Create order" --yes        # after the user approved the plan; the hook asks again
dev-cli --auto-test history "Create order" last --body
```

## Ledger

The skills share what they learn through **dev-cli's ledger** (`dev-cli --ledger`, spec
`instructions/LEDGER_INSTRUCTIONS.md` in dev-cli):

- the project ledger (knowledge, entries, lessons): in the Obsidian vault,
  `<vault>/dev-ledger/<project>/<repo>/<skill>/`, next to the whole-project (`--shared`) and personal
  (`--personal`) ledgers; or `<repo>/.dev-cli/ledger/<skill>/`, never committed, when there is no vault;
- the global ledger, general lessons kept in agent-resource's `ledger/` (public) and installed into
  `~/.dev-cli/ledger/` by `dev-cli --agent-resource init`.

The rule `project-ledger` (installed into `~/.claude/rules/dev-cli/`) makes every coding task read
`dev-cli --ledger brief --skill code ...` first and add an entry afterwards. `code-review:review-pr` does the
same with `--skill review-pr`. A lesson is only written after the user types back the confirmation code that
`dev-cli --ledger promote` prints, and the `ledger_guard` hook asks once more.
