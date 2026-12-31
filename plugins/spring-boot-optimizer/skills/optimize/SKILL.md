---
name: optimize
description: >
  Review and optimize Java / Spring Boot code: Sonar self-check (S3776, S1192, S125, S1128),
  money and transaction safety (BigDecimal, idempotency, @Transactional boundaries),
  data access and performance (N+1, paging, batching, thread pools, timeouts), error
  handling, logging/PII, hexagonal structure, and test quality. Use when the user asks to
  optimize, refactor, review, clean up or harden Spring Boot code, or says "optimize the code",
  "review this java code", "check over the service", "fix the sonar issues", "tune performance".
argument-hint: "[file|folder] [focus: perf|money|sonar|tests]"
---

# Optimize Spring Boot code

Goal: make the code **correct first, fast second, readable last**, following the way of writing fixed in
`references/style.md`. Small changes, with tests, no change of business behaviour unless the user asks for it.

## Input

Arguments when called with `/spring-boot-optimizer:optimize`: `$ARGUMENTS`

- A file/folder path → the scope. None → the files changed on the current branch.
- A focus word (`perf`, `money`, `sonar`, `tests`) → check that part first, but still report every other `critical` finding in the scope.
- Called by Claude on its own (no arguments) → take the scope from the user's request.

## Scope

1. Determine the scope before reading code:
   - the user points at a file/folder → that scope only;
   - nothing pointed at → the files changed against the base branch: `git diff --name-only $(git merge-base HEAD origin/HEAD 2>/dev/null || echo HEAD~1)` plus `git status --porcelain`;
   - "the whole service" → work package by package, `application/` and `adapter/out/` first.
2. Read `pom.xml` / `build.gradle`: the versions of Java and Spring Boot, the libraries (Lombok, MapStruct,
   Resilience4j, ShedLock, Liquibase/Flyway, Kafka, Redis, WebClient/Feign). Do not propose anything the
   project does not have without asking.

## Process

1. **Scan mechanically** with the script shipped with this skill (folder `scripts/` next to the SKILL.md file):

   ```bash
   python3 <skill folder>/scripts/java_scan.py <file or folder...>
   ```

   The output is in the form `path:line: [rule] severity: message`. `error` = a hard rule is violated, it must be fixed.
   `warn` = needs a look in context. The script is a heuristic: it does not replace reading the code.
2. **Read the code against the checklist**, in order of priority (open a reference file only when needed):
   1. Money, transactions, idempotency, security → `references/finance-rules.md`
   2. Data access, performance, outbound calls, Kafka, jobs → `references/performance.md`
   3. Sonar → `references/sonar.md`
   4. Structure and way of writing → `references/style.md`
   5. Tests → `references/testing.md`
3. **List the findings** before fixing: each item has `file:line`, a severity
   (`critical` wrong money/data loss/security · `major` a certain bug or a clear performance problem ·
   `minor` style/Sonar), the problem, the fix. For big work (changing the schema, adding a unique constraint,
   changing an API contract, adding a library) **ask the user first**, do not do it on your own.
4. **Fix** in small groups. Every change of behaviour needs a test that proves it (red before the fix if it
   is a bug). Do not mix a big refactor with a bug fix in one step.
5. **Verify**:
   - build and test the modules you touched: `./mvnw -q -pl <module> -am test` or `mvn -q test`
     (Gradle: `./gradlew test`);
   - run `java_scan.py` again on the files you changed: no `error` left;
   - the Sonar self-check in `references/sonar.md` is mandatory (above all the S125 grep command).
6. **Report** briefly: files touched, findings by severity, what was fixed, what is left and why
   (needs the user's decision, out of scope, high risk), build/test results.

## Principles

- Do not change business behaviour, an API contract or a DB schema without asking.
- Do not loosen an assert or `@Disabled` a test to let it pass.
- Do not add a new dependency without asking.
- No blind "optimizing": a performance change must point at a cause (N+1, a loop calling the DB,
  sequential calls that could run in parallel, a missing index, a missing timeout...), no guessing.
- Comments explain **why**, in plain prose, with no code tokens and no `;` at the end of a
  `//` line (S125). Long technical notes go in Javadoc.
