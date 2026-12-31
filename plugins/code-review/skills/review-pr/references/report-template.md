# Review PR #<PR number> — <repo name>

| | |
|---|---|
| **PR** | #<number> `<PR title>` — <state>; or "no information (Bitbucket not read)" |
| **Branches** | `<head>` (`<head sha 8>`) → `<base>` (`<base sha 8>`) |
| **Scope** | N commits · F files · **+A / −R** |
| **Commit authors** | <author names> (<first day> – <last day>) |
| **Merge** | <✅ clean / ❌ conflict: `<file>`> (Bitbucket: <canMerge, vetoes> · local trial merge: <clean/conflict>); <touches / does not touch `pom.xml`/Gradle> |
| **CI** | <SUCCESSFUL n, FAILED n> / ⚠️ **no build status at all** — no evidence yet of a green build/test / no information |
| **Stack** | <Spring Boot / Next.js / Vue / ...> (`range.stack`) |
| **DB** | <MariaDB / PostgreSQL / ...> (<detected from the JDBC URL/driver, or specified>); front-end: "—" |

> <One or two sentences: what this PR really does, whether it is a clean-up PR or not, whether there is a migration / a topic change / an API contract change.>

---

## 1. What each commit does

Group the commits by subject (for example: API contract, fixes asked for, large changes). One table per
group; one row per commit, in time order inside the group.

### Group A — <subject> (<date>)

| Commit | Effect |
|---|---|
| `<sha 7>` | **[<requirement code if any>]** <effect in 1 sentence, business or technical, with figures if there are any>. |

### Group B — <subject> (<date>)

| Commit | Effect |
|---|---|
| `<sha 7>` | … |

---

## 2. Impact assessment

Each item carries its level in the heading. Be specific: endpoint name, key name, table name, topic name, file:line.

### 🔴 <The biggest risk, a one-sentence title>

<Description: what happens, when, who is affected, why. Quote the configuration or the code as evidence
in a code block if needed.>

**To do before deploy:** <a concrete task, with the person or team in charge if known>.

### 🟡 <Medium impact, a one-sentence title>

<Short description, a table if there are several lines to compare (for example keys per environment).>

### 🟡 <API contract / integration change>

<Response/request added, removed, constraint changed. Is the calling side ready — say which clients were
checked and which are still unchecked.>

### 🟢 Sound changes

- <a concrete good point, with a short reason>
- <tests added: number of files, main classes>

### ⚪ Minor notes

- <things that do not block the merge but are worth knowing: encoding, naming, sibling repos out of step, …>
- **Not built, tests not run** (if really not done): say so and give the command to run before merging.

---

## 3. Config and database migration

<Open with: "Yes" / "None", with how serious it is. If there is no change, write "No config change"
and "No migration" and end the section.>

### 3.1 <N> new <Liquibase / Flyway> migrations (<DB>)

| File | Content | Risk |
|---|---|---|
| `<file name>` | <the change, one line> | Low / Medium / High — <short reason; is there a rollback> |

**Details of <high-risk file name>.** <the key SQL in a code block>

What to know before running on an environment with data:

1. **Table lock / duration.** <which DDL rebuilds a table, is a maintenance window needed>.
2. **Constraints / environment conditions.** <changesets that apply to one DB only, the risk of silently losing a constraint if any>.
3. **Existing data.** <SQL to check duplicates or check the data before running>:
   ```sql
   SELECT ... ;
   ```

<If any: the declaration order in the master changelog, the tables dropped and the conditions under which dropping is safe.>

### 3.2 Configuration changes (packaged)

```properties
+ <new key>=<value>        # new
- <old key>=<value>
+ <old key>=<new value>
```

**Cross-check with the environment configuration** (`env_overrides.py`, config repo commit `<sha>`):

| Key | staging | uat | production | Remark |
|---|---|---|---|---|
| `<key>` | overridden: `<value>` / — | … | … | <example: the change in code has no effect because every env overrides; ✅ the code has a default> |

<!-- "—" = the environment does not set the key, the value in the code applies. Secrets show as `<secret>`.
     Always add an auto-offset-reset row when the PR has a new Kafka consumer/group.
     Cannot cross-check: write "environment configuration not cross-checked" and why. -->


<Contradiction between the business documents and the real configuration, if any: give both figures and the source of each.>

### 3.3 Front-end

<!-- Repo without a front-end: "None". -->

| Group | Change | Note |
|---|---|---|
| Screen / route | `<page path>` | <login/permission guard added/removed> |
| API calls | added `<method path>` / removed `<path>` | <is it in the backend yet: checked / not checked> |
| Environment variables | `<KEY>` | <public (baked in at build) or server; is it in `.env.*`/Helm yet> |
| Dependency | `<package>` `<old>` → `<new>` | <major bump: breaking changes to read> |
| i18n | `<file>` | <are the new keys there in every language> |

### 3.4 Work to do outside the repo

| # | Task | Where |
|---|---|---|
| 1 | <a concrete task, for example create the topic on the Kafka cluster of each env> | Infra / DBA / Dev |
| 2 | … | … |

---

## 4. Code review

<!-- From the code-review:code-reviewer agent, each 🔴 item re-checked in the code. No defects: "No defects seen
     in the <n> files read". The agent could not run: "Code not reviewed in depth: <reason>". -->

| # | Level | File:line | Problem | Consequence | Suggestion |
|---|---|---|---|---|---|
| 1 | 🔴 | `<file>:<line>` | <one sentence> | <who is affected, and when> | <a concrete fix> |

**Details of the 🔴/🟡 items** (quote a few lines of code, why it is wrong):

```<language>
<code excerpt>
```

<!-- Only when the agent was given a PLAN: the agent's "Against the plan" table (Item / State / Evidence). -->

**Not read:** <files not reviewed>.
**Not assessed:** <what could not be concluded from the code, and why: needs a run, lies outside the repo...>.
**Questions for the author:** <open questions>.

---

## Conclusion

<One paragraph: is the PR on the right track, code quality, highlights, main risks.>

**<Conclusion: Approve / Request Changes / Needs Discussion>.** <List the things that must be settled before
merge/deploy, numbered; state which block the deploy and which are only advisable.>
