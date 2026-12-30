# TDD in Java / Spring Boot

The cycle of [SKILL.md](SKILL.md) with JUnit 5, AssertJ and Maven or Gradle. The rules are the same; this file
only shows what they look like in a Spring Boot service. The classes are made up.

## Running one test, then the suite

| | Maven | Gradle |
|---|---|---|
| One test method | `mvn -q test -Dtest='TransferServiceTest#rejectsAmountOfZero'` | `./gradlew test --tests 'TransferServiceTest.rejectsAmountOfZero'` |
| One class | `mvn -q test -Dtest=TransferServiceTest` | `./gradlew test --tests TransferServiceTest` |
| One module of several | add `-pl <module> -am` | `./gradlew :<module>:test` |
| The suite (Verify GREEN) | `mvn test` | `./gradlew test` |

Read the summary line (`Tests run: 12, Failures: 0, Errors: 0, Skipped: 0`), not only `BUILD SUCCESS`: a filter
that matches nothing also builds successfully. `Tests run: 0` means your test did not run.

## RED: a compile error is not a failing test

In Java a test for a method that does not exist yet does not fail, it does not compile. That is an error, not
RED: it tells you nothing about the assertion. Add the smallest signature that compiles (the method returning
`null`, or throwing `UnsupportedOperationException`), run, and watch the **assertion** fail. Then write the code.

<Good>
```java
class TransferServiceTest {

    private final InMemoryAccounts accounts = new InMemoryAccounts();
    private final TransferService service = new TransferService(accounts);

    @Test
    void rejectsAmountOfZero() {
        accounts.open("A", new BigDecimal("100.00"));
        accounts.open("B", BigDecimal.ZERO);

        assertThatThrownBy(() -> service.transfer("A", "B", BigDecimal.ZERO))
                .isInstanceOf(InvalidAmountException.class);

        assertThat(accounts.balanceOf("A")).isEqualByComparingTo("100.00");
    }
}
```
One behaviour, a name that says it, real objects, and it checks that nothing moved
</Good>

<Bad>
```java
@ExtendWith(MockitoExtension.class)
class TransferServiceTest {

    @Mock AccountRepository repository;
    @InjectMocks TransferService service;

    @Test
    void testTransfer() {
        when(repository.findById("A")).thenReturn(Optional.of(new Account("A", BigDecimal.TEN)));
        when(repository.findById("B")).thenReturn(Optional.of(new Account("B", BigDecimal.ZERO)));

        service.transfer("A", "B", BigDecimal.ONE);

        verify(repository, times(2)).save(any());
    }
}
```
Vague name; it proves that `save` was called twice, not that the money arrived
</Bad>

Verify RED:

```text
$ mvn -q test -Dtest='TransferServiceTest#rejectsAmountOfZero'
Expecting code to raise a throwable.
Tests run: 1, Failures: 1, Errors: 0, Skipped: 0
```

## GREEN: only what the test asks

<Good>
```java
public void transfer(String from, String to, BigDecimal amount) {
    if (amount.signum() <= 0) {
        throw new InvalidAmountException(amount);
    }
    accounts.withdraw(from, amount);
    accounts.deposit(to, amount);
}
```
</Good>

<Bad>
```java
public TransferResult transfer(TransferRequest request, TransferOptions options, RetryPolicy retry) {
    // limits, currencies, retries, audit events... none of them asked for by a test
}
```
</Bad>

Then run the suite, not only your class.

## Which kind of test

Start with the smallest one that can fail for the reason you care about.

| What you are proving | Test | Starts |
|---|---|---|
| A rule in a service or a domain class | plain JUnit, objects built with `new` | nothing |
| Request mapping, validation, status codes, JSON shape | `@WebMvcTest(TheController.class)` + `MockMvc`, the service as `@MockitoBean` (`@MockBean` before Spring Boot 3.4) | the web layer only |
| A query, a mapping, a constraint | `@DataJpaTest` | JPA and a database |
| The wiring itself: configuration, a filter chain, a transaction that spans beans | `@SpringBootTest` | the whole context |

- A plain test that needs ten mocks says the class has too many collaborators: listen to it (see "When Stuck").
- `@Transactional` on a test rolls back at the end, so it can hide a bug that only shows at commit (a missing
  flush, a lazy load outside the transaction, a constraint checked at commit). When the commit is what you test,
  let the test commit and clean up after it.
- A test that starts a container, a database or a broker (Testcontainers, an embedded server on a fixed port) is
  slow and touches the machine: say so and ask your human partner before running it for the first time. Never
  point a test at a shared database.
- Money: `BigDecimal` built from a string, compared with `isEqualByComparingTo` (`equals` counts `2.0` and
  `2.00` as different).
- Time: inject a `Clock`; a test that reads the real time fails on some other day.

## Example: bug fix

**Bug:** `GET /accounts/{id}` answers 500 for an unknown account.

**RED**
```java
@WebMvcTest(AccountController.class)
class AccountControllerTest {

    @Autowired MockMvc mvc;
    @MockitoBean AccountService service;

    @Test
    void unknownAccountIsNotFound() throws Exception {
        when(service.find("nope")).thenThrow(new AccountNotFoundException("nope"));

        mvc.perform(get("/accounts/nope"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("ACCOUNT_NOT_FOUND"));
    }
}
```

The mock is at the boundary of the slice; what is asserted is the real behaviour of the web layer (the status and
the body), not the mock.

**Verify RED**
```text
$ mvn -q test -Dtest=AccountControllerTest
Status expected:<404> but was:<500>
```

**GREEN**
```java
@RestControllerAdvice
class ApiErrors {

    @ExceptionHandler(AccountNotFoundException.class)
    ResponseEntity<ApiError> notFound(AccountNotFoundException e) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(new ApiError("ACCOUNT_NOT_FOUND"));
    }
}
```

**Verify GREEN:** the test passes, then `mvn test` for the suite.

**REFACTOR:** only when a second error needs the same shape.
