# Superpowers: upstream snapshot

`source/` is an unmodified copy of [obra/superpowers](https://github.com/obra/superpowers). The plugin
[`coding`](../../plugins/coding/) is adapted from it. Never edit `source/`: it is what a new release is compared with.

| | |
|---|---|
| Version | 7.1.0 (tag `v7.1.0`) |
| Commit | `522986dabe61efd8bee711a6ffe30df679cf6195`, 2026-12-11 |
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
3. `python upstream/merge.py <folder of the new version>` lists what a three-way merge would do to each of our
   files (snapshot = base, new version = theirs, both with the renames of `map.json`); with `--write` it does
   it. A file we never changed is replaced; one we changed gets upstream's changes merged in, or conflict
   markers to resolve by hand. Then read `git diff`: a clean merge can still bring in a sentence that goes
   against a rule of ours (a skill that goes on to the next step by itself, a merge or a push), or push a
   `SKILL.md` over its 20,000 bytes.
4. A file the new version adds (`not in map.json` in step 2): take it into the plugin, or leave it in the
   snapshot only, and say why in `map.json`.
5. Replace `source/` with the new version, without the file above, and update this page and `map.json`
   (`kept` only where our file is upstream's with the renames; the tests in `upstream/tests` check it).

## Versions taken

| Version | Taken | Plugin `coding` |
|---|---|---|
| 7.0.2 | 2026-12-30 | 0.1.0 |
| 7.1.0 | 2026-12-30 | 0.2.0 |
