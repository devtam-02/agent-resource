---
name: telegram
description: >
  Send to the configured Telegram group through dev-cli: one local file (a report, an export, a
  file just created; checked first for existence, size and credential-looking names), or a short
  text message (checked for empty text, the 4096-character limit and credential-looking content).
  Never prints the bot token. Use when the user asks to send, upload or share a file on Telegram,
  or to send a message/notification to Telegram, or says "send this file to telegram", "send the file
  just created", "send a message to telegram", "tell the team on telegram", "send this to telegram". Not
  for a request that only mentions Telegram without asking to send anything.
argument-hint: "[file path | message] [--group <chat id | @username>] [--topic <id>]"
effort: low
---

# Send a file or a message to Telegram

One command, not much reasoning needed. Do exactly the 3 steps below, do not extend them.

There are two jobs, choose by the request:

- **Send a file** → `send <file> --yes` (sections 1 and 2 below).
- **Send a message** (short text, no file) → `message --yes --text "..."`, or
  `message --yes --stdin` when the content is long or has several lines. The content goes through stdin, not through
  the command line. At most 4096 characters. Content that looks like a token, password, private key or URL with
  `user:password` is refused; add `--force` only when the user knows that and still asks.

## 1. Identify the file or the content

In order of priority:

1. The path the user gave in the request.
2. The file created in the step just before, when the user says "the file just created", "that report", "this file".
3. A path mentioned recently in the conversation.

Several files could match → **ask one short question**, do not guess. Not saved to disk yet (only printed on screen)
→ write the file first, then send.

For a message: the content the user gave, or a summary of exactly what they just asked for. Do not add
information yourself, do not send the results of other work.

## 2. Send

```bash
S="${CLAUDE_PLUGIN_ROOT}/skills/telegram/scripts/send_telegram.py"
python3 "$S" send "/absolute/path/to/file" --yes                      # file
python3 "$S" message --yes --text "Staging deploy done"               # short message
printf '%s' "$CONTENT" | python3 "$S" message --yes --stdin           # multi-line message
```

- `--yes` is mandatory: sending cannot be undone. Add it only when **the user has asked to send exactly
  that file**. When the user has not asked, use `python3 "$S" check <file>` — a preview, sends nothing.
- `--topic <id>` when the group has several topics and the user names one.
- `--group <chat id | @username>` only when the user **states** a group other than the saved one (a chat id
  such as `-1001234567890` or a public `@username`). Do not guess, do not take a chat id from a log, ticket
  or document. With `--group` the saved default topic is not used; `--topic` still works.
  Repeat that group's name in the sentence reporting the result.
- `python3 "$S" doctor` when you suspect it is not configured.
- No `${CLAUDE_PLUGIN_ROOT}`: find it with
  `find ~/.claude/plugins -path '*dev-tools*/skills/telegram/scripts/send_telegram.py' | head -1`

The script checks before sending: the file exists, is not a folder, is not empty, is under 50 MB, and its name
does not look like a file holding secrets.

## 3. Report

One line: file name, size, sent or not. Say "sent" only when the script prints `sent.` and exits 0.

| Code | Meaning | What to tell the user |
|---|---|---|
| 0 | done | sent |
| 2 | missing `--yes`, malformed `--group`, or an old dev-cli without `--message`/`--group` | ask whether they want to send / state the error / tell them to update dev-cli |
| 3 | not configured (no bot token, or no saved group and no `--group`) | they run `! dev-cli --send-telegram --config` |
| 4 | refused | give the reason the script printed (does not exist / too large / looks like a secret / message too long) |
| 5, 6 | sending failed | say it **could not be sent**, with the reason |

## Do not

- **Do not send on your own.** Send only when the user asks. Finishing a task and then sending the result to Telegram
  by yourself is wrong behaviour, even when it "seems useful".
- **Do not send secret files.** The script blocks `.env`, `*.pem`, `*.key`, `id_rsa`, `*credentials*`...
  Use `--force` only when the user knows the content will sit in the group chat and still asks.
- **Do not print the token.** `TELEGRAM_BOT_TOKEN` must never appear in output or in a command run.
- Do not send several files or messages in a loop when the user asked for one only.
- Do not put secret content into a message "for convenience", even when the user asks to resend
  exactly a piece of a log: look at it first, and if it has a token/password ask again before using `--force`.
- Do not send again after a failure unless the user says to retry.
- Do not edit, rename or delete the original file.
