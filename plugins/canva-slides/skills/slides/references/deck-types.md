# Deck types

Suggested frames; drop a slide that has no real content, do not add slides to fill the frame.

## `sprint-review` — sprint wrap-up / demo

Source: the JSON of `dev-cli --jira-tool scan-issues` (the running sprint), the sprint's git log.

1. Title: sprint name, date, team.
2. Sprint goal and the result in one sentence (met / partly met / not met).
3. Done: grouped by `parent` (epic/story), not listing every small issue. `Done`/total from `summary.by_status_category`.
4. Demo: 1–3 features, one slide each, with a `Visual:` that is a screenshot/flow.
5. Time: estimated vs logged from `summary.time`; `over_estimate` issues worth mentioning.
6. Not done and why: issues still open, `overdue`, `stale`.
7. Risks / blockers that need help.
8. Next sprint: goal, work carried over.

## `tech-design` — presenting a design / asking to settle an option

Source: spec, HLD/LLD, ADR, C4.

1. Title.
2. Problem and impact (with numbers: latency, errors, cost, time spent by hand).
3. Constraints: NFRs, related systems, what must not change.
4. System context (C4 level 1, condensed).
5. Options (2–3) compared on the same criteria: a table.
6. The chosen option and why.
7. Architecture / main flow (C4 level 2 or a condensed sequence).
8. Data and transactions: schema changes, idempotency, rollback.
9. Risks and how to reduce them.
10. Rollout plan: stages, feature flags, measurement.
11. To decide: the decision, the approver, the deadline.

## `tool-intro` — introducing a tool / proposal

1. Title. 2. The work done by hand today and how long it takes. 3. What the tool does (one sentence + demo).
4. How to use it: 2–3 real commands. 5. How it works (a simple diagram). 6. Safety: data, secrets, permissions.
7. Installation. 8. Roadmap. 9. What is needed from the audience.

## `incident` — incident / postmortem (no blaming individuals)

1. Title, severity. 2. Impact: time, scope of users/transactions. 3. Timeline
(detection → handling → recovery). 4. Root cause. 5. Why it was not detected earlier.
6. What was fixed. 7. Prevention: tasks, owners, deadlines.

## `knowledge` — knowledge sharing / training

1. Title. 2. Why one needs to know (a real situation). 3–5. The main concepts, one
slide per concept with an example. 6. Common mistakes. 7. Exercise or checklist. 8. Further reading.

## `status` — progress report to management

1. Title. 2. Overall state: green/yellow/red, one sentence. 3. Progress against plan (milestones, %).
4. Done this period. 5. Risks, problems and proposals. 6. Decisions/support needed. 7. Next period.
