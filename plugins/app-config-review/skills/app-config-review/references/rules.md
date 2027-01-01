# Rules of config_review.py

The configuration of the reviewed environment is read from the config repositories; the code is read from the matching branch (or the working tree).

Level: `error` = fix before deploying; `warn` = look at it; `info` = for reference.
Every rule is a heuristic on the key name and the value. Read the real file before concluding.

## Blocking start-up and the 3 parts of the result

Every finding also has `startup`: `yes` = the app cannot start, `maybe` = it may not (depends on the deployment
or on whether the key is read), empty = the app still comes up. The results are sorted `yes` → `maybe` → the rest, and
gathered into `sections` of `--json`:

| Part | Holds | Columns |
|---|---|---|
| `missing` — missing config | `missing-required`, `env-var-required`, `key-missing`, `file-missing` | `key`, `startup`, `cause`, `state`, `used` |
| `wrong` — wrong or suspect config | every other rule in `RULE_META` | as above |
| `actions` — what to do | grouped by the way to fix | `priority` (1 before deploy, 2 soon, 3 later), `action`, `keys` |

Rules that are not in `RULE_META` (`code-default-used`, `code-repo-value-used`, `possibly-unused`,
`unused-not-checked`, `profile-file-also-sets`, `key-extra`, `value-differs`, `file-only-here`) are
outside the three tables, printed under Notes: they are not things that have to be fixed.

`startup: yes` is the default for `missing-required`, `type-mismatch`, `unresolved-placeholder` (only when that
key is read by the code; otherwise `maybe`); `maybe` for `env-var-required` and `parse`. **`yes` is a heavy
conclusion: open the code to confirm it before reporting.**

## On the environment's configuration

| Rule | Level | Reported when | Common false positives |
|---|---|---|---|
| `plain-secret` | error | The key has `password`, `secret`, `token`, `private-key`, `api-key`, `credential`, `salt`... and the value is a real string, not `${...}`, `ENC(...)`, `{cipher}`, `vault:`, `file:`/`classpath:` | A key containing `token`/`key` that is ordinary configuration (partly excluded: `*-ttl`, `public-key`, `*-url`...). Numbers and `true/false` are skipped |
| `credential-in-url` | error | `scheme://user:pass@host` in the value | Rare; a DSN with user:pass should still be split into keys |
| `secret-shared` | error | The same secret value on staging and on UAT/production | A shared sample value such as `changeme` (already skipped) |
| `points-at-production` | error | (with `--compare production`) An internal address (private IP, host without a public domain) identical to the production value: a test environment wrongly calls production | An internal service shared on purpose (one common registry) |
| `same-endpoint` | warn | The endpoint is the same as UAT, or a public endpoint is the same as production | A third-party service with a single URL: usually acceptable |
| `other-env-marker` | error/warn | An endpoint value mentions another environment's name: `prod` in staging/uat, or `staging`/`uat`/`dev` in production is an error; the rest are warn (staging next to a `dev` system is skipped) | A host name that contains that word for another reason |
| `ddl-auto` | error | `hibernate.ddl-auto` is `update`/`create`/`create-drop` | — |
| `actuator-exposure`, `actuator-env` | error | Every actuator endpoint open, or `env`/`heapdump`/`threaddump`/`configprops` | Staging opens them on purpose for debugging: record it but say so |
| `auth-disabled` | error | key `*.auth.enabled`, `*.security.enabled`... is `false` | A switch of another feature (for example auth of an internal Kafka): read the context |
| `ssl-verify-off` | error | The key has `ssl/tls/cert/hostname` + `verify/validate/check` = `false`, or `trust-all`/`insecure`/`allow-insecure` = `true` | — |
| `h2-console` | error | `spring.h2.console.enabled=true` | A service that really uses H2 for tests |
| `show-sql`, `debug-flag`, `root-log-level` | warn | SQL printing, `debug=true`, root log DEBUG/TRACE | The log may hold PII/money data |
| `swagger` | warn | API docs enabled | Normal on staging; compare with UAT/production |
| `cors-any` | warn | `allowed-origins=*` | — |
| `localhost` | warn | An endpoint points at `localhost`/`127.0.0.1` | A sidecar that really runs in the same pod |
| `timeout-zero` | warn | A timeout key is 0 or negative | Some libraries use 0 = the default, not infinite |
| `pool-huge` | warn | A pool/connection limit above 500 | — |
| `no-timeout` | warn | An `application*`/`bootstrap*` file configures an HTTP client without any timeout key | — |
| `duplicate-key` | warn | A key defined twice in one file (the later one wins) | — |
| `parse` | warn | A line that cannot be read | Complex YAML syntax (anchors, flow style): read it by hand |

## Compared with the code

Code: `.java`/`.kt`/`.groovy` files outside `src/test`; `application*`/`bootstrap*` files in `resources`
(outside tests) are the configuration that ships with the code. A profile file `application-<p>` counts only when `<p>` is
the environment under review or is in `spring.profiles.active/include` of the configuration. Keys are matched by relaxed
binding (case, `-`, `_` do not matter).

The code "needs" a key when: `${key}` in any string (`@Value`, `@Scheduled`, `@KafkaListener`...),
`getProperty`/`getRequiredProperty("key")`, `@ConditionalOnProperty`. A key under the prefix of a
`@ConfigurationProperties` counts as used.

| Rule | Level | Reported when | Common false positives |
|---|---|---|---|
| `missing-required` | error | The code needs a key without a default (`${key}`, `getRequiredProperty`) that neither the environment's configuration nor the configuration files in the code have: the application fails at start-up | The key is supplied by an environment variable/ConfigMap outside the config repository; the key lives in a shared library |
| `env-var-required` | warn | The code or a configured value needs `${UPPER_CASE}`: an environment variable, check the deployment side | — |
| `type-mismatch` | error | `@Value` is bound to `int/long/boolean/double/BigDecimal/Duration` but the value is not of that type | A custom converter |
| `unresolved-placeholder` | error | A configured value holds `${key}` without a default and nothing defines it | The key comes from another source (Config Server, an ordinary-form environment variable) |
| `secret-in-code-repo` | error | A plain text secret in `application*`/`bootstrap*` of the **code repository** | A sample value for the local environment |
| `possibly-renamed` | warn | The configuration has a key very close (≥ 85%) to a key the code reads and the configuration does not have | — |
| `possibly-unused` | info/warn | A configured key that the code, Spring, another value or `APP_CONFIG_LIBRARY_PREFIXES` does not read. Not checked when the code has fewer than 5 source files | A shared library reads the key (declare its prefix), a key used through reflection |
| `code-default-used` | info | The code has a default and the environment does not set the key: it runs on the default | — |
| `code-repo-value-used` | info | The key exists only in the configuration file that ships with the code | — |
| `profile-file-also-sets` | info | A profile file in the code also sets the key with another value: which one wins depends on how the configuration is loaded | — |

## Compared with another environment (`--compare`)

| Rule | Level | Meaning |
|---|---|---|
| `key-missing` | warn | The key exists in the other environment and is missing in the reviewed one |
| `key-extra` | info | The key exists only in the reviewed environment (merged into one line per file) |
| `file-missing` / `file-only-here` | warn / info | A whole file is missing or extra (for example `bootstrap.properties`) |
| `value-differs` | info | A different value in a key that is not host/port/user/secret. Look at on/off flags, timeouts, pool sizes |

Values of secret keys and of per-environment keys (url, host, port, user, topic, schema...) are not compared
in `value-differs`; secrets are compared only to detect `secret-shared`.

## Files in scope

`.properties`, `.yml`, `.yaml`, `.env` in the environment folder (recursive). Files larger than 2 MB,
files that are not UTF-8, and everything else (Dockerfile, `.conf`, `.ts`, `.xml`) are skipped.

## Adding a rule

Edit `RISKY` (rules on key/value), `review_config` (configuration) or `review_against_code` (compared with
code) in `scripts/config_review.py`, add a row to the table above, **and a line in `RULE_META`**
(which part, short cause, how to fix) — without that line the new rule shows only under Notes. A rule
that stops the app from starting is also declared in `STARTUP`, or pass `startup=` when the finding is created.
Values put into `state=` must go through `shown()`/`mask()` so that no secret leaks.
