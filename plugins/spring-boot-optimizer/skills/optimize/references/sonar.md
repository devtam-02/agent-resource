# Sonar self-check

Run it **before reporting completion**, only on the files changed or created in the task (do not scan the whole repo).
If there is a violation, fix it before finishing. Report: files reviewed, rules violated, how they were fixed, or "no violation".

## java:S3776 — Cognitive Complexity > 15

- Adds to the score: `if`, `else if`, `else`, `for`, `while`, `do`, `catch`, `?:`, `switch`; each nesting level adds a penalty; mixed `&&`/`||` chains; labelled `break`/`continue`; recursion.
- Fix: extract method, guard clause / early return, merge duplicate conditions, a map or polymorphism instead of a long `switch`, split nested loops.

## java:S1192 — Duplicated string literal

- A literal of ≥ 5 characters repeated ≥ 3 times in one file (annotation values are ignored).
- Fix: a `private static final String` with a meaningful name, replacing every use.

## java:S125 — Commented-out code

- There is no threshold: 1 line is already a violation. **Delete** dead code (git has it).
- **Mandatory to run**, not to be replaced by "reread it and it looks fine":

  ```bash
  grep -nE '^\s*//.*;\s*$' <the changed .java files>
  ```

  Any line found → fix it. Measured on one repo: a `//` ending in `;` was flagged 100% of the time, a `;` in the
  middle of a line and in Javadoc was not. The real risk is a `//` that ends in `;`.
- `;` is a valid punctuation mark in Vietnamese and where it lands at the end of a line is random when the text
  wraps. **Do not use `;` to separate sentences in a `//` comment**, use a full stop or a comma.
- Sonar judges by **syntax**, not by meaning. An explanatory comment is still flagged if it has:
  a call `name(...)`, `{...}`/`(...)` around code tokens, a path `{id}`, `PUT /x/{id}`, a raw
  `snake_case`/`camelCase` identifier (column or field name), a hyphenated compound (`sub-link` reads as a
  subtraction), the operators `=`, `+`, `->`, an annotation `@...`.
- A multi-line `//` block: plain prose, zero code tokens, no `;`. If a technical name must be mentioned → Javadoc `/** ... */`.

## java:S1128 — Unused import

- Every unused import (Mockito/AssertJ/JUnit `import static` in tests included), duplicate
  imports, imports from the same package, `java.lang.*` imports.
- Fix: **delete** the import line. Never replace it with a wildcard `*`.
- `java_scan.py` reports unused, duplicate, `java.lang` and wildcard imports.

## Beyond these

Fix these too when you see them and name them in the report: `S1186` empty method, `S106` `System.out`, unused
variable, `S2589` condition always true/false, `S1452` wildcard generic returned, `S2142` swallowed
`InterruptedException` (must `Thread.currentThread().interrupt()`), `S2095` resource not closed.
When you are not sure a threshold is exceeded, **count** before concluding.
