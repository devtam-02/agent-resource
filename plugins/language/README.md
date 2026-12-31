# language

A Claude Code mod. It will translate a prompt written in another language into English before
Claude reads it. This version is a skeleton: the hooks on `prompt.submit` and `command.run` pass
every prompt and command through unchanged and write one line, `language: <event name>`.

## Options

| Option | Default | Meaning |
|---|---|---|
| `enabled` | `true` | Translate prompts that are not in English |
| `raw_prefix` | `==` | A prompt that starts with this text is sent as typed |
| `extra_words` | empty | Comma-separated words that also mark a prompt as not English |
| `model` | `haiku` | Model that translates |
| `glossary_file` | empty | Absolute path of a file of lines `- term = translation` |
| `max_chars` | `4000` | A longer prompt is sent as typed |

## Check

```bash
claude plugin validate plugins/language
```
