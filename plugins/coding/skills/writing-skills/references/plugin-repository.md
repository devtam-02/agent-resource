# A Skill in a Plugin Repository

Read this when the skill you write or change lives in a repository of Claude
Code plugins, such as `agent-resource` (the repository this plugin comes
from). It says where each file goes, what is tested with code, and how your
human partner tries the result. The repository's own `README.md` wins where
it says otherwise: read its sections on layout, settings and editing first.

## Where Things Go

```
plugins/<plugin>/
  .claude-plugin/plugin.json   # name, description, version, author, keywords (license: see below)
  README.md                    # what the plugin does, its skills, its settings
  skills/<skill-name>/
    SKILL.md                   # frontmatter + body
    references/                # read on demand, linked from SKILL.md
    scripts/                   # tools this skill runs
  agents/<agent-name>.md       # only if the plugin has subagents
  hooks/hooks.json, hooks/*.py # only if the plugin has hooks
  scripts/                     # tools shared by several skills of the plugin
  tests/test_*.py              # tests of the scripts and hooks
```

- **A new skill goes into the plugin whose subject it shares.** A new plugin
  is your human partner's decision: propose the name and wait.
- **A new plugin** also gets one row in the plugin table of the repository's
  `README.md`. There is no `commands/` folder: a skill is the command
  (`/<plugin>:<skill>`).
- **The description in `plugin.json`** lists the skills. Update it when you
  add one.
- **A file read by several skills** goes in `plugins/<plugin>/references/`
  and is linked with a relative path (`../../references/<file>.md`).

## SKILL.md in a Plugin

- `name` is the folder name. In prose, name another skill as
  `<plugin>:<skill>`.
- Run a script through its interpreter, with a path that starts at the
  plugin: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/<skill>/scripts/<tool>.py"`.
  Never a path on your machine, and never a bare relative path: the working
  directory is the project of whoever uses the skill, not the plugin.
- Optional frontmatter the repository already uses: `argument-hint` (shown
  after `/<plugin>:<skill>`), `effort`. Other fields: the
  [Claude Code skills reference](https://code.claude.com/docs/en/skills).
  Add one only when you have a reason you can state.

## Scripts and Hooks

- Python standard library only, or `bash`. No `pip install`, no `npm
  install`: the plugin is copied to machines that have neither.
- UTF-8 in and out whatever the console; accept `C:\...` and `/c/...` paths.
- A setting is read from the user's settings file the way the repository's
  README says (an environment variable of the same name wins). A secret is
  never in a plugin file, an example, a test or an error message.
- Mark an executable file in git, since the working copy may not keep the
  bit: `git add --chmod=+x <file>` for a new file, `git update-index
  --chmod=+x <file>` for one git already tracks. Staging that one file is
  not a commit. Line endings are LF.
- A hook that guards something reads the whole tool input and fails open
  only where the README says so. A hook is code that runs on every machine
  that installs the plugin: it needs tests more than anything else here.

## What Is Tested, and Where

A skill has two kinds of behaviour, tested in two ways.

| What | How | Where |
|---|---|---|
| A script or hook: same input, same output | `unittest` classes, run by pytest | `plugins/<plugin>/tests/test_<script>.py` |
| The text: what an agent does after reading it | pressure scenarios and micro-tests with subagents (this skill) | not in the test suite; the result goes in the commit message or the task log |

For the script tests:

- Write the failing test first (coding:test-driven-development).
- Nothing leaves the machine: a fake of the outside program or service, a
  temporary folder, a temporary git repository. Never the user's settings
  file, vault, Jira or database.
- A test that needs a tool the machine may lack (`bash`, `git`, `node`)
  skips with the reason; it does not fail and it does not pass silently.
- A test stops every process it started.
- A test that starts a server, even on localhost, runs only when asked for
  (an environment switch) and skips with the reason otherwise: running the
  suite must start nothing by itself.
- Run them from the repository root:
  `python -m pytest plugins/<plugin>/tests -q`. No pytest on the machine:
  `python -m unittest discover -s plugins/<plugin>/tests` runs the same
  classes.

Text checks that a regular expression can do (a size limit, a name that
must not appear, a referenced skill that must exist) are tests too: put
them in `tests/`, not in a reminder.

## Trying It

In this order; stop at the first one that fails.

1. `claude plugin validate plugins/<plugin>`: the manifest and every
   frontmatter parse. A warning is read, an error is fixed. Advice about a
   licence, an icon or a marketplace install line is for a public plugin
   directory: plugins here are installed from the repository, and a licence
   is your human partner's choice. Report the advice; do not add a file to
   silence it.
2. The script tests (above).
3. One session with the working copy, nothing installed:
   `claude --plugin-dir plugins/<plugin>`, then call `/<plugin>:<skill>` or
   give a prompt that should trigger it.
4. Installed like on any machine, from the working copy, before any push:
   `dev-cli --agent-resource init --no-pull --only plugin/<plugin>`
   (`--dry-run` prints the plan only). It asks for confirmation; a plugin
   with hooks runs commands on the machine, so this step is your human
   partner's to start. The change is visible in a **new** Claude Code
   session.

Steps 1 and 2 are yours. Steps 3 and 4 open a session or change what is
installed: give your human partner the command, or run it when they ask.

## Before You Hand It Over

- [ ] `claude plugin validate` passes; script tests pass (paste the last line)
- [ ] the plugin's `README.md` and `plugin.json` description name the skill
- [ ] no private name in any file: company, project, service, host, person,
      customer, ticket; no token, password or internal URL, also not in an
      example or a test. The repository is public.
- [ ] executable scripts are marked in git
- [ ] a skill adapted from another project: the licence file is there, the
      source is named, and the repository's record of what was changed
      (for this plugin: `upstream/superpowers/map.json`) is up to date

Then say what was made, how it was tested, what was **not** tested (text no
agent was tried on, a step that needs a session) and how to try it, and stop.
Commit when your human partner asks for it. A push publishes the skill to
every machine that installs from the repository: it is never part of
writing a skill.
