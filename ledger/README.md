# Global ledger

General lessons Claude Code agents learned and the user confirmed, one folder per skill
(`common/` for lessons that apply everywhere, `code/`, `review-pr/`, ...). `dev-cli --agent-resource init`
installs a copy into `~/.dev-cli/ledger/`; `dev-cli --ledger brief` reads that copy before an agent works.

- `<skill>/ledger.md`: entries, one per task, appended only.
- `<skill>/lessons.md`: lessons the user confirmed with a code (`dev-cli --ledger promote --global ...`).

**This repository is public.** Everything here is general: no company, project, service, class, ticket,
host or person-specific detail. `dev-cli` refuses private-looking text (URLs and domains other than public
documentation, IP addresses, e-mail addresses, machine paths, ticket keys, and the user's own
`LEDGER_PUBLIC_DENY` patterns) when it writes here and again before it pushes.

Files change only through `dev-cli --ledger`. Each write pulls the newest ledger first, makes one commit of
that skill's folder alone, then pushes it, so every machine reads the same ledger. A pull or a push that
fails is a warning: the commit stays on the machine and goes with the next write, or with
`dev-cli --ledger push`. `LEDGER_AUTO_PUSH=off` keeps commits on the machine until you push.
Spec: dev-cli `instructions/LEDGER_INSTRUCTIONS.md`.
