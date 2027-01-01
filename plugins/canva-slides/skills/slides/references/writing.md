# Writing rules

Write like technical documentation: short, concrete, with numbers, no empty phrases.

## Each slide

- **One message.** The title states the conclusion: "Limit caching brings p95 down to 600 ms", not
  "Test results". Someone who reads only the titles still follows the story.
- **At most 5 points**, one line each (about 90 characters). No paragraphs on a slide; put the detail
  in the speaker notes (`> `).
- **Numbers with a unit and a point of comparison**: "2.3 s → 0.6 s (p95)", "18/24 issues Done". Amounts of money, user counts,
  transaction counts only when the source has them and the user agrees to take them outside.
- **Pictures over text** for flows, architecture, trends: write a `Visual:` with a concrete description (chart type,
  axes, the boxes and arrows). A diagram has about 7 boxes at most; more than that, split the slide.
- No emoji, no filler words ("very", "extremely", "incredibly"), no whole sentence in
  capitals.

## The whole deck

- Length: about 1 slide for 1–2 minutes of speaking. 10 minutes ≈ 6–10 slides.
- Thread: context → problem (with numbers) → solution/result → risks → what to settle.
- Last slide: the decision to settle or the next steps, with an owner and a date if the source has them.
- One deck, one language. A Vietnamese deck has full diacritics; technical terms (API, cache, p95, Sprint, PR),
  class names and issue keys stay as they are.
- People's names: only when needed (who owns a task), never an email or a phone number.

## Diagrams from technical documents

Canva does not draw Mermaid/PlantUML/C4. When the source has a diagram:

1. condense it to the boxes and relations the slide's message needs;
2. describe it in `Visual:` as "Mobile App → API Gateway → Payment Service → Core Banking";
3. if the user needs the exact original diagram: leave a blank space on that slide and remind them to insert the image in Canva.
