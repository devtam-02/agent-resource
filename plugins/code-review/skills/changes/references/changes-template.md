# Changes `<from>` → `<to>` — <repo>

<!-- No front matter (obsidian_note.py adds it), no figures table, no summary paragraph at the top.
     Two groups of readers:
       - BA/Test: section 1, business language, NO class/file/method names;
       - Dev: sections 2-9, short, as tables or lists; evidence is key names, endpoints, topics, tables, files, shas.
     An empty section says "None". Do not copy commit messages, do not write long paragraphs. -->

## 1. Business flows to accept

| # | Business flow | Change (before → after) | What to test | Level |
|---|---|---|---|---|
| 1 | <name of the flow as users/BA know it> | **Before:** <old behaviour, 1 sentence><br>**After:** <new behaviour, 1 sentence> | <main test case, edge cases> | 🔴 / 🟡 / 🟢 |

<!-- 🔴 changes business rules, money, permissions, data deleted/modified; 🟡 changes display, order, defaults; 🟢 additions that do not change old flows.
     The "Change" column: "**Before:** …<br>**After:** …" (a Markdown table cannot really break a line; <br> displays as
     a line break). A completely new flow: "**New:** …". One point per cell, do not merge several changes into one cell. -->

**May be affected (regression testing):**

- <a flow not changed directly but sharing the modified part>

**No behaviour change:** <refactoring, Sonar, tests… merged into one line>

## 2. Configuration

- <2–5 lines: which groups of keys are added/changed/removed and what for; keys that must be declared on the environment>

```properties
# Taken from config.snippet of the JSON; group meaningfully, keep <secret> as masked.
# ===== <file> =====
# --- added ---
<key>=<value>
# --- changed (old value in the comment) ---
<key>=<new value>    # old: <old value>
# --- removed ---
# <key>
# ===== must be defined on the environment (read by code, no default) =====
<KEY>=
```

<Other configuration files (Helm, k8s, docker-compose, files of particular environments): one line per file, or "None".>

## 3. Commits

### 3.1 By ticket / subject

#### <Ticket / subject>

| Commit | Date | Author | Change | Area |
|---|---|---|---|---|
| `<sha 8>` | <date> | <author> | <effect, 1 sentence> | 🌐 ⚙️ 🗄 📨 📦 🔐 ⏰ 💰 |

<!-- 🗄 migration · ⚙️ config · 📨 Kafka · 📦 build · 🌐 API · 🔐 authorization · ⏰ job · 💰 money.
     Several commits for the same thing (Sonar, test fixes) merge into one row. -->

### 3.2 Not counted as changes

<A short table: already in `<from>` (cherry-pick), revert pairs, duplicates, commits with no change left. Or "None".>

### 3.3 Only in `<from>`

<Commits `<to>` does not have (hotfixes not back-merged), or "None".>

## 4. API

### 4.1 Endpoints served

| Change | Method · path | Detail | Breaking |
|---|---|---|---|
| added / removed / changed | `POST /api/v1/x` | <header/param/body/return/permission: before → after> | ⚠️ <reason> / — |

### 4.2 Calls to other services (Feign)

| Change | Service · method · path | Detail | Note |
|---|---|---|---|
| changed | `svc-x` · `POST /v1/y` | <new header…> | <does the target service support it yet: not checked / checked> |

### 4.3 Request / response / message

| Class | Used by | Fields added | Fields removed / changed | Breaking |
|---|---|---|---|---|
| `CreateRequest` | `POST /…` | `serviceCode` (required) | −`channel` | ⚠️ |

<!-- Only classes exposed to the outside have breaking changes; the rest is one line "N other classes changed fields, not breaking". -->

> [!warning] Breaking for clients
> - <which client has to change what, one item per line>

## 5. Kafka

| Kind | Name | Change | What to do |
|---|---|---|---|
| topic | `topic_x` (`app.kafka.topics.x`) | new | create on the cluster before the deploy |
| group | `group_y` | new | set per environment; reads according to auto-offset-reset |
| message | `XEvent` | +field `y` | old consumers must ignore the unknown field |

## 6. Database

### 6.1 Schema by table (MongoDB: by collection, including indexes)

| Table / collection | Change | Migration |
|---|---|---|
| `orders` | +column `c1`; −column `c2`; index `ix_a` | `024` |

### 6.2 Migrations

| File | Context (Liquibase) / id (Mongock) | Summary | Risk |
|---|---|---|---|
| `024-x.xml` | `dev` / — | <1 line> | 🔴/🟡/🟢 <reason; is there a rollback> |

### 6.3 Data and seeds

| Migration | Table | Operation | Query to check before running |
|---|---|---|---|
| `024` | `orders` | DELETE with WHERE | `SELECT COUNT(*) FROM orders WHERE …;` |

<!-- INSERT/loadData (seed), UPDATE, DELETE, Java customChange. If there is none, "None". -->

### 6.4 Entity ↔ migration

<New entity columns without a migration, migrations dropping a column still mapped, enums stored in the DB removed/reordered… or "None".>

## 7. Dependencies and build

| Library | Before | After | Note |
|---|---|---|---|
| `g:a` | 1.0 | 1.1 | SNAPSHOT / platform change |

## 8. Technical notes for developers

- <at most ~8 lines: main logic changes, `Class#method`, commit; suspected defects readable in the code>

## 9. At deploy and not checked

- [ ] <create topics, add keys, run the data check queries, deploy dependent services first…>

**Not checked:** <not built, tests not run, target service not read…>
