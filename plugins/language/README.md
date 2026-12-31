# language

Install: `dev-cli --agent-resource init` (see the repository README), then a new session.

A Claude Code mod. When you type a prompt that is not in English, a small model translates it into English
before Claude reads it, and your own words are attached as they were. It does not translate what Claude
answers. It is built for Vietnamese; other languages are recognized only as described below.

You type:

```text
Chạy `npm test` rồi tóm tắt lỗi trong docs/notes/today.md, mã là K7M2QP.
```

Claude receives something like this (the English wording comes from the model and varies):

```text
Run `npm test`, then summarize the error in docs/notes/today.md, the code is K7M2QP.
```

and, as context after the prompt:

```text
Original prompt, before translation. Where it differs from the English text, the original wins; confirmation codes are read from it:
Chạy `npm test` rồi tóm tắt lỗi trong docs/notes/today.md, mã là K7M2QP.
```

In the transcript your message is the English text. Your own words are attached as context, which Claude reads
and the screen does not show.

## What is translated

A prompt or command is translated when you typed it and it looks non-English. It looks non-English when,
with the protected spans set aside, it either

- holds a letter outside A-Z (any accented or non-Latin letter), or
- holds at least two different words of a list of Vietnamese words typed without accents (plus `extra_words`),
  and listed words are at least a quarter of its words.

That covers:

- a typed prompt, one typed while Claude is working included. Pasted text that is part of the prompt is
  translated with it;
- the text after a plugin, user or MCP command (`/plugin:skill some text`). A command takes no attached
  context, so its arguments become the English text, an empty line, `Original prompt:` and your text. Built-in
  commands are left alone. A command that Claude Code's command list does not name, or any command when the
  list cannot be read, is translated.

## What is not translated

| Not translated | Reason |
|---|---|
| A prompt that does not look non-English (see above) | Nothing to do; no model call. This includes another language written only in A-Z letters whose words are not listed |
| A prompt longer than `max_chars`, counted after protected spans are replaced by short marks | A long text is slow and costly to translate, and the translation could be cut |
| A prompt longer than four times `max_chars` as typed, protected spans included (16,000 characters by default) | Looking for protected spans takes time, and a translated prompt is in the conversation twice |
| The arguments of a built-in command (`/context`, `/rename`) | A built-in command reads them as they are (a name, a path). They are passed on untouched, a `==` included |
| Text you did not type | Only the origins `composer` (the terminal), `bridge` (a phone or web client) and `sdk` (`claude -p`, the Agent SDK) are yours. Task notifications, scheduled or `/loop` prompts, messages from other sessions, channels, plugins and any other origin are left alone, as is anything marked as meta. An event with no origin that is not meta counts as typed |
| Your answer in a question box | The plugin hooks `prompt.submit` and `command.run` only; an answer to a question box is not submitted as a prompt |
| Images and documents you attach | They travel beside the prompt, not in its text |
| The command name, and the `prompt.submit` of a command line | Claude Code does not apply a rewrite of that text; the arguments are translated on `command.run` |

## What is protected

Inside a translated prompt these are replaced by marks before the translator sees the text, and put back
byte for byte: fenced code, inline code, URLs, wikilinks, Markdown link targets, text in double quotes
(straight or curly), rooted paths, relative paths, `/commands`, `--flags`, `@names`, file names with a common
extension, ids (task ids, `ABC-123`, `T3`), words of four or more characters with a digit, hexadecimal
tokens of six or more characters, and words in capitals.

Known limits:

- Not protected, so they may be translated or changed: single-quoted text, quotes that run over lines,
  e-mail addresses, a relative path with one separator and plain words (`src/main`), a file name whose
  extension is not on the list, and a code outside quotes and code that none of the kinds above matches
  (for example three letters in lower case). A path with spaces is protected only in pieces. When a
  double-quoted text holds inline code or a URL, only the inner span is protected.
- Also not protected: short flags (`-rf`, `-m`, `-n 5`), numbers under four digits, decimals and versions
  such as `2.1.358`, times (`02:10:08`), identifiers without a digit (`getUserName`, `max_size`,
  `user.getName()`), `#123`, and hyphenated names such as `my-tool`.
- Protected although it is ordinary text: words joined by two or more slashes (taken as a path), and the
  text between a stray `"` and the next one on the line.
- A word in capitals without accents inside a mixed prompt is hidden from the translator (`NGAY` and `KHONG`
  in `sua loi nay NGAY, KHONG duoc xoa file`), so a negation can stay untranslated in the English text.
- A prompt typed all in capitals without accents is protected word by word, so it is not translated.
- A short prompt without accents is often not recognized: it needs two different listed words.
- A prompt that itself begins with the raw prefix and a space, such as `== vs === in JavaScript?`, loses the
  `==`.
- The translator's answer is checked for its marks, its length, the message tags and the token limit, not for
  its meaning. A small model does not always translate: it may act on an order in the text, or give back
  unaccented Vietnamese with only the accents added. An answer that passes the checks is sent; the original is
  attached to it.

Not tried yet in an interactive session (these statements follow the runtime's type definitions):

- a prompt typed while Claude is working, and pasted text;
- an answer in a question box;
- attached images and documents;
- what the screen shows of a translated prompt;
- the settings key of an installed plugin.

Read a confirmation code from the original, not from the translation.

## When the translation is dropped

Your prompt then goes on as typed. Without a model call, and without a log line:

- the text already holds a mark of the form `<x1/>`;
- it does not look non-English;
- it is longer than `max_chars`;
- it holds `</message>` outside the protected spans (the translator receives the text between `<message>` and
  `</message>`).

Without a model call, with the line `language: not translated (text too long: <n> chars)`, English or not:

- it is longer than four times `max_chars` as typed.

After the model was asked, with a line `language: not translated (<reason>)`:

- Claude Code refused the call (for example a blocked model);
- the model gave no answer (an API error, an empty reply, or no reply within 15 seconds);
- the answer reached the limit of 2048 tokens, so it was cut;
- the answer is empty;
- the answer holds `<message>` or `</message>`;
- the answer is longer than three times the text plus 200 characters;
- a mark is missing, doubled or unknown.

If the hook itself fails, the prompt also goes on as typed. A successful translation logs
`language: translated (<n> -> <m> chars)`.

## Options

| Option | Default | Effect |
|---|---|---|
| `enabled` | `true` | `false`: nothing is translated and the raw prefix is not cut off |
| `raw_prefix` | `==` | A prompt or command text that starts with it and white space is sent without the prefix, untranslated. Empty: no prefix |
| `extra_words` | empty | Comma-separated words added to the Vietnamese word list. One word alone does not mark a prompt; the rule of two different words and a quarter applies |
| `model` | `haiku` | Model that translates |
| `glossary_file` | empty | Your own glossary, added to the built-in one (below) |
| `max_chars` | `4000` | A longer text (protected spans counted as short marks) is sent as typed, and so is one over four times this as typed. The translator's reply is limited to 2048 tokens and a reply that reaches it is dropped, so a much higher value leaves long prompts untranslated after a paid call |

Claude Code keeps them under `pluginConfigs` in the user or managed settings, or in a file given with
`--settings` (not in project settings). For one session with `--plugin-dir` the key is `language@inline`:

```json
{ "pluginConfigs": { "language@inline": { "options": { "enabled": false } } } }
```

For an installed plugin the key is `language@<marketplace>`; `/plugin` shows the full name. Not tried yet.

## Switching it off

- For one prompt: start it with `==` and a space. For a command, put it after the name: `/command == text`.
- For all prompts: set `enabled` to `false`.
- Altogether: disable the plugin (`/plugin`, or `claude plugin disable`).

## A private glossary

The built-in glossary holds a few general workflow words. For names and terms of your own, write a Markdown or
text file and give its absolute path as `glossary_file`. Only lines of this form are read, one pair each:

```text
- phiếu yêu cầu = change request
- bàn giao = handover
```

A pair for a term the built-in glossary already has replaces it. A file that cannot be read is skipped, with
the log line `language: glossary file not read`.

Keep that file outside this repository: this repository is public. Every pair of the file is sent to the model
with each translation.

## Privacy and cost

Each translated prompt is one extra model call on the configured model. The call holds the prompt with its
protected spans replaced by marks, and the glossary. The plugin's log lines hold character counts and reasons,
never the prompt. A translated prompt is in the conversation twice: once in English, once as typed, protected
blocks included.

Scripts are translated too: a `claude -p` or Agent SDK call on a machine with the plugin, whose prompt looks
non-English, pays the extra call and waits for it. To keep one run out, pass `--settings` with `enabled` set to
`false` (the JSON above, with the key of your install).

## How to test

```bash
claude plugin test plugins/language
claude plugin validate plugins/language
```

Then try it in a real session with the prompts of [`tests/trial-prompts.md`](tests/trial-prompts.md).
