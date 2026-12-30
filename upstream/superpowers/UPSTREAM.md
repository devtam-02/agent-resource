# Superpowers: upstream snapshot

`source/` is an unmodified copy of [obra/superpowers](https://github.com/obra/superpowers). The plugin
[`coding`](../../plugins/coding/) is adapted from it. Never edit `source/`: it is what a new release is compared with.

| | |
|---|---|
| Version | 7.0.2 (tag `v7.0.2`) |
| Commit | `22f0b463e7a5e579904dd6211a520321035526f7`, 2026-11-03 |
| Copied | 2026-12-30 |
| Licence | MIT, © 2025 Jesse Vincent ([`source/LICENSE`](source/LICENSE)) |

## Left out

One file, because it is a copy of Anthropic's documentation and its licence is unclear:

| | |
|---|---|
| File | `skills/writing-skills/references/anthropic-best-practices.md` (46,197 bytes) |
| Git blob | `15ea9eae223d9081b602618849791c07a7758f3d` |
| SHA-256 | `217629b356c09c9bd11017c9788e8fc654ca1b32c92d4a51cd490e16dd65e59a` |
| Read instead | <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices> |

## When a new version is out

1. Clone the new version outside this repository and check out its tag.
2. `python upstream/compare.py <folder of the new version>` lists the files added, removed and changed, with the
   files of `plugins/coding` each one affects ([`map.json`](map.json)). It changes nothing.
3. Read the upstream diff of each listed file and carry over what is useful by hand.
4. Replace `source/` with the new version, without the file above, and update this page and `map.json`.
