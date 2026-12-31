# Configuration review: <service> / <environment>

- **Config**: `<config repository>` commit `<sha 7>` (<config files read>)
- **Code**: <branch `<name>` @ `<sha 7>` | current code + uncommitted changes | not read (`--no-code`)>; <N> source files; config in the code: <file>
- **Compared with**: <uat, production | none>
- **Start-up**: <N errors stop the app from starting | no error blocks start-up | not checked because the code was not read>

## 1. Missing config

| Key | Blocks start-up | Why it is missing | Current state | Read by code at |
|---|---|---|---|---|
| `<key>` | Yes / Maybe / No | <one sentence> | <not in this env> | `<file>:<line>` |

<!-- No key is missing: replace the table with the line "No key is missing." -->

## 2. Wrong or suspect config

| Key | Blocks start-up | Cause | Current state | Used at |
|---|---|---|---|---|
| `<key>`, `<key>` | Yes / Maybe / No | <one sentence> | <`<secret>` / plain text / non-secret value> | `<file>:<line>` |

<!-- Several keys with the same error: merge into one row, the Key column lists the keys.
     None: replace the table with the line "No wrong or suspect config." -->

## 3. What to do

| # | When | What to do | Key |
|---|---|---|---|
| 1 | Before deploy / Soon / Later | <the concrete task, one sentence> | `<key>` |

<!-- None: replace the table with the line "Nothing to do." -->

## Notes

- <at most 3 lines: keys that use the code's default value, keys nothing reads, a systemic problem said once>
- **Removed after checking**: `<key>` — <why it is not an error> <!-- only when there is one -->

Total: <N> errors, <N> warnings, <N> info.

<!-- General rules:
     - Write in English, one short sentence per cell.
     - Never write a secret value: keep the `<secret>` / "plain text ..." that the script returns.
     - Write only verified findings. A rejected finding is removed from the table and named under "Removed after checking".
     - Drop the "Notes" section when there is nothing. -->
