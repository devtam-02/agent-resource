---
name: project-onboard
description: >
  Read a code repository and write what a developer needs before changing it — architecture, layout,
  coding conventions, how to build/test/run, configuration, integrations, pitfalls — into the project
  ledger (`dev-cli --ledger knowledge`: the Obsidian vault's `dev-ledger/<project>/<repo>/project-onboard/
  knowledge.md`, or `<repo>/.dev-cli/ledger/` without a vault), each point with its source files, then syncs the vault. Every later coding task reads it first (rule project-ledger). When only some source files changed since, it rewrites those points alone.
  People's Notes in that file are kept across runs. Use when the user says "understand this project", "onboard
  the project", "learn the repo architecture", "coding rules of this repo", "update the knowledge", "study this
  project", "onboard this repo", or when the ledger brief says there is no knowledge or it is stale
  and the user agrees.
argument-hint: "[repo path] [--project <slug>] [--area <folder,...>]"
---

# Understand a project and write it into the ledger

The result is the repo's `knowledge.md`: 8 fixed sections, each point ending with its source,
`(src: path/to/file[:line][, path/to/file])`. Thanks to the sources, dev-cli knows which point is stale when a file changes. Every later
coding task reads that file through `dev-cli --ledger brief` (rule `project-ledger`). Spec:
`dev-cli/instructions/LEDGER_INSTRUCTIONS.md` (section 4.0: ledger in the vault).

**Where it is stored.** With an Obsidian vault the ledger sits in `<vault>/dev-ledger/<project>/<repo>/`. A repo that belongs to no project
yet sits in `dev-ledger/_repos/<repo>/`. dev-cli picks the folder itself; do not build the path yourself.

## 1. Check

```bash
dev-cli --ledger status --project "<repo>"
```

- **Not inside a git repository**: stop, tell the user.
- **Knowledge already exists**: run `dev-cli --ledger knowledge --stale --project "<repo>"` (read-only). The first line says
  `X of Y points need a recheck, Z have no source`.
  - X = 0, knowledge less than 20 commits old and no build file changed: ask the user whether to run again. If not, stop.
  - X > 0, X not more than half of Y, and Z not more than half of Y: **rewrite the stale points only** (section 3b), unless the user wants
    the whole repo read again.
  - Otherwise (most points are stale, or most points name no source because they were written in the old form): run in full, section 2 onwards.
- **No `dev-cli`**: stop, tell the user to install dev-cli.
- **The first line says the ledger is in the vault.** See which project the repo belongs to:
  - the line `belongs to no project yet` and the user has named a project (`--project <slug>`, or "this repo is in
    project shop"): add `--in-project <slug>` to every write command below;
  - no project named: ask one question, "which project (slug) does this repo belong to, or should it stay without a project?". Do not guess.
- **The line `still in .dev-cli/ledger, not migrated`**: nothing can be written to the vault yet.
  1. Run `dev-cli --ledger migrate --project "<repo>"` (without `--confirm`) and show the user the plan
     and the code.
  2. Only when the user's own message contains that code, run it again with `--confirm <code>`.
  3. The user does not want to migrate: stop.

## 2. Split into areas

- Count the source files: `git -C "<repo>" ls-files | grep -cE '\.(java|kt|ts|tsx|js|vue|py|go|cs)$'`.
- **Under about 1,500 files, one module**: one area `all`.
- **Larger, or several Maven/Gradle modules/workspaces**: split by module or first-level folder, at most 4 areas.
  Add one area `root` for build files, configuration and shared documents.

## 3. Hand to `dev-tools:project-scout`

One agent per area, all sent **in the same message** so they run in parallel, each agent writing to one temporary file:

```text
REPO=<absolute path>
AREA=<all | folder/module, ...>
OUT=<temporary folder>/scout-<n>.md
```

Do not read those areas again yourself while the agents are running.

## 3b. Rewrite the stale points only

Used when section 1 chose this way. No splitting into areas, no rereading the whole repo.

1. Write the list to a temporary file: `dev-cli --ledger knowledge --stale --project "<repo>" > <temporary folder>/points.md`.
2. Hand it to **one** `dev-tools:project-scout` (over 25 points, split the list in two, two agents in parallel):

   ```text
   REPO=<absolute path>
   AREA=all
   POINTS=<temporary folder>/points.md
   OUT=<temporary folder>/recheck.md
   ```

3. Read the current version: the file `project-onboard/knowledge.md` in the folder that `dev-cli --ledger status` prints on the line
   `project ledger of ...` (read-only). Copy the 8 sections to a temporary file, **not** the line `<!-- ledger: ... -->`, the title
   `# Knowledge` or the `Notes` section.
4. Apply each block of `OUT` to the copy: `REPLACE` swaps the old point for the `NEW` line; `DROP` removes the point; `KEEP` keeps the wording
   (change the source if the agent wrote `NEW`); the points under `## New` are added to their section. **Every other point stays word for word.**
5. Write with the command in section 4. After the write every point counts as new again (the reference is the current commit), so tell the user
   plainly which points the agent reported it could not check; do not keep them silently.

## 4. Merge into the knowledge

- Read the `OUT` files and merge them into exactly 8 sections in this order:
  `Overview`, `Architecture`, `Layout`, `Conventions`, `Build, test, run`, `Configuration`,
  `Integrations`, `Pitfalls`.
- **Keep the source of each point** in the form `(src: path/to/file[:line][, path/to/file])`, at the end of one line of the point, paths
  from the repo root; a folder ends with `/`. Merging two points merges their sources. Each point is one top-level
  bullet: dev-cli counts "one point" by that bullet.
- Remove duplicates. When two areas contradict each other, write both, each point with its source.
- **Write short, write for someone about to change the code**: commands that run as they are, clear rules, easy mistakes. Do not copy
  the README.
- **Length limits**: each section at most 4,000 characters, the whole file at most 16,000 characters. An empty section gets `—`.
- **Do not write `## Notes`**: that section belongs to people.
- **Leave out**: secret values, customer data, passwords. Write key names only.

```bash
dev-cli --ledger knowledge --project "<repo>" --path <merged file> [--in-project <slug>]
```

The command reports a format error (missing section, too long, looks like a secret): fix exactly that and run again.

The command still writes but may warn about sources:

- `warning: N of M points name no source`: look at those points again. A point read from a file gets its source and is written again;
  a point with no file to point to (inferred from the git log) stays as it is.
- `warning: sources not found in the repository: ...`: wrong path (usually counted from the area's folder instead of
  the repo root): fix it and write again.

## 5. Report and ask about rules

- Tell the user in 5–8 lines: the architecture, the build/test commands, the most important rules and easy mistakes.
- Ask: **"Should any rule in here become a lesson?"** Lessons go into the brief of every coding task.
- When the user picks one, follow the rule `project-ledger`:
  1. `dev-cli --ledger promote --skill code --text-only --text "<lesson>"`, without `--confirm`, to get the plan and the code.
  2. The user types the code back in their own message.
  3. Run again with `--confirm <code>`.
- The user wants a private note (for example "ask the DBA before changing table X"): `dev-cli --ledger knowledge --note -`
  (reads stdin), **only when they ask**.
- A lesson for every repo of the project: add `--shared` to the `promote` command. The user's own habit:
  add `--personal`.

## 6. Sync the vault

When the ledger is in the vault, finally hand the agent `dev-workflow:vault-sync` the job in the background (Git Vault Sync, when that
fails git commit + push; the remote is always pulled first). Without that agent use `obsidian-vault:vault-syncer`. Report
exactly the line the agent returns. The agent reports a conflict (exit 7, nothing changed yet): ask the user to choose one of the options
the agent returned, following the conflict section (the user decides) of the skill `obsidian-vault:sync`; do not choose yourself. When the ledger is
in the repo, skip this step.

## Do not

- Do not change the repo's code or configuration, do not commit, do not create a branch.
- Do not edit ledger files by hand (`dev-ledger/` in the vault, or `.dev-cli/ledger/`), do not write them with obsidian-vault:
  only through `dev-cli --ledger` (a hook blocks it).
- Do not write to the global ledger (`--global`) from this skill: knowledge always belongs to the project.
