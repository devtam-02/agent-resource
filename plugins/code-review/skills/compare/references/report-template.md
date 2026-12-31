# Compare `<source>` → `<target>` — <repo name>

| | |
|---|---|
| **Branches** | `<source_ref>` (`<sha 8>`, <date>) → `<target_ref>` (`<sha 8>`, <date>) · merge-base `<sha 8>` (<date>) |
| **Commits still missing** | **N** commits (+D duplicates with the same content) (<authors>, <first date> – <last date>) · skipping M merge commits |
| **Already on the target** | A same content · B cherry-pick -x · C same title, different content ⚠️ · D no change left · E revert pairs |
| **Only on the target** | K commits, of which H need back-merging into `<source>` |
| **Real change when merging** | F files · **+A / −R** (`<target>` → trial merge result) · <does/does not> touch `pom.xml`/Gradle |
| **Trial merge** | ✅ clean / ❌ conflict in N files / ⚠️ trial not possible (<reason>) |
| **DB · target environments** | <MariaDB / PostgreSQL …> (<detected / specified>) · <uat, then production> |

> <Two to three sentences: what this merge brings over (in business terms), the biggest risk, and whether it can be
> merged.>

---

## 1. Commits still missing on `<target>`

Group by ticket or subject; keep time order within a group. One sentence of effect per commit (business
or technical), do not copy the commit message verbatim.

### Group A — <ticket / subject>

| Commit | Date | Author | Effect | Touches |
|---|---|---|---|---|
| `<sha 8>` | <date> | <author> | **[<ticket>]** <effect, 1 sentence> | 🗄 migration · ⚙️ config · 📨 Kafka · 📦 build · 🌐 API · 🔐 authorization |

### To confirm before counting as "already there"

| `<source>` commit | `<target>` commit | Reason | Conclusion |
|---|---|---|---|
| `<sha>` | `<sha>` | Same title, different content | <merging still changes files / content already identical> |

<!-- A ticket partly brought over (partial_tickets): add a line "Ticket <X>: <sha> is there, <sha> is still missing".
     Duplicates (commits.duplicates): one line "<duplicate sha>=<original sha>", the merge brings the content only once. -->

### Already on `<target>` (no need to bring over)

<Short table: source commit → target commit, how it was recognised (same content / cherry-pick -x). Above 10 rows
write the count and a few examples. Commits with "no change left" and revert pairs are noted here together.>

### Only on `<target>` (hotfix)

| Commit | Date | Effect | Back-merge into `<source>` |
|---|---|---|---|
| `<sha 8>` | <date> | <effect> | Needed (touches `<file>`) / Not needed (content already in the source) |

---

## 2. Impact of merging `<source>` → `<target>`

By the 8 groups of the checklist; a group with nothing says "None". Each item has its level at the start of the line and evidence
(file:line, key name, table name, topic name).

### 2.1 Kafka

| Level | Change | Topic / group / message class | What to do |
|---|---|---|---|
| 🟡 | New topic | `<key>` = `<topic>` | Create the topic on the uat/prod cluster before the deploy |

### 2.2 Database migration (<DB>)

| File | State | Content | Level — reason |
|---|---|---|---|
| `<file>` | new / modified | <the change, one line> | 🔴/🟡/🟢 — <reason; is there a rollback> |

<Details of high-risk files: the key SQL, table locks/run time, SQL to check the data before
running. Include/version order; migrations only on the target.>

```sql
-- check before running on <target>
SELECT ... ;
```

### 2.3 Config and environment variables

```properties
+ <new key>=<value>        # new
- <removed key>
```

**Cross-check with the config repo** (`env_overrides.py`, commit `<sha>`):

| Key | staging | uat | production | Remark |
|---|---|---|---|---|
| `<key>` | overridden: `<value>` / — | … | … | <example: required key, uat does not have it yet → 🔴> |

<!-- "—" = the environment does not set the key, the value in the code is used. A secret shows `<secret>`.
     Could not cross-check: write "environment configuration not cross-checked" and the reason. -->

<Configuration files of particular environments (uat/prod changed; staging changed), staging-like values in shared files.>

### 2.4 Dependencies, build, CI/CD and infrastructure

<Version changes (old → new), SNAPSHOT, Dockerfile/Helm/pipeline. If nothing, "None".>

### 2.5 API contract

<Changed endpoints/DTOs/Feign; breaking or not; clients checked and not checked.>

### 2.6 Merge conflicts

| File | `<source>` commit | `<target>` commit | Remark |
|---|---|---|---|
| `<file>` | `<sha>` | `<sha>` | <same content, easy to resolve / different logic, needs someone who understands the business> |

### 2.7 Sensitive business areas — needs confirmation

| Commit | Area | To confirm |
|---|---|---|
| `<sha 8>` | money/price · authorization · scheduled job · outbound messages · data deletion | <has it been accepted on staging> |

### 2.8 Other code risks

<🟡/⚪ from checked code flags (transaction, JPA, broad catch…). No build, no tests run (if really
not done): say so and name the command to run.>

---

## 3. Work to do

### 3.1 Before the merge

1. <resolve the conflict in `<file>` — who takes it>
2. <confirm the commits with the same title and different content>

### 3.2 Before and during the deploy (outside the repo)

| # | Task | Where |
|---|---|---|
| 1 | <create topic `<topic>` on the uat, prod clusters> | Infra |
| 2 | <add key `<key>` to the uat configuration> | Dev / DevOps |
| 3 | <back up table `<table>`, run the duplicate check> | DBA |

### 3.3 After the merge

1. <back-merge `<target>` → `<source>` for hotfix `<sha>`>

---

## Conclusion

<One paragraph: what the merge brings over, the main risks, how ready it is.>

**<Can be merged / Merge after handling / Should not be merged yet>.** <The things that must be settled, numbered; say which
block the merge/deploy and which are merely advisable.>
