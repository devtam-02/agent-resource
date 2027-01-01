---
name: sync
description: >
  Sync the user's Obsidian vault to its git remote: first pull the remote's new commits (checked
  beforehand without touching any file; when the remote and this machine changed the same lines nothing
  is done and the user chooses, per file, keep both / keep the local version / take the remote version / later),
  then ask the running Obsidian app to run the Git Vault Sync plugin (command git-vault-sync:sync, or
  OBSIDIAN_SYNC_COMMAND) and wait until the changes are committed and pushed; or show the vault's git
  state (pending changes, ahead/behind, merge conflicts). Never pushes itself. Use when the user says "sync
  obsidian", "sync vault", "push my notes to git", "pull the vault", "has the vault been pushed", "git vault
  sync", "does obsidian have a conflict", "resolve the vault conflict".
argument-hint: "[status | pull | resolve] [--no-wait] [--timeout 90]"
effort: low
---

# Sync the Obsidian vault (Git Vault Sync)

```bash
V="${CLAUDE_PLUGIN_ROOT}/scripts/vault.py"   # variable not set: find ~/.claude/plugins -path '*obsidian-vault*/scripts/vault.py' | head -1
python3 "$V" status                 # look only: uncommitted changes, not pushed/not pulled, conflicts
python3 "$V" pull --check           # look only: what is new on the remote, would a pull conflict (fetch, no file changed)
python3 "$V" pull                   # pull the remote (only when it does not conflict)
python3 "$V" sync [--timeout 90]    # pull the remote first, then run the plugin, wait for commit + push
python3 "$V" sync --no-wait         # as above but without waiting for commit + push
python3 "$V" resolve --keep both|local|remote [--set <file>=local ...]   # only as the user chose
python3 "$V" doctor                 # settings, CLI, is the plugin enabled
```

**Several vaults.** Each vault is the root of its own git repository. `status`, `pull`, `sync`, `resolve` work on the
vault of `OBSIDIAN_VAULT`; for another vault add `--vault <vault folder>` (for example the personal vault), one
vault per run. The user says "sync both vaults": run one vault after the other, report one line for each vault.

**A vault that is not the root of its repository** (`.git` is in a parent folder): `sync` does not call the plugin,
exit 5. The plugin needs `.git` in the vault itself; without it, it creates a new git repository there and pushes the
whole vault to the remote a second time. Tell the user: each vault should have its own repository
(`dev-cli --workflow doctor knowledge` reports this case).

`sync` works in this order:
1. **Pull first.** Fetch the remote. When the remote has new commits, work out beforehand, without changing any file
   (`git merge-tree` of the state on this machine, uncommitted changes included, against the remote), whether a pull
   would conflict.
   - No conflict: pull (`pull --rebase --autostash`).
   - Conflict: stop, exit 7, print the list of files and the choices. Nothing is changed yet.
2. **Commit and push.** Call `obsidian command id=git-vault-sync:sync vault=<vault name>` (Obsidian CLI, the app must
   be open), then wait until the changes (without the plugin's `excludePaths`, such as `workspace.json`) are committed
   and pushed to the remote. Wait at most `OBSIDIAN_SYNC_TIMEOUT` seconds (default 90). The command can take up to a
few tens of seconds: run it in the background (`run_in_background`) or give it to the subagent
`obsidian-vault:vault-syncer` when there is other work left.

| Code | Meaning | Tell the user |
|---|---|---|
| 0 | `synced: ...` committed and pushed; `started: ...` run, not waited for | the result in one line |
| 3 | `OBSIDIAN_VAULT` is not configured | add it to `~/.dev-cli/.env` |
| 5 | Obsidian is not open, there is no CLI, or the vault is not the root of its repository | the note is in the vault; open Obsidian (with the plugin's sync on startup on, it syncs by itself) or turn the CLI on in Settings > General |
| 6 | run but not committed/pushed in time, the remote could not be fetched, or the vault's git status or uncommitted changes could not be read (Obsidian is writing its index) | see Git Vault Sync's notice in Obsidian (network error, expired token); do not run it again and again. `cannot read the vault's git status`: the result could not be checked (the plugin may have committed); run `status` in a moment, and sync once more only if changes are still listed. `cannot read the vault's uncommitted changes` or `cannot check the merge beforehand`: the pull could not be checked, so nothing was pulled and the plugin was not run; quote git's line, try once more in a moment |
| 7 | a pull would conflict (nothing changed), or the vault has a conflict | follow the Conflict section below: the user chooses. `conflicted files and no merge in progress`: files left with conflict markers (a stash put back on a file that changed); `resolve` does not take them: the user edits each file, then `git -C <vault> add -- <file>` |

## Conflict: the user decides

On exit 7, do not choose yourself, do not edit files yourself. Steps:

1. **Show the user.** List the files the script printed, with what each side changed. To see the content, run
   `git -C <vault> diff HEAD...@{u} -- <file>` (the change on the remote) and `git -C <vault> diff -- <file>`
   (the change on this machine). Read only.
2. **Ask with AskUserQuestion**, one question for all files (one more question per file when the user wants to choose
   file by file). The four choices, as the script prints them:
   - **Keep both** (`both`): merge the content of the two sides into the same note, no line is lost. You should look
     over the note after the merge. This is the choice to suggest for `.md` notes. Files in `.obsidian/` always take
     the version on this machine. Binary files: keep the version on this machine, the remote version is saved next to
     it as `<name> (remote).<ext>`.
   - **Keep the local version** (`local`): the remote version of those files is saved in the backup folder
     (`OBSIDIAN_BACKUP_DIR`).
   - **Take the remote version** (`remote`): the local version of those files is saved in the backup folder.
   - **Later** (`later`): do nothing. The user resolves it in Obsidian (Git Vault Sync: review), or calls this skill
     again afterwards. The changes stay in the vault, not pushed.
3. **Apply exactly the choice**, only after the user's answer:
   `python3 "$V" resolve --keep <common choice> [--set <file>=<own choice> ...]`. This command:
   - commits the changes on this machine;
   - merges the remote in as chosen;
   - commits the merge;
   - **does not push**.
4. Run `python3 "$V" sync` again so that the plugin pushes. Report the result and where the backups are saved.

The user wants to merge passage by passage their own way: read both sides, write the merged version, show it to the
user. When they agree, run `resolve --keep local`, write the merged version into the note, then run `sync`. No
`push --force`, no `reset --hard`, no deleting a note to get out of a conflict. The vault is in the middle of a rebase
(`resolve` says so): ask the user whether to cancel that rebase (`git -C <vault> rebase --abort`), do it only when
they agree.

## Do not

- Do not sync on your own when the user did not ask (except with `OBSIDIAN_AUTO_SYNC=on`, see the `write` skill).
- Do not run `git push` in the vault (the plugin pushes), do not run `resolve` when the user has not chosen, do not
  read or print the plugin's token
  (`.obsidian/plugins/git-vault-sync/data.json`), do not put a token into a remote URL.
- `doctor` says `data.json` is not in the vault's `.gitignore` yet: tell the user; add the line
  `.obsidian/plugins/git-vault-sync/data.json` to `.gitignore` only when they agree.
