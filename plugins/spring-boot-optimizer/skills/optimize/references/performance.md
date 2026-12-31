# Data access and performance

Fix only when you can point at the cause. Record "before/after" (number of queries, number of calls, complexity) in the report.

## JPA / SQL
- **N+1**: a `@OneToMany`/`@ManyToOne` relation walked in a loop → `JOIN FETCH`, `@EntityGraph`, or `@BatchSize`/`hibernate.default_batch_fetch_size`. No `FetchType.EAGER` on a collection.
- **Never load a whole table**: `findAll()` without `Pageable`, `findAll().stream().filter(...)` → a query with conditions, `Page`/`Slice`, or a bounded stream.
- **Projection** when only a few columns are needed: an interface/record projection or JPQL `select new ...`; fetch only the id when only the id is needed.
- **Bulk writes**: `save()` in a loop → `saveAll` + `hibernate.jdbc.batch_size` (+ `order_inserts/order_updates`), or a bulk update/insert (`@Modifying` JPQL/native). Remember a bulk update bypasses the persistence context.
- **Upsert** natively (`ON CONFLICT` / `MERGE`) instead of read-then-write when there is a race.
- **Index**: every frequent filter/sort condition has an index; add it with a new Liquibase/Flyway changeset.
- `@Transactional(readOnly = true)` for queries (skips dirty checking, can route to a replica).
- `count` only when the total is needed; use `Slice` when only "is there a next page" is needed.
- Do not open a long transaction around a network call.

## Calling other services
- Sequential calls to independent sources → run them in parallel with `CompletableFuture` on a **named executor**, with configured core/max/queue, an explicit `RejectedExecutionHandler` (`CallerRunsPolicy`), a `TaskDecorator` that copies the MDC/security context. Do not use `ForkJoinPool.commonPool()` for I/O.
- Submit tasks only from the request thread, never nest futures that wait for each other on the same pool (deadlock).
- Every call: a timeout (connect + read), a circuit breaker, a deliberate fallback (a "best-effort" port that returns empty must be clearly written down as best-effort).
- `WebClient.block()` must have a `Duration`; in servlet code consider gathering several calls and blocking once.
- Paging through an external API: page size + a maximum number of pages (stops an endless loop), log when the ceiling is hit.

## Kafka
- Batch listener: process record by record, a failed record → limited retries then a **DLQ** (`DefaultErrorHandler` + `DeadLetterPublishingRecoverer`), do not swallow it and ack the whole batch.
- The consumer is idempotent (see finance-rules §2).
- No slow I/O inside the consumer's DB transaction.

## Cache
- A cache has a TTL and a size limit; keys carry a version/namespace; invalidate on write.
- Do not cache per-user data in a shared cache unless the user is in the key.

## Job / batch
- `@Scheduled` + ShedLock; a job pages by key (keyset), no large `OFFSET`.
- Checkpoint per record so a rerun is safe.

## Memory and CPU
- Do not load a large list into memory to filter/sort if the DB can do it.
- `String` concatenation in a loop → `StringBuilder`; a regex used many times → `static final Pattern`.
- Heavy objects (ObjectMapper, client, formatter) are beans/constants, not created per request. `DateTimeFormatter` is thread-safe, `SimpleDateFormat` is not.
