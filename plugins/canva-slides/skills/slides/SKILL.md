---
name: slides
description: >
  Build a presentation deck: brief → slide-by-slide outline with speaker notes (a Markdown file,
  checked by a script) → Canva presentation through the Canva MCP server → optional PDF/PPTX
  export. Sources can be a topic, Markdown specs/ADRs, a dev-cli jira-tool JSON export or a git
  range. Use when the user asks for slides, a deck or a presentation, or says "create slides",
  "make presentation slides", "sprint review slides", "demo slides", "slides presenting a design",
  "make a presentation on Canva".
argument-hint: "[topic | source files] [--type sprint-review|tech-design|tool-intro|incident|knowledge|status] [--minutes N] [--lang vi|en] [--outline-only]"
---

# Slides: outline first, Canva after

Goal: a deck with **one message per slide**, of the right length, with content taken from real sources
(no made-up figures), sensitive data never leaving the machine. The outline is the original and stays on the
machine; Canva is only where the layout happens.

## Input

Arguments when called with `/canva-slides:slides`: `$ARGUMENTS`

- A free topic, or source paths: `.md` files (spec, ADR, knowledge-base), the JSON of
  `dev-cli --jira-tool scan-issues`, a git range (`v1.2.0..HEAD`).
- `--type`: the deck type, see `references/deck-types.md`. Not given → infer it from the sources and the purpose.
- `--minutes N`: speaking time. Not given → 10 minutes.
- `--lang vi|en`: slide language. Not given → the language of the request (Vietnamese if the user writes in Vietnamese). Technical terms, class/API names and Jira keys stay in English.
- `--outline-only`: make the outline only, do not call Canva (for internal content, or when Canva is not connected).
- Invoked by Claude itself → take the information above from the user's request.

## Workflow

1. **Brief.** Settle 5 things: audience, goal (what they decide/do after this session), length,
   language, deck type. Infer from the request and the sources first; ask only about what is still missing *and* changes
   the content, gathered into **one** question round. Do not ask again what the user already said.
2. **Read the sources**, only the parts the goal needs. Every figure on a slide must be traceable to a source; a missing figure
   is written `[need data: ...]` instead of being guessed.
   - jira-tool JSON: use `summary` (`by_status_category`, `by_status`, `by_assignee`, `time`),
     `flags` (`overdue`, `due_soon`, `unassigned`, `stale`, `over_estimate`) and `issues`
     (`key`, `summary`, `status`, `parent`, `worklog`). Do not put `jira_base_url` or an issue URL on a slide.
   - Git range: `git log --no-merges --format='%h %s' <range>`, grouped by scope/feature, not listed commit by commit.
3. **Write the outline** after `references/outline-template.md` and the rules in `references/writing.md`.
   Save it to the path the user gives; otherwise `slides/<YYYYMMDD>-<slug>.md` under the current
   folder. Do not commit this file if the user did not ask.
4. **Check** with the script that ships with this skill (the `scripts/` folder next to SKILL.md):

   ```bash
   python3 "<skill folder>/scripts/outline_check.py" slides/<file>.md
   ```

   Fix until there is no `error`; fix a `warn` or say why it stays. A `sensitive` error (secret,
   email, phone number, card number, internal IP/host, ...) **must** be dealt with before step 6. The script prints only
   the kind and the line number, never the value; do not copy the value when reporting to the user either.
5. **Show the user** the list of slide titles (with slide count and length) and the path of the outline file.
   With `--outline-only` stop here.
6. **Ask for confirmation before sending content to Canva.** Canva is an outside service: what is sent
   leaves the machine. Say clearly what will be sent (titles + slide content). Skip the question only when the user
   has clearly said to go straight to Canva *and* step 4 is free of `sensitive`. If the source is an internal document
   (an unpublished design, business figures, customer data), ask again even if told to go straight ahead.
7. **Create on Canva** after `references/canva-flow.md`: check the connection → get the prompt with
   `outline_check.py --prompt` → `generate-design` (presentation) → let the user pick a candidate →
   `create-design-from-candidate` → compare the content with the outline → fix it if there is an editing tool.
8. **Export** if the user wants a file (PDF by default, PPTX when it will be edited further in PowerPoint): do it as
   the `export` skill of this plugin does.
9. **Report** briefly: the Canva link, the number of slides, where Canva differs from the outline (and whether fixed),
   the path of the outline file and of the exported file, the `[need data: ...]` still open.

## Do not

- Do not make up figures, customer names, demo results, dates.
- Do not send secrets, tokens, passwords, customer data, account/card numbers, internal URLs or hosts to Canva.
- Do not call `generate-design` more than 2 times for one deck without asking the user (each call is one
  generation, with a rate limit).
- Do not pick a candidate for the user, unless the user said "pick for me".
- Do not put an internal image/diagram on a public host just to get a URL for `upload-asset-from-url`.
- Do not send the exported file anywhere (Telegram, email, git) if the user did not ask.
