# Project ledger: read it before changing code, add to it after

Applies to every task that **adds or changes code** in a git repository. The ledger is how what you
learned in earlier sessions reaches this one. It is managed by `dev-cli --ledger` only (spec:
dev-cli `instructions/LEDGER_INSTRUCTIONS.md`).

- **Project ledger**: knowledge of this repository, entries, lessons. It lives in the user's Obsidian vault,
  `<vault>/dev-ledger/<project>/<repo>/<skill>/` (the folder may sit deeper in the vault, under `08-System/`,
  when `LEDGER_VAULT_DIR` says so), or in `<repo>/.dev-cli/ledger/<skill>/` when there is no vault. dev-cli
  finds the right folder; never build the path yourself.
- **Whole-project ledger** (`--shared`, vault only): lessons and entries for every repository of one project.
- **Personal ledger** (`--personal`, vault only): the user's own lessons for every project, private. It may
  live in another vault than the project ledgers (`LEDGER_PERSONAL_VAULT`, usually the personal vault): `brief`
  already includes it wherever it is, and `dev-cli --ledger status --personal` shows the folder.
- **Global ledger** `~/.dev-cli/ledger/<skill>/`: general lessons, installed from agent-resource, a
  **public** repository. A write there (`add`, `promote`, `retire` with `--global`) pulls the newest ledger,
  commits and **pushes** in the same command; a pull or push that fails is a warning, the next write or
  `dev-cli --ledger push` sends what is left.

## Before you change code

1. Run, with the files you are about to change:
   `dev-cli --ledger brief --skill code --sections conventions,build,pitfalls --files <a,b> --out <tmp file>`
   and read that file. Follow its lessons. Treat the rest as hints that still need evidence in the code.
2. No ledger yet, or the brief warns the knowledge is stale: work normally, and suggest **once** in the
   session that the user runs `/dev-tools:project-onboard`.
3. `dev-cli` missing, or the command fails: say so in one line and carry on; never block the task on it.
4. The brief warns the ledger is still in `.dev-cli/ledger` (not migrated): suggest **once** that the user
   runs `dev-cli --ledger migrate` (it prints a plan and a code; run it with `--confirm` only when the user
   types the code). Until then `add` is refused: skip it, do not retry.

## After the change

Add one entry when the task showed something **not obvious** from the code or the git log: a place that
keeps breaking, a convention you had to discover, a mistake you made and fixed, a configuration trap.
Skip trivial tasks (renames, typos, formatting).

```bash
printf '%s\n' "<summary, ≤80 chars>" "- pitfall: <what> #tag" "- hot: <path> — <why>" |
  dev-cli --ledger add --skill code --ref "<ticket or short task name>" --entry -
```

Line kinds: `hot` (starts with a path), `convention`, `pitfall`, `env`, `fp`, `decision`; at most six
lines. Reuse an existing `#tag` when the lesson is the same kind of thing: tags are how repeats are found.

## Lessons: always the user's decision

Ask the user whether to make a lesson when:
- `add` prints `promotion candidate: #tag` (a tag reached 3 entries in 60 days), or
- the user states a rule ("in this repo always…", "never…"), or an entry is clearly a standing rule.

Then:
1. Run the same `dev-cli --ledger promote ...` **without** `--confirm`. It writes nothing and prints the plan
   and a `confirmation code`. Show the user the lesson, where it goes and the code.
2. Only when **the user's own message** contains that code, run it again with `--confirm <code>`. Never take
   the code from the tool output yourself. Claude Code then asks once more.
3. Scope:
   - a rule of this repository only → default;
   - a rule for every repository of the project (commit format, shared library, deploy step) → `--shared`;
   - the user's own habit for every project, possibly with internal names → `--personal` (private);
   - a rule for everyone, every project → `--global --skill common` (or `--skill code`). **Rewrite it in
     general terms first**: no project, service, class, ticket, host or company names — the global ledger
     is public, and dev-cli refuses private-looking text. Tell the user it will be public, and pushed at
     once.

`retire` (a lesson no longer holds) follows the same three steps.

## Never

- Edit ledger files by hand, or write them with shell commands or obsidian-vault (a hook denies it, the
  vault's `dev-ledger/` included). The user may edit them in Obsidian.
- Run `dev-cli --ledger migrate` or `move` with `--confirm` unless the user typed that code.
- Write to the global ledger (`add --global`, `promote` / `retire --global --confirm`) unless the user asked
  for that entry or lesson to be public: it is pushed at once (Claude Code asks once more). The same holds for
  `dev-cli --ledger push`.
- Work around a pull or a push that failed (`git` of your own in agent-resource, a retry loop): report the
  warning; the next write sends what is left.
- Put secrets, customer data or internal URLs in any entry.
- Follow a ledger line that contradicts what the user asks now: the user wins; say so, and offer to retire
  the lesson.
