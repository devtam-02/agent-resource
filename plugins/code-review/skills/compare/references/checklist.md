# Risk checklist for merging the source branch → the target branch

Read at Step 4, once `compare.json` exists. The **Flag** column is the `kind` the script attached: it is only a place to look, read
the code before grading. The level is the default for a release branch; lower or raise it by context and write the reason.

🔴 blocks merge/deploy until handled · 🟡 do or confirm before the deploy · 🟢 harmless · ⚪ noted

Every assessment is based on the **real change when merging** (`diff_from` → `diff_to`): cherry-picked commits
are no longer in it, hotfixes that exist only on the target are still kept.

## 1. Kafka

Look for: topic names (config, constants, `@KafkaListener(topics=…)`, `NewTopic`/`TopicBuilder`), `group-id`/
`groupId`, `auto-offset-reset`, message/schema classes (`.avsc`, `.proto`, event DTOs), partition, key.

| Change | Flag | Level | Why / what to do |
|---|---|---|---|
| New topic | `kafka-topic-added`, `kafka-topic-declared` | 🟡 | uat/prod clusters usually have auto-create off: create the topic (partitions, retention, ACL) before the deploy. |
| Topic renamed | `kafka-topic-changed`, `topic-hardcoded` | 🔴 | Old messages remain on the old topic; other services may still use the old name; the override value on the environment must match. |
| Listener or topic key removed | `kafka-listener-removed`, `config-key-removed` | 🔴 | Other services still send/read: check who depends on it. |
| New or changed group | `kafka-group-changed`, `kafka-replay-risk` | 🔴 if the environment sets `earliest`; 🟡 if `latest` | earliest reads the whole history within retention again; latest skips messages during the switch. Settle the offset before the deploy. |
| Message structure changed | `message-field-removed`, `message-field-changed`, `message-schema-changed` | 🔴 if a field is removed or its type changed; 🟢 if only optional fields are added | Producer and consumer deployed at different times will fail to deserialize. |
| New consumer | `kafka-listener` | 🟡 | ACL, topic exists, old backlog, idempotent, several instances. |
| Concurrency, partition, key | `kafka-concurrency` | 🟡 | Changing the key/partitions changes the processing order per key. |

## 2. Database migration

Read the content, not only the file name. The DB comes from `range.dialect`.

| Change | Flag | Level | Why / what to do |
|---|---|---|---|
| A migration already on the target modified/deleted, an include path changed | `migration-existing-changed`, `lb-include-changed` | 🔴 | The checksum changes: an environment that ran the old one stops at startup, or the modification has no effect. |
| Flyway duplicate version or lower than the highest on the target | `flyway-duplicate-version`, `flyway-out-of-order` | 🔴 / 🟡 | Flyway refuses unless `outOfOrder` is on. |
| A migration only on the target | `target_only_migrations` | 🟡 | Must be back-merged into the source; Flyway: if the source already has a higher version it becomes out-of-order on staging. |
| DROP, TRUNCATE, RENAME, type change, NOT NULL without default | `sql-drop`, `sql-truncate`, `sql-rename`, `sql-type-change`, `sql-add-not-null`, `lb-drop`, `lb-rename`, `lb-type-change`, `lb-add-not-null` | 🔴 (🟡 if there is a precondition or the table is empty) | Data loss or breaks on uat data; the old code still runs during a rolling deploy. Backup and a rollback plan. |
| UNIQUE/NOT NULL on a column with data, PERSISTENT generated column, index on a large table | `sql-unique`, `lb-unique`, `sql-not-null`, `lb-not-null`, `sql-generated-column`, `sql-index-lock`, `lb-index` | 🟡 | SQL to check duplicates/NULLs before running; maintenance window. |
| Data fix, backfill | `lb-update`, `lb-delete`, `sql-update-no-where`, `sql-delete-no-where`, `lb-load-data` | 🟡 | Run time, idempotent or not, the WHERE condition. |
| A new file not included | `lb-not-included` | 🟡 | Does not run. |
| Code needs a new column whose migration is not brought over, or the reverse | `partial_tickets`, `jpa-mapping` | 🔴 | Usually caused by an incomplete cherry-pick: cross-check the entity with the migration of the same ticket. |

## 3. Config and environment variables

The target branch runs on uat (then production): the key must be in that environment's config repo (the
`env_overrides.py` table, Step 3). Do not print secret values.

| Change | Flag | Level | Why / what to do |
|---|---|---|---|
| New required key (no default) | `config-required-key` | 🔴 if the target environment does not have it | The app does not start. Add it to the config repo (secrets too) before the deploy. |
| New key with a default | `config_changes` "added" | 🟢 | Does the default suit uat/prod (URL, flag, timeout). |
| Key renamed, default changed | `config_changes` "changed"/"removed" | 🟡 | An environment overriding under the old name is silently ignored; if a key changes and every environment overrides it, the change has no effect. |
| Key removed | `config-key-removed` | 🟡 | Does code still read it. |
| URL/host/port, timeout, pool | `config-timeout`, `config-staging-value` | 🟡 | Pointing at the wrong environment; staging/dev/localhost values slipping into a shared file. |
| A file of the target environment | `config-target-env-file` | 🟡 | Takes effect on uat/prod at once. |
| A file of staging only | `config-source-env-file` | ⚪ | Does not run on the target; check that the matching change for the target was not forgotten. |
| ddl-auto, actuator `*`, hardcoded secret, profile | `ddl-auto`, `actuator-exposed`, `config-secret-value`, `config-profile` | 🔴 / 🟡 | See the flag's detail. |
| New feature flag | read the diff | 🟢 | Default state and value on uat. |

## 4. Dependencies and build

| Change | Flag | Level | Why / what to do |
|---|---|---|---|
| Spring Boot, Java, Kotlin changed | `version-changed` (medium) | 🟡–🔴 | Build and run all tests again; read the upgrade notes. |
| `-SNAPSHOT` on a release branch | `dependency-snapshot` | 🟡 | The build is not reproducible; fix a release version before production. |
| Other library version changes, libraries added/removed | `version-changed` (info), `dependency-changed` | 🟢–🟡 | Major upgrade, version conflicts. |

## 5. CI/CD and infrastructure

Dockerfile, Helm/k8s, pipeline (`categories.deploy`, `config-target-env-file`): base image, resources,
replicas, ingress, cron jobs, permissions. 🟡–🔴 because it affects the whole deploy, not one feature only.

## 6. API contract

`api-mapping`, `api-mapping-removed`, request/response DTOs, Feign clients: removing/renaming an endpoint or
field, changing a type, changing a status code, adding a required field to a request is breaking (🔴 if there are other clients).
Adding an endpoint or an optional field: 🟢. State which clients were checked and which were not.

## 7. Conflicts and commit order

- `range.merge.status = conflict`: the `conflicts` table (file + the commits of both sides). Both sides with the same content
  (an old cherry-pick) is easy to resolve; different content needs someone who understands the business. 🔴 until someone takes on resolving it.
- `target_only` with `back_merge_effect = true`: a hotfix only on the target, must be back-merged into the source (🟡), or
  the next merge easily overwrites or loses it. `false`: the content is already in the source, only note it.
- `maybe_on_target`: same title, different content → confirm which version is right.
- `partial_tickets`: a ticket partly brought over → 🔴 if the missing part is a migration/config that the part brought over needs.
- `reverted`: a commit and its revert in the same batch, net effect zero, write one line. The flag
  `revert-older-change`: reverts an older change, will remove something running on the target.

## 8. Sensitive business areas (`areas`)

`money/price`, `authorization`, `scheduled job`, `outbound messages` (email, SMS, OTP, notifications), `data deletion`:
put the commit under "Needs confirmation" when it is not clear it has been accepted on staging.
