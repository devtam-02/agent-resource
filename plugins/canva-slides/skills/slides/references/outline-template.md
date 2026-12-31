# Outline template

`scripts/outline_check.py` reads exactly this format. Keep the key names and symbols as they are.

```markdown
---
title: Optimizing the QR payment flow
audience: Dev team + Tech lead
goal: Settle the caching option and the rollout schedule
duration_min: 15
language: en
deck_type: tech-design
---

## 1. QR payment takes 2.3 seconds at p95 in peak hours
- p95 2.3 s, target 800 ms
- 70% of the time is in the call that looks up the limit
Visual: column chart of p50/p95 by hour
> Open with the figure; restate the SLA target that was committed.

## 2. ...
```

Conventions:

| Part | Syntax | Notes |
|---|---|---|
| Metadata | `---` front matter at the top of the file | `title`, `audience`, `goal`, `duration_min` required; `language`, `deck_type` recommended |
| Slide | `## <number>. <title>` | Numbered continuously from 1. The title is a **conclusion**, not a topic |
| Main points | `- ` at the start of a line | At most 5 points; sub-points `  - ` count toward the limit |
| Visual hint | `Visual: ...` | One line, describing the image/diagram/chart Canva has to build |
| What is said | `> ...` | Speaker notes; keep the detail here, do not cram it onto the slide |
| Missing data | `[need data: ...]` | The script counts them and reminds; nothing is sent to Canva while any remain |

The first slide is the title (session name, presenter, date). The last slide is **the next steps/decisions
to settle**, not an empty "Thank you".
