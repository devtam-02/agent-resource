# session-watch

Install: `dev-cli --agent-resource init` (see the repository README), then a new session.

A Claude Code mod. It sends one short message to Telegram when a prompt is finished, or when a permission or a
question has waited for you for a minute. The message goes out through `dev-cli`, which holds the Telegram
settings.

```text
demo: The plan is written. Status: done
demo: Claude wants to run the tests. Status: waiting for a permission
demo. Status: stopped on an error
```

`demo` is the name of the folder the session was started in.

## Switching it on and off

The mod sends nothing until you switch the messages on:

```bash
dev-cli --send-telegram --notifications on
dev-cli --send-telegram --notifications off
dev-cli --send-telegram --notifications status
```

The same switch is on the agent-resource page of `dev-cli web`. The mod reads the switch before each message,
so `off` works at once in every open session. While it is off, no model is called.

The messages go to the topic `CLAUDE_NOTIFY_TELEGRAM_TOPIC` of dev-cli's `.env` file. Without that key they go to
the same topic as every other dev-cli message.

The `telegram` skill of `dev-tools` says that Claude does not send on its own. That rule still holds: here
Claude decides nothing. The mod sends because you switched it on.

## When a message is sent

| Situation | Message |
|---|---|
| A prompt is finished | At once |
| A prompt is finished and a subagent still runs in the background | After the subagent has ended and Claude has answered. When that takes longer than `background_limit_minutes`, one message says that a subagent is still running |
| A prompt is finished and a script still runs in the background | At once, and again when the script has ended and Claude has answered |
| The work stopped on an error | At once |
| A permission is open for `wait_seconds` | One message. The next permission starts the time again |
| A question, a plan or a goal waits for your answer for `wait_seconds` | One message |
| You interrupted the turn | None |
| You opened a dialog yourself, such as `/config` | None |
| A session without a prompt line (`claude -p`, the Agent SDK) | None |

## What is sent, and what is not

A message holds the folder name, one sentence of at most 200 characters, and the status. **Everyone in the
Telegram group can read it.**

A small model writes the sentence. It sees the first 4000 characters of your prompt and of the last answer. For a
permission it sees the name of the tool and its description, not the command. For a question it sees the first
question. The call goes to the same provider as your session.

The model is told to leave out credentials, customer data, names, addresses, hosts, code and commands. The mod
then checks the sentence, and drops it when it holds:

- a line break, a backtick, or more than 200 characters;
- a URL, an IPv4 address or an e-mail address;
- a word such as `password`, `token`, `secret` or `api key` followed by `=` or `:`;
- a known form of token, or 32 or more letters and digits in one run;
- a sentence of 20 or more characters copied from the prompt or the answer.

A dropped sentence leaves the folder name and the status.

Known limits:

- The check knows forms, not meanings. A name of a person or a customer that the model writes in spite of its
  instructions is not recognized. Keep the messages off when that is not acceptable for your group.
- When several tools run at the same time, the mod cannot tell which one asks. The message then holds the folder
  name and the status only. The same holds for a question whose text is not known.

## Options

| Option | Default | Effect |
|---|---|---|
| `wait_seconds` | `60` | How long a permission or a question is open before the message |
| `background_limit_minutes` | `30` | How long to wait for a subagent that runs in the background |
| `language` | `English` | Language of the sentence |
| `model` | `haiku` | Model that writes the sentence |

A number that is missing or below 1 falls back to its default. Claude Code keeps the options under
`pluginConfigs` in the user settings.

## When a message cannot be sent

The session goes on as usual: no turn waits for a message. The first failure of a session shows one short note
on the screen, with the exit code of dev-cli and never with its output. Later failures of that session are
silent. To see the cause, run `dev-cli --send-telegram --notifications status`.

## Cost

Each message is one extra model call, with at most about 8000 characters in and 200 tokens out.

## How to test

```bash
claude plugin test plugins/session-watch
claude plugin validate plugins/session-watch
```

Then try it in a real session with the cases of [`tests/trial-prompts.md`](tests/trial-prompts.md).
