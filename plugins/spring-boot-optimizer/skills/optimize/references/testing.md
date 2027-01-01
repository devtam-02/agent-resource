# Tests

## Every test must be able to go red
Name a concrete change in the code that would turn the test red. Cannot name one → the test is redundant or its oracle is broken.

Forbidden:
1. Weak oracle: only "not null", "exists", `contains` of a short fragment, or comparing two values both produced by the code under test. Check concrete values.
2. Loose mocks: `any()` where the exact argument matters; a stub throws and the test only checks "nothing broke". `verify` the exact number of calls and the exact arguments (`ArgumentCaptor` + `isEqualTo`).
3. A test name that promises more than the test body.
4. Concurrency: a test that is green when run sequentially is broken. Force the interleaving with `CountDownLatch`/`CyclicBarrier`.
5. Time: `sleep`, the real clock. Use a fake `Clock`, wait on a condition (Awaitility).
6. "Not leaked / not written": list all the sensitive fields, capture logs at the lowest level, with a positive control.
7. A harness that hides errors: a helper that swallows errors, a silent fallback.
8. Shared data: hard-coded ids, data duplicated between test classes. Each test creates and cleans up its own.

## Quantity and layer
- One test per behaviour, at the lowest layer where it can be observed. Integration tests only for what a lower layer cannot see: wiring, transactions, locks, constraints (Testcontainers, not H2).
- Similar cases → `@ParameterizedTest`.

## Preferred way of writing
- Plain unit tests, no Spring context: mock with `mock(...)` as fields, create the class under test with `new`.
- `snake_case` test names that describe behaviour (`rejects_amount_with_wrong_scale`), optionally with an English `@DisplayName` in the form "condition → result".
- AssertJ; `isEqualByComparingTo` for `BigDecimal`.
- Shared sample data goes in a `*Fixtures` class.

## Changing existing tests
- Do not loosen an assert or `@Disabled` to make a test pass. If an assert changes, write the reason in the report.
