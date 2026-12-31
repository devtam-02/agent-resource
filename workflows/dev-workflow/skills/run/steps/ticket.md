# Ticket step: `4-ticket.md` (deployment guide)

Before writing: `dev-cli --workflow standards dev-workflow ticket`. The ticket is generated from facts, never type
hashes by hand.

## Generate (or regenerate when the user says so)

1. Facts (sync the commits first):
   ```bash
   dev-cli --workflow ticket --facts --out <temporary folder>/facts.json
   ```
   Holds the repositories, branches, base branches, commits, PRs, deploys, changed configuration / migration files, the
   work item table, plan §6, the latest `code-changes/<repo>` reports.
2. A change report per service is missing: run the skill `code-review:changes` (base branch → working branch of each
   repository). Configuration of the target environment: the skill `app-config-review:app-config-review` when the user
   wants it.
3. Give it to `dev-workflow:ticket-writer` (Sonnet): the path of `facts.json`, the path of the task in the vault, the
   code-changes reports, the app-config-review result, the path of the draft file to write (temporary folder). The
   agent returns `STATUS / FILES / HUMAN`; every `HUMAN` line becomes a `log --kind ask`, asked following SKILL.md
   section 3c.
4. Read the draft, fix what is wrong, then:
   ```bash
   dev-cli --workflow ticket --write <temporary folder>/ticket.md
   ```
   dev-cli keeps the section "Human notes", the old version stays in history (`history --doc ticket`), and it reports
   missing sections. The user edited the ticket and it was not read yet: run `diff --doc ticket --seen` first (the
   command refuses otherwise).

## Check (review-ticket)

After a new commit or before a deployment stage: `ticket --facts` again, compare with the current ticket, fix each
difference with Edit (do not regenerate the whole file), tell the user what was fixed.

## After the deployment

`log --kind deploy --repo <repo> --env <environment> --text "<version>"` for each repository; a debt that is done:
`log --kind debt-done --ref N1`. The user says it is finished: `step next --yes` (to `done`).
