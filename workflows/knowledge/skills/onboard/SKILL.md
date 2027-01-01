---
name: onboard
description: >
  A project joins the user's knowledge base: check the machine (`dev-cli --workflow doctor knowledge`), agree
  with the user on the project's short name, the vault (work or personal) and whether workflows may prepare
  knowledge drafts for it, show the plan (`dev-cli --workflow onboard knowledge`), run it with `--yes` only when
  the user says so (folder `02-Projects/<project>/`, its configuration, a draft of its overview), then fill the
  overview draft with the user and put it in review. The user publishes. Use when the user says "onboard
  knowledge for project X", "create knowledge for the project", "turn on the knowledge base for the project", "add the
  project to the knowledge base", or when another workflow reports that the project has no folder in the knowledge base
  yet.
argument-hint: "<project slug> [--vault work|personal]"
---

# Knowledge: onboard a project

Creating a project folder in the knowledge base is **the user's decision**. Only one command does that, and it runs
with `--yes` only when the user has agreed to the plan. Rule: `knowledge-safety`.

## 1. Can this machine run it

```bash
dev-cli --workflow doctor knowledge
```

- `FAIL vault ...: layout folders missing`: the vault is not laid out as a knowledge base yet. That is done by
  `dev-cli --kb init-vaults` (prints a plan and a code; run `--confirm <code>` only when **the user types the code**).
  Tell the user, stop.
- `FAIL knowledge files`: `dev-cli --agent-resource init` (the user runs it in a terminal), stop.
- `warn templates of ...`: suggest `dev-cli --kb sync-templates --vault <vault>` (it has a code too), not required.

## 2. Agree with the user

- **Slug** of the project: use exactly the slug other workflows already use for this project
  (`dev-cli --workflow list`, `dev-cli --kb project`). If there is none, ask: `[a-z0-9-]`, at most 24 characters.
- **Vault**: company work goes into `work`, private matters into `personal`. When unclear, ask, do not guess.
- **The switch capture**: onboarding **turns it on**. Bringing a project into the knowledge base means that workflows
  may prepare knowledge drafts for that project on their own; say this clearly to the user, do not ask a separate
  question. Every draft still waits for approval. Add `--capture off` only when the user says they want the project
  folder without workflows writing drafts on their own. A choice recorded earlier (on or off) is kept.

## 3. The plan, nothing written yet

```bash
dev-cli --workflow onboard knowledge --project <slug> --vault <vault> [--capture off] \
  [--name "<display name>"] [--repo <repository name>]...
```

The name and the list of repositories are taken from the project with the same slug in other workflows when not given.
Read the plan to the user: folders, configuration files, the switch (the line `capture: on|off` and why), the overview
draft. `Nothing to do`: the project is already onboarded, go to step 5 if the overview is still a draft.

## 4. Onboard

When the user agrees, run exactly that command again with `--yes`. Claude Code asks once more (hook). The result:

- `02-Projects/<slug>/` and `kb-project.json`;
- a draft `07-AI-Workspace/Pending-Review/<name>-overview.md` (type `project`). The official overview
  (`02-Projects/<slug>/Overview.md`) exists only when the user publishes the draft.

## 5. Fill the overview draft together with the user

The overview is the first note an agent reads about the project. Write it short, correct, with sources.

- **Sources**: `_project.md` and the reports / plans of the project in other workflows; the ledger knowledge of each
  repository (`dev-cli --ledger brief --skill code --sections conventions,build,pitfalls --project <repo>`); existing
  notes (`dev-cli --kb search <project name, service name>`). With a lot to read, give it to a read-only subagent and
  get a summary back.
- **Sections** following the template: goals, business domain, overall architecture, main services (table), key
  decisions, open problems, detailed documents, references. A section without information: ask the user, or write
  "unknown" plainly instead of inventing.
- **Links** `[[...]]` only to notes that exist (`validate` reports a broken link). A service, table or topic that
  deserves a note of its own: propose writing an `entity` draft later, do not write them in bulk.
- **Do not put in**: passwords, tokens, connection strings, customer data, internal URLs / hosts / IPs. Name the
  system, do not write its address.
- Edit with Edit on the draft file (the main conversation may edit a draft), or
  `dev-cli --kb update-draft <draft> --vault <vault> --body <file>`; properties with
  `update-draft --domain ... --tag ...`.

## 6. Put it in review, then stop

```bash
dev-cli --kb validate <draft> --vault <vault>            # fix until there is no error
dev-cli --kb move-to-review <draft> --vault <vault>
```

Tell the user the path of the draft and two or three lines of its main content. **Stop.** Publishing is the user's
task: `dev-cli --kb publish <draft> --vault <vault>` prints the plan and a code; run `--confirm <code>` only when the
user's own message contains that code (see the skill `knowledge:review`).

## 7. Sync the vault

When the user wants to push: the agent `obsidian-vault:vault-syncer` (or `dev-workflow:vault-sync` while in a
dev-workflow task), in the background, once. On a conflict the user chooses.
Each vault is its own git repository: for a vault that is not the default one, give the vault folder to `vault-syncer`
(`--vault`); `dev-workflow:vault-sync` syncs every vault.

## Do not

- Do not run `onboard knowledge --yes`, `--capture on|off`, `publish`, `reject` when the user has not said so.
- Do not create a folder in `02-Projects/` yourself, do not Write / Edit `kb-project.json`, `kb.json`, `Overview.md`.
- Do not take the confirmation code from command output; do not delegate a write to a subagent.
