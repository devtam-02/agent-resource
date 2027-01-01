---
name: write
description: >
  Write into the user's Obsidian vault (OBSIDIAN_VAULT in ~/.dev-cli/.env): create a note, append to
  a note or under one of its headings, append to today's daily note, set or remove properties (tags,
  status, aliases). Never overwrites an existing note unless the user asks (the old version is backed
  up), never writes in .obsidian/ or .git/. Then syncs through Git Vault Sync when the user wants it
  pushed. Use when the user says "write it to obsidian", "save it to the vault", "create a note", "add to note X",
  "write today's journal", "add a tag", "set the status", "save this to obsidian", "add to my note".
argument-hint: "<note> [content | --section H] [--prop K=V]"
---

# Write into the Obsidian vault

The script writes the file directly (atomic write, `\n` line endings kept), an open Obsidian reloads it by itself.

```bash
V="${CLAUDE_PLUGIN_ROOT}/scripts/vault.py"   # variable not set: find ~/.claude/plugins -path '*obsidian-vault*/scripts/vault.py' | head -1
python3 "$V" write  "<folder/name>" --file "$TMP/note.md" [--prop status=draft --prop tags=x]   # create
python3 "$V" append "<note>" --file "$TMP/part.md" [--section "<heading>"] [--create]
python3 "$V" append "<note>" --text "- [ ] call team A back" --section "To do" --create
python3 "$V" prop   "<note>" [--set status=done] [--add tags=review] [--list aliases=A,B] [--unset K]
python3 "$V" daily                          # path of today's daily note, then append --create to it
```

Content of several lines: write it to a temporary file in the scratchpad and pass `--file`, or `--stdin` through a
quoted heredoc (`<<'EOF'`). `--text` is for one line only.

## How

1. **Choose where to write.** When the user names a note, use exactly that note (the `read` skill to look at it before
   inserting into the middle). A bare name without a folder goes into `OBSIDIAN_INBOX` (default: the vault root). Not
   clear whether it is a new note or an addition to an existing one: `search` first; still unclear: ask.
2. **File names** that work on every machine: no `\ : * ? " < > | # ^ [ ]`, no leading dot.
   Dates and times are written `2026-11-17` or `20261117-1430`, without `:`. The script refuses a bad name (exit 2).
3. **The content** is Obsidian Markdown: headings `#`, wikilinks `[[note]]`, tasks `- [ ]`, callouts
   `> [!note]`, properties at the top of the file (set them with `--prop`, do not write a `---` block of your own with
   a wrong format).
4. **Do not overwrite.** The note already exists → `write` refuses (exit 4). To add to it, `append`; to change its
   properties, `prop`. Use `write --overwrite` only when the user says clearly to replace the whole note; the old
   version is backed up in `OBSIDIAN_BACKUP_DIR` (default `~/.cache/obsidian-vault/backups`), report that path.
5. **Report back** the path of the note (as `[[...]]`) and what was done, in one or two lines.
6. **Sync** when the user wants it pushed to git ("write it and sync", "sync it too"): the skill
   `obsidian-vault:sync`, or the subagent `obsidian-vault:vault-syncer` in the background (it pulls the remote first;
   on a conflict the user chooses how to handle it, following the section "Conflict: the user decides" of the `sync`
   skill). Do not sync on your own when not asked, except when the script prints the line `auto-sync: on` (the user set
   `OBSIDIAN_AUTO_SYNC=on` in `~/.dev-cli/.env`): then run `sync` once after the last write of this turn.

Renaming or moving a note: use the Obsidian CLI (Obsidian must be open; `doctor` gives the vault name)
so that links are updated, do not `mv` files in the vault:
`obsidian move path=<old.md> to=<folder or new path> vault=<name>`,
`obsidian rename path=<old.md> name=<new name> vault=<name>`. Delete a note only when the user asks for it by
name: `obsidian delete path=<note.md> vault=<name>` (into the trash), no `rm`, no `permanent`.

## Do not

- Do not write, edit or delete anything in `.obsidian/`, `.git/`; do not run `git add/commit/push` in the vault
  (syncing is the job of the Git Vault Sync plugin).
- Do not copy a secret (token, password, key, a URL with `user:pass@`) into a note, even when saving a log or a
  configuration: mask the value first.
- Do not write the result of other work into the vault when the user did not ask for it.
