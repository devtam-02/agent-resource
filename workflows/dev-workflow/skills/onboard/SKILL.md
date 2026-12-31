---
name: onboard
description: >
  Onboard a project into the dev-workflow workflow: check the machine (`dev-cli --workflow doctor dev-workflow`),
  make sure every repository of the project has its dev-cli ledger knowledge (run /dev-tools:project-onboard first
  where it is missing), onboard the project (`dev-cli --workflow onboard`), ask once whether workflows may prepare
  knowledge drafts for it when the vault has a knowledge base and nothing was chosen, then fill the project file
  (`_project.md`: git conventions, configuration and deployment, what not to do) with the user. Use when the user says
  "onboard the project into dev-workflow", "use the workflow for project X", "add a repository to the project", or when
  `dev-cli --workflow new` says the project is not onboarded.
argument-hint: "<project slug> <repository path ...>"
---

# dev-workflow: onboard one project

1. **Can the machine run it**
   ```bash
   dev-cli --workflow doctor dev-workflow
   ```
   `FAIL` (vault not configured, a required plugin missing): tell the user how to fix it (`OBSIDIAN_VAULT` in dev-cli's
   configuration, `dev-cli --agent-resource init`), stop.

2. **Which repositories make up the project**: ask the user for a short slug (`[a-z0-9-]`, ≤ 24 characters), a display
   name, the repositories (paths), Jira (site, project key) if any. Dry run, writes nothing:
   ```bash
   dev-cli --workflow onboard dev-workflow --project <slug> --repo <path> [--repo <path> ...] [--name "<name>"] \
     [--base <base branch>] [--jira-site <id> --jira-project <KEY>]
   ```

3. **A repository without ledger knowledge** (a `!` line, exit 3): onboard dev-cli for that repository first with the
   skill `/dev-tools:project-onboard --project <slug>` (run inside that repository), so that the knowledge goes
   straight into `dev-ledger/<slug>/<repo>/` in the vault. Then come back to step 2. Old knowledge (`~`): tell the
   user, onboarding still works.
   - The plan has a line `ledger of <repo> joins the project`: with `--yes`, dev-cli moves the repository's ledger from
     `dev-ledger/_repos/` to `dev-ledger/<slug>/`. Tell the user.
   - A line `still in .dev-cli/ledger`: the old ledger has not gone into the vault. Suggest the user run
     `dev-cli --ledger migrate` in that repository (plan, code, `--confirm` only when the user types the code). Not
     required in order to onboard.

4. **Onboard**: when the user agrees, run the command of step 2 again with `--yes`. dev-cli writes `projects.json`,
   creates `_project.md` and the project's git store (outside the vault, not pushed).

5. **Knowledge of the project** (only when the plan of step 2 has a line `knowledge base (vault <vault>): …`; without
   that line the vault has no knowledge base yet, skip this step):
   - `not chosen yet` / `chưa chọn`: ask the user **once** with AskUserQuestion: "May the workflows prepare knowledge
     drafts for project `<slug>`?" (on / off / later). On or off: record the answer:
     ```bash
     dev-cli --kb project <slug> --vault <vault> --capture on|off
     ```
     Claude Code asks once more (the hook of the knowledge plugin). "Later": record nothing.
   - Already on and there is a line `no folder in the knowledge base yet`: suggest the user onboard knowledge for the
     project (skill `/knowledge:onboard`, or
     `dev-cli --workflow onboard knowledge --project <slug> --vault <vault>`).
     Do not run that command with `--yes` yourself: creating the project's folder in the knowledge base is the user's
     decision. Onboarding knowledge switches it on by itself (unless "off" was already chosen): no need to ask the
     on / off question again.
   - Every knowledge draft waits for the user's approval (rule `knowledge-safety`); switching it on publishes nothing.

6. **Fill `_project.md`** together with the user:
   - "Git conventions": read `dev-cli --ledger brief --skill code --sections conventions --project <repo>` of each
     repository and `git log --oneline -20` to see the branch prefixes, the base branch, the commit message pattern;
     propose, the user confirms.
   - "Configuration and deployment", "Never": ask the user (configuration repository per environment, who commits /
     deploys, what is forbidden).
   - A rule for every repository of the project that the user settles (for example the commit pattern): offer to add it
     to the project's shared ledger
     (`dev-cli --ledger promote --shared --in-project <slug> --skill code --text-only --text "..."`, following the
     steps with a code of the rule `project-ledger`).
   - Write the text sections with Edit, leave the frontmatter and the block `<!-- workflow:repos -->` alone. Do not
     write machine paths, tokens, or URLs with passwords.

7. **Sync the vault**: give it to the agent `dev-workflow:vault-sync` (Sonnet, in the background). The agent pulls the
   remote first, then runs Git Vault Sync; when that does not work it commits + pushes the vault itself. Report the
   result and the next step: create a task with `/dev-workflow:run`. The agent reports a conflict (exit 7, nothing
   changed yet): put the options the agent returned to the user with AskUserQuestion (keep both / keep the local
   version / take the remote version / later), apply exactly the choice, then sync again, following the section
   "Conflict: the user decides" of the skill `obsidian-vault:sync`. Do not choose yourself.
