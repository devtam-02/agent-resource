---
name: export
description: >
  Export an existing Canva design (usually a presentation) to PDF, PPTX or PNG through the Canva
  MCP server and save it locally. Use when the user asks to export or download a Canva deck, or
  says "export the slides to PDF", "download the Canva slides", "export pptx".
argument-hint: "[design name | Canva link | design id] [pdf|pptx|png] [output path]"
---

# Export a Canva design

Arguments when called with `/canva-slides:export`: `$ARGUMENTS`

Connection and tool names: as in section 1 of `../slides/references/canva-flow.md` (not connected: tell
the user to run `/mcp` → Authenticate, then stop).

1. **Find the design.**
   - A Canva link (`.../design/<ID>/...`) or an id → `get-design`. A short link → `resolve-shortlink` first.
   - A name → `search-designs`. One matching result → use it; several → let the user choose (name,
     date edited, number of pages); none → say so and stop.
   - No argument → the design just created in this session, if there is one; otherwise ask.
2. **Format.** `get-export-formats` for that design. The default format is `pdf`. The user asks for a
   format that is not supported → say which formats exist and ask.
3. **Export.** `export-design`. If the tool returns a job still running, wait/check as the tool's
   description says, do not call export again and again.
4. **Download** as soon as there is a URL (the URL expires):

   ```bash
   mkdir -p "<destination folder>" && curl -fL --retry 2 -o "<file path>" "<url>"
   ```

   Default destination: `slides/<YYYYMMDD>-<slug-of-design-name>.<format>` under the current folder. The file
   exists → ask before overwriting. A PNG export of several pages may return several URLs or a zip file: save
   them all into one folder.
5. **Check** the file: it exists, size > 0, the right type (`file <path>`).
6. **Report** the file path, the size, the number of pages if known. Do not print the download URL again. Do not
   send the file anywhere else if the user did not ask.
