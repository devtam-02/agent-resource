# Trial cases

`claude plugin test plugins/session-watch` fakes the engine, the model and dev-cli. These cases are tried in a
real interactive session, because a headless session sends nothing. **They send real messages to your Telegram
group.**

Before row 2, run `dev-cli --send-telegram --notifications on`. Each message names the work, the request and the
purpose. The rows that say "long" need a prompt of more than 5 minutes; to try them faster, set the option
`finished_after_minutes` to `0` and start a new session.

| Row | Do this | Expected result |
|---|---|---|
| 1 | With the messages off: a short prompt, such as `Name three colours.` | No message |
| 2 | The same prompt with the messages on | No message: it took less than 5 minutes |
| 2a | A long prompt | One message, status `done`, without the result |
| 3 | A prompt that needs a permission; leave it open for 60 seconds | One message, status `waiting for a permission` |
| 4 | The same, answered after 10 seconds | No message for the permission |
| 5 | `Ask me one question with the question tool.`; leave it open for 60 seconds | One message, status `waiting for an answer` |
| 6 | `Start a subagent in the background that counts the files here, and do not wait for it.` (long) | One message, after the subagent has ended |
| 7 | `Run a script that sleeps 30 seconds in the background, and do not wait for it.` (long) | Two messages: one at once, one after the script has ended and Claude has answered again |
| 8 | Esc during a turn | No message |
| 9 | Open `/config` and wait for 60 seconds | No message |
| 10 | `/clear`, then the prompt of row 2a | One message |
| 11 | `dev-cli --send-telegram --notifications off` in another terminal, then the prompt of row 2a in the open session | No message |
