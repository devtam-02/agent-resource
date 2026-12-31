# Money, transactions, security (financial systems)

Principle: **money must never be wrong — correct first, fast second.** A violation here is `critical`.

## 1. Currency and arithmetic
- No `double`/`float` for money, exchange rates, interest rates, fees or percentages: use `BigDecimal` (DB `DECIMAL`/`NUMERIC`).
- Create from a string: `new BigDecimal("0.10")`, not `new BigDecimal(0.1)`.
- Compare with `compareTo`, never `equals` (`0.10` and `0.1` are not equal for `equals`). Tests use `isEqualByComparingTo`.
- Every division or multiplication by a rate declares a scale and a `RoundingMode` (`HALF_UP`/`HALF_EVEN` as the business requires). Never leave the default.
- Money always carries its currency; never add or subtract different currencies without an explicit conversion first.
- Do not trust an amount or a balance sent by the client; recompute it from server data.

## 2. Idempotency
- An API that writes a transaction takes an idempotency key + a **unique constraint in the DB**; a repeated key returns the first result.
- **Never rely on check-then-act alone** (`existsBy...` then `save`): race condition. Use a unique constraint + catch `DataIntegrityViolationException`, or insert first.
- A message consumer must be idempotent (at-least-once): dedupe by message id + a processed table with a unique constraint.
- Retry idempotent operations only. A timeout with a payment partner → `PENDING/UNKNOWN` + a reconciliation job, do not guess the result.

## 3. Transaction
- Keep `@Transactional` as tight as possible: **no external API call, message send or slow I/O inside a DB transaction**.
- Self-invocation and `private` methods do not go through the proxy → the annotation has no effect.
- Read-only queries: `@Transactional(readOnly = true)`.
- Race-safe balance updates: `@Version`, `SELECT ... FOR UPDATE`, or `UPDATE ... SET balance = balance - :x WHERE balance >= :x`. No read-modify-write without a lock.
- The ledger is append-only; correct an error with a reversing entry.
- Several services: outbox / saga. No "manual rollback" with a try-catch that calls an API.
- A transaction status is an explicit state machine, never set freely through a setter.

## 4. Validation
- Bean Validation on request DTOs (`@Valid`, `@NotNull`, `@Positive`, `@Digits`); business rules in the service.
- Amount: > 0, the right scale for the currency, within the limit.
- Never bind a JPA entity directly from the request (mass assignment).
- Whitelist: parse status/type from the client into an **enum**, do not compare strings.

## 5. Security
- Check permission on **the resource itself** (ownership, against IDOR), not only the role.
- `@PreAuthorize` for sensitive operations; role mapping centralised in one place.
- No secrets in code or committed config files: use env/vault placeholders `${...}`.
- Parameterized queries only; a dynamic `ORDER BY` must be whitelisted.
- Card / identity document data: encrypt or tokenize; never store the CVV.

## 6. Logging and audit
- Append-only audit for money and admin operations: who, did what, on what, when (UTC), from where, before/after.
- Never log PII/secrets in raw form (phone numbers, card numbers, tokens, OTPs, passwords, message content): mask `****1234` or drop it. Check every log that dumps an object.
- Correlation/trace id through MDC, carried across service calls and messages (thread pools included: a `TaskDecorator` copies the MDC).
- Log an error with the exception as the last argument (`log.error("...", id, ex)`), not only `ex.getMessage()`.
- No `System.out`.

## 7. Time and data
- Store UTC, use `Instant`/`OffsetDateTime` in code; no `Date`/`Calendar` in new code. Get the time through an injectable `Clock` so it can be tested.
- A business time zone is a named constant (`ZoneId`), the cut-off is its own service with tests.
- Soft-delete financial data. Schema changes only through Liquibase/Flyway; a merged script is immutable.

## 8. API and errors
- One error format: a business error code (central catalog) + message + traceId. Never return a stack trace.
- HTTP status with its real meaning (400, 401/403, 404, 409, 422, 500). **Never 200 with `success: false`.**
- Central error handling in `@RestControllerAdvice`. **Never swallow an exception** (a catch that only logs and carries on, an empty catch). `catch (Exception)` only at the boundary (handler, consumer, job) and it must act: change the status, rethrow, push to a DLQ.
- A new field is optional; a breaking change → a new version.

## 9. Partners
- Every outbound call has a timeout + a circuit breaker (Resilience4j); `RestTemplate`/`WebClient` must have timeouts configured.
- Keep the masked raw request/response for reconciliation.
- Callbacks: verify the signature + protect against replay (timestamp + nonce).
- There is a reconciliation job for every money flow through a partner.

## 10. Concurrency and jobs
- A `@Scheduled` job running on several instances must have a distributed lock (ShedLock).
- A batch is resumable + idempotent (checkpoint per record).
- Singleton beans are stateless, no shared mutable state.

## 11. Mandatory tests
- Money logic: the boundaries 0, negative, max, odd scale, currencies without a fraction (VND, JPY).
- At least one concurrent test for the balance flow (no overdraft, no double-spend).
- State machine: an invalid transition is blocked.
- Integration tests with a real DB (Testcontainers) for locks/constraints, not only H2.
