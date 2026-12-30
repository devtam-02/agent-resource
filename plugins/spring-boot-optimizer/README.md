# spring-boot-optimizer

Claude Code plugin to optimize Java / Spring Boot services (skills only, no legacy `commands/`), tuned for
financial back ends (money, idempotency, transactions) and a SonarQube quality gate.

| Component | What it does |
|---|---|
| skill `optimize` — `/spring-boot-optimizer:optimize [path] [focus]` | Scan → findings by severity → small fixes with tests → build + Sonar self-check → report. Without a path: the branch's changed files. Focus: `perf`, `money`, `sonar`, `tests`. Claude also loads it on its own for Spring Boot optimisation requests. References: `finance-rules.md`, `performance.md`, `sonar.md`, `style.md`, `testing.md`. |
| hook (PostToolUse on Edit/Write) | After Claude edits a `.java` file, runs `java_scan.py` on it and feeds errors back (S125 `//…;`, unused/wildcard imports, `System.out`, money as `double`, `new BigDecimal(0.1)`, empty catch, `@Transactional` on private methods, ...). Silence with `SPRING_BOOT_OPTIMIZER_HOOK=off` in `~/.dev-cli/.env` (or the environment). |

Reviewing a change (a pull request, a branch, a commit range) is the job of the
[`code-review`](../code-review/) plugin: skill `review-pr`, agent `code-reviewer`. It also checks the change
against its plan and lists what it could not assess. The skill `review` and the agent `spring-boot-reviewer` this
plugin had until 0.2.1 were removed in 0.3.0 after a side-by-side run on a real change: `code-reviewer` missed
nothing of medium severity or higher, and the two overlapped on the rest.

The scanner also works on its own:

```bash
python3 skills/optimize/scripts/java_scan.py src/            # human-readable, exit 1 on findings
python3 skills/optimize/scripts/java_scan.py --json src/     # JSON
```

It is a set of line-based heuristics (Python 3 standard library only): fast and cheap, not a
replacement for SonarQube or for reading the code. Secrets found in config files are reported
by key only; values are never printed.

Requirements: Python 3 on `PATH` (for the hook and the scanner).
