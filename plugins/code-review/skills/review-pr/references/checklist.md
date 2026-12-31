# Review checklist (Spring Boot and front-end)

Use after running `pr_scan.py`. Check only the items the diff touches. Every conclusion must be
tied to a real file and line; when unsure, read the source file before concluding.

## Migration (Flyway / Liquibase)

- Was a migration already on the target branch modified or deleted? That is a defect, not a suggestion: changing
  the checksum breaks environments that already ran it. Fix with a new migration.
- Adding a `NOT NULL` column without a `DEFAULT`: fails if the table has data.
- Renaming a column/table or changing a type: the running code (old version) fails during a rolling deploy. It needs
  an expand phase (add the new one, write both, read the new one, drop the old one) spread over several deploys.
- `DROP`, `TRUNCATE`: confirm no code still reads it; there is a backup.
- `UPDATE` / `DELETE` without `WHERE`, or with a `WHERE` that is too broad: count the rows on a copy first.
- A migration running with code: the migration must be compatible with the old code still running alongside.
- New foreign key: order of data deletion, orphan data.
- New UNIQUE: run the duplicate check first (`SELECT col, COUNT(*) ... GROUP BY col HAVING COUNT(*) > 1`),
  on live records only if there is soft delete.

### Liquibase

- A changeset is identified by `id` + `author` + **file path**: changing an include path, renaming a
  file or editing a changeset that already ran all make the changeset run again or fail the checksum.
- The master changelog only gets includes **added**. The run order is the declaration order, not the number order:
  adding `024` after `9999` still runs correctly but easily confuses the next person.
- A new change file must be included (unless `includeAll` is used).
- `dbms:` must be consistent: a changeset creating a new constraint has `dbms: mariadb` while the changeset dropping the old constraint
  has none → on another DB, the old constraint is dropped with no new one.
- `dropTable` is safer with a precondition (the table exists and is empty, `onFail: MARK_RAN`).
- Changes that cannot be reversed automatically (`sql`, `update`, `delete`, `drop*`, `modifyDataType`) should have a `rollback`.

### Flyway

- A new version must be greater than the highest on the target branch, and not duplicated; otherwise Flyway refuses
  at startup (unless `outOfOrder` is on).

### Per DB

- **MariaDB/MySQL**: `MODIFY`/`CHANGE` and `PERSISTENT`/`STORED` generated columns rebuild the whole table (COPY); creating
  an index usually runs online but takes long and waits for a metadata lock. Large tables on production need a maintenance window.
  `ADD COLUMN` at the end of a table is usually fast (instant, MariaDB 10.3+).
- **PostgreSQL**: `CREATE INDEX CONCURRENTLY` (does not run inside a transaction; Liquibase needs
  `runInTransaction: false`); `ALTER COLUMN TYPE` locks the table and may rewrite the whole table.

## Kafka

- A **new** consumer group (or a changed `group-id`) has no offset yet: behaviour of the first run follows
  the **environment's** `auto-offset-reset` (cross-check step 4). `earliest` = read again the whole history still
  within retention, with `concurrency` threads in parallel. Settle the offset (set `latest` for it, or seek) first.
- The consumer must be idempotent; old messages with data no longer valid will fall into the DLQ.
- Topic rename: check whether an environment overrides the key (does the change in code take effect), whether the new topic
  already exists on every cluster, whether producers/consumers in other services have changed. A topic that does not exist can
  make the producer block up to `max.block.ms` per message.
- A topic name hardcoded in Java cannot be changed per environment.

## Entities and JPA mapping

- `@Column` / `@Table` / relation changes: check against the migration; a column present in the entity but not
  in the DB fails at run time (if `ddl-auto=validate`).
- `FetchType.EAGER`, a `@OneToMany` relation without `fetch = LAZY`: risk of N+1 or over-loading.
- `spring.jpa.open-in-view=true`: lazy loading outside the transaction, hides N+1.
- `ddl-auto=update|create|create-drop` outside the dev environment: the schema is changed silently, must stop.
- Soft delete with `@SQLRestriction`/`@Where`: applies to JPQL/Criteria only; every native query must
  filter `deleted_at IS NULL` itself.

## Config (application*.yml / .properties / helm values / .env)

- A new key the code reads (`@Value`, `@ConfigurationProperties`) with no value in every relevant
  environment: the app does not start. Check each environment (staging, uat, production).
- A removed key the code still reads: startup error or a silent default.
- A `${...}` placeholder with no default and no matching environment variable.
- A hardcoded secret (password, token, key): move it to an environment variable or a secret store. Report the
  key name, not the value.
- Actuator: `exposure.include=*` outside dev exposes sensitive endpoints.
- Staging pointing at a production URL/DB: stop, this is a serious defect.
- Log level `DEBUG`/`TRACE` for business packages: leaks data and is slow.

## API and compatibility

- An endpoint removed or with changed path/method: old clients fail. Whether the old one must be kept for a while.
- A required field added to a request: old clients fail.
- A response field's type or name changed: clients may break.
- DTO: is an entity returned straight from the API (exposes internal fields, lazy-load errors).
- Validation: are `@Valid` / `@Validated` still there.

## Transaction and concurrency

- `@Transactional` added/removed: check the scope, rollback, `readOnly`, internal calls (self-invocation)
  that do not go through the proxy.
- `@Async`, `@Scheduled`, listeners (Kafka, Rabbit): check running several instances at once (needs
  a distributed lock or idempotency).
- Outgoing HTTP calls without a timeout (`RestTemplate()`, `WebClient.create()`), without controlled retry.

## Security

- New `permitAll()` or `csrf().disable()`: is it intended.
- Do logs print tokens, passwords, personal data.
- Permission checks at the service layer, not only in the controller.
- String-concatenated SQL (native query with parameters glued in): injection risk.

## Performance

- Loops calling a repository (N+1); `findAll()` without paging.
- Queries without an indexed condition on a large table.
- Loading the whole result into memory when only a count or a stream is needed.

## Front-end (React/Next.js, Vue/Nuxt, Angular, Svelte)

- **Security**: raw HTML (`dangerouslySetInnerHTML`, `v-html`, `innerHTML`, `{@html}`) only with sanitised
  data; URLs from data in `href`/`src` (`javascript:`); no tokens in `localStorage`/`sessionStorage`;
  `NEXT_PUBLIC_*`/`VITE_*`/`REACT_APP_*` variables carry no secrets (baked into the bundle); `target=_blank` has
  `rel="noopener noreferrer"`.
- **Permissions**: new pages/routes have a guard (middleware, `canActivate`, `beforeEach`, protected layout); if a guard is removed,
  which page is exposed; hiding a button is no substitute for a permission check in the backend.
- **API contract**: paths, methods, payloads, field names match the running backend; new error codes are handled; paging.
- **State and effects**: `useEffect`/`watch` dependencies complete and correct; stale closures; state updated after
  unmount; several requests returning out of order; a form submitted twice; loading/error state.
- **Displayed data**: amounts, date and time, time zones, rounding; number/date parsing that loses values; new i18n keys present
  in every language.
- **Build and configuration**: new environment variables are in `.env.*`/Helm/pipeline; a changed public variable needs
  a rebuild; `next.config`/`vite.config`/middleware changes; major dependency bumps; lockfile changed while `package.json` is not.
- **Performance**: whole list re-rendered, missing `key`, API calls in a loop, large bundle from importing a whole library.

## Levels

- **Must fix (🔴)**: old migration changed; existing include path changed; data loss possible;
  app does not start; secret exposed (front-end public variables too); XSS; a page loses login protection; staging points at production; API breaks running clients with no plan;
  a new consumer reads the whole topic history again; merge conflict.
- **Should improve (🟡)**: performance, unclear transaction, missing timeout, missing validation.
- **Minor suggestions (🟢)**: naming, comments, magic numbers, overly long methods.
