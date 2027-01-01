---
name: app-config-access
description: >
  Read a service's configuration from the Git config repositories (one folder per service, one
  subfolder per environment: staging, uat, production, ...): list services, list the environments of
  a service, show a service's config for one environment with secrets masked, locate its files.
  Read-only. Use when the user asks what a service's config is, which value a key has on an
  environment, which services/environments exist, or says "show the config", "read the config",
  "staging config of service X", "what is this key on uat", "which services have a production config".
argument-hint: "<service> [--env staging|uat|production|...] | list [--env ENV] [text] | envs <service>"
---

# Read configuration from the config repositories

Read only. Never edit, commit or push the config repository.

## Sources

Two Git repositories, the same branch (default `master`), laid out as `<service>/<environment>/<file>`:

| Environment | Repository (key in `~/.dev-cli/.env`) |
|---|---|
| `staging` | `APP_CONFIG_STAGING_REPO` |
| every other environment (`uat`, `production`, ...) | `APP_CONFIG_REPO` |

The repository addresses live in dev-cli's configuration file `~/.dev-cli/.env`, **not** in the plugin; an
environment variable of the same name (if set) takes precedence. `APP_CONFIG_BRANCH` changes the branch,
`APP_CONFIG_CACHE` changes where the clone is stored.

## Commands

Script `scripts/app_config.py` (next to this SKILL.md file):

```bash
A="<skill folder>/scripts/app_config.py"
python3 "$A" doctor                                   # configuration + access to the 2 repositories
python3 "$A" list [--env uat] [--filter text]          # services (that have that environment folder)
python3 "$A" envs <service>                            # environments of the service, in which repository
python3 "$A" show <service> --env <env> [--file application.properties] [--keys-only] [--json]
python3 "$A" path <service> --env <env>                # folder in the cached clone
```

Every command `fetch`es the clone by itself; add `--no-fetch` to use what is already there. Exit: 0 ok,
2 bad arguments, 3 not configured, 4 no such service/environment, 5 git/network error.

## Workflow

1. Not sure it is configured → `doctor`. A key is missing or there is no access → stop, say which key is missing in
   `~/.dev-cli/.env` and point to the *Setup* section of the plugin's README. Never make up a URL, never ask for or
   write a password/token. Edit `~/.dev-cli/.env` only when the user gives the value and clearly asks for it.
2. Service name uncertain → `list --filter <part of the name>`, then ask the user to choose; do not guess.
3. Read with `show` (secret values appear as `<secret>`, user/password in a URL is masked). Open the real file
   in the `path` folder only when you need something `show` does not have (comments, line order, a file that is not
   properties/yaml).
4. Answer exactly the question: the value of a key, the difference between two environments (run `show` twice and
   compare), the list of services/environments. State the commit of the config repository that was read.

## Do not

- **Never print a secret value**, even when reading the real file: give `file:line` and the key name.
- Never send configuration content to an outside service (Canva, Telegram, ...) when the user did not ask, and
  never with secret values.
- Never edit, commit or push the config repository; no `git reset` outside the script's cache folder.
