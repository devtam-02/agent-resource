---
name: project-context
description: >
  Keep a project's overview note (the first note an agent reads about the project) up to date: the project agent
  reads the repositories, the ledger knowledge and the project's notes (decisions, research, architecture, daily
  notes), compares them with the overview as it stands, and a revising draft of the overview is prepared, with
  the sections that change and why. Only for a project already onboarded into the knowledge base. Never
  publishes: the user approves. Use when the user says "update the Overview of project X", "update the project
  context", "project context", "is the project overview still right", "renew the overview", "refresh project overview".
argument-hint: "<project> [--vault work|personal]"
---

# Knowledge: update the overview of a project (revising draft)

The result is **one revising draft** of the project's Overview note, waiting for approval. Rule: `knowledge-safety`;
rules: `instructions/WORKFLOW_RULES.md` (section Project context) of this workflow.

## 1. Is the project in the knowledge base

```bash
dev-cli --kb project --vault <vault>                 # the vault's projects and the switch capture
dev-cli --kb search "<project name> overview" --vault <vault>
```

- The project is not in the list: stop, tell the user to onboard it first (skill `knowledge:onboard`). Do not create
  the project's folder yourself.
- The overview is not published and is still the draft from onboarding (`dev-cli --kb list --status draft` /
  `review`): go on with **that draft** (`update-draft`), do not create a second one.
- Ask the user (one question) for the paths of the project's repositories if the context does not make them clear.

## 2. Open a job and read the present state

```bash
dev-cli --kb job start --kind project-context --vault <vault> --subject "<project>"      # prints the job id
```

Give it to the agent `knowledge:knowledge-project`: vault, project, repositories, name of the Overview note, the
temporary file `state.md` (outside the vault). It only reads and returns the present state under the eight sections of
the Overview with evidence, and the table "Differences from the current overview".

## 3. Decide what changes

Read `state.md` and the current Overview (`dev-cli --kb read <Overview> --vault <vault>`):

- Change only the sections for which there is **evidence** that they differ; a "guess" goes into Open Problems as a
  question, or is left out.
- Keep what the user wrote themselves when nothing contradicts it.
- Key Decisions and Detailed Documents: link to existing notes (`[[note]]`), do not copy their content.
- Nothing differs: tell the user, `dev-cli --kb job done <job id> --detail "no change"`, stop.

## 4. The revising draft

Write the new body to a temporary file `body.md` (when long, give it to `knowledge:knowledge-writer`: type `project`,
the material is `state.md` and the current Overview). Eight sections: Goals, Business Domain, Architecture, Main
Services, Key Decisions, Open Problems, Detailed Documents, References.

```bash
dev-cli --kb create-draft --vault <vault> --revise <Overview> --job <job id>
dev-cli --kb update-draft <draft> --vault <vault> --body <body.md>
dev-cli --kb validate <draft> --vault <vault>        # until there is no error
dev-cli --kb move-to-review <draft> --vault <vault>
dev-cli --kb job done <job id> --detail "<draft>; changed sections <…>"
```

Read it again before sending: no secret value, no real customer data, no internal URL / host / IP (name the system).
A large change: give it to `knowledge:knowledge-auditor` to check the draft against `state.md` before
`move-to-review`.

## 5. Tell the user and stop

The path of the draft and a short table: which section changed, from what to what, the evidence. The user reads it in
Obsidian, then decides (skill `knowledge:review`).

## Do not

- Do not publish, do not take the confirmation code from command output: only the user types the code
  (`dev-cli --kb publish`).
- Do not Write / Edit a published Overview note or the project's configuration files; do not onboard in the user's
  place.
- Do not edit code, do not write to the ledger; do not run for several projects in one call.
- Subagents only read: the main conversation creates and edits the draft.
