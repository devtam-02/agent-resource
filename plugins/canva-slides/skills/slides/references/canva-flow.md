# Canva flow

Official Canva MCP server: `https://mcp.canva.com/mcp` (HTTP, OAuth). This plugin declares it
in `.mcp.json` under the name `canva`. The list of tools is decided by Canva and can change; the names below
are the ones seen now, always compare them with the tools that really exist in the session.

## 1. Finding the Canva tools in the session

Canva tools can come from two sources:

| Source | Tool name |
|---|---|
| this plugin | `mcp__plugin_canva-slides_canva__<tool>` |
| the Canva connector of claude.ai | `mcp__claude_ai_Canva__<tool>` |

When the claude.ai account has a Canva connector, Claude Code hides the plugin's server because the URL is the same; then
there is only `mcp__claude_ai_Canva__*`. Use whichever source can connect; use **one** source for the whole
deck (the two sources may be signed in to two different Canva accounts).

Not connected (only the `authenticate`/`complete_authentication` tools are visible, or a call fails on authentication):
stop the Canva part, tell the user to type `/mcp`, choose the Canva server that is shown (`claude.ai Canva` or
`plugin:canva-slides:canva`) → Authenticate, sign in to Canva in the browser, then run again. Meanwhile
the outline can still be used.

## 2. Generating the deck

1. (Optional) `list-brand-kits` if the user wants to use a brand kit. An error or an empty list (brand kits need
   the Enterprise plan) → skip, do not ask again.
2. Get the prompt from the outline:

   ```bash
   python3 "<skill folder>/scripts/outline_check.py" --prompt slides/<file>.md
   ```

   The command refuses (exit 1) while the outline still has an `error`. The prompt holds title, audience, goal,
   language, and each slide (title + points + visual hint). Speaker notes are not in the prompt.
3. `generate-design` with the type `presentation` and the prompt above (plus `brand_kit_id` if there is one). The tool returns
   a job and a few candidates with preview images/URLs.
   - If the session has a tool made for presentations (for example a name containing `outline` or `presentation`),
     read its description and prefer it, because it keeps the slide structure better.
   - The prompt is refused as too long: trim points (keep the slide titles), do not cut slides.
4. Show the user the candidates (preview links) and let them choose.
5. `create-design-from-candidate` with the job and the chosen candidate → design id + edit link.

## 3. Compare and fix

1. `get-design-pages` (page count) and `get-design-content` (the text on each page). Compare with the outline:
   missing slides, titles whose meaning changed, wrong figures, Vietnamese text that lost its diacritics.
2. With an editing tool set (`start-editing-transaction`, `perform-editing-operations`,
   `commit-editing-transaction`, `cancel-editing-transaction` or similar):
   - open a transaction, fix the text to match the outline (and speaker notes if the tool supports it);
   - list the changes for the user, **commit** when they agree; an error halfway → **cancel**, do not leave a
     transaction hanging.
3. Without an editing tool: list what needs fixing by page number so that the user fixes it in Canva.
4. `get-presenter-notes` to check the speaker notes if needed.

## 4. Export

`get-export-formats` for the design → `export-design` with the format the user chooses (`pdf`, `pptx`,
`png`, ...). The tool returns a download URL that expires: download it to the machine right away (`curl -fL -o <file> "<url>"`), do not
paste that URL into a document or git. Details: skill `export`.

## Known limits

- Design generation is rate limited (about 20 per minute): do not retry automatically on errors.
- Resize needs Canva Pro or higher; brand kits, brand templates, autofill need Enterprise; the Free plan exports
  at standard quality.
- `upload-asset-from-url` and `import-design-from-url` need a public HTTPS URL; a file on the machine cannot be
  uploaded directly.
- Canva generates content its own way: always compare in step 3, do not assume it keeps the text.
