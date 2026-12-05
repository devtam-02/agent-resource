# Knowledge rules: how a note is written

## Types and templates

One template per type, in `08-System/Templates/` of each vault (copied there by `dev-cli --kb sync-templates`).
A note keeps the headings of its template, in the same order; a section with nothing to say stays, empty.

| Type | For | Template |
|---|---|---|
| `concept` | One idea, technique or technology explained | `Concept.md` |
| `research` | A question answered by comparing options, with sources | `Research.md` |
| `tutorial` | Steps to reach one result | `Tutorial.md` |
| `architecture` | How a system or a part of it is built | `Architecture.md` |
| `decision` | One decision: context, options, consequences, who decided | `Decision.md` |
| `troubleshooting` | One problem: symptom, cause, fix, how to recognise it | `Troubleshooting.md` |
| `project` | The starting point of a project (`Overview.md`) | `Project.md` |
| `daily` | What was done and learned in one day | `Daily.md` |
| `entity` | One thing other notes point to: a service, a table, a topic, an API, a job, a library, a system, a term | `Entity.md` |

## Properties

Checked against `schemas/note.schema.json` by `dev-cli --kb validate`.

| Property | Kind | Rule |
|---|---|---|
| `id` | text | `YYYYMMDDHHmmss`, given by dev-cli, never changed, unique in the vault |
| `title` | text | The same as the first heading |
| `type` | text | One of the nine types |
| `domain` | text | One field, lowercase with dashes (`database`, `kafka`); may wait while the note is a draft |
| `tags` | list | Lowercase, no spaces, no `#` (`[mariadb, deadlock]`); the technology, the problem, not the type again |
| `status` | text | `draft`, `review`, `published`, `archived`; changed by dev-cli, not by hand |
| `source` | list | Where the content comes from: public URL, book, file name, `[[note]]` |
| `created`, `updated` | date | `YYYY-MM-DD` |
| `project` | text | Only for a note of one project: the project's short name |
| `entity` | text | Only for type `entity`: `service`, `table`, `topic`, `api`, `job`, `library`, `system`, `term` |

## Writing

- **One note, one subject.** Before writing, search: when a note on the subject exists, propose a revising
  draft of it, not a second note.
- Write for the reader who opens the note in a year: what it is, when to use it, what goes wrong. Short
  sentences, concrete examples, the commands and code that were actually checked.
- State what is a fact (with its source) and what is a guess. An unanswered point goes to "Open Questions".
- Write in the language the user writes their notes in. Keep technical terms, names and code as they are.
- File name: the title in lowercase with dashes, no accents, no date (`mariadb-deadlock.md`); a daily note
  is its date (`2026-12-05.md`); a project's starting point is `Overview.md`.

## The knowledge graph

Every note is a node; a `[[wikilink]]` is an edge, and Obsidian shows the other direction as a backlink.
dev-cli reads the same links (`dev-cli --kb related <note>`).

- Link the first mention of anything that has, or deserves, its own note. Link to the note, not to a
  folder; write the link as Obsidian does (`[[mariadb-deadlock]]`, `[[mariadb-deadlock#Fix|the fix]]`).
- A note nothing links to and that links to nothing is an orphan: `validate` warns. Give a new note at
  least one link, usually in "Related Knowledge".
- **Named relations** go in a section called `Relations` (or `Quan hệ`), one line each:

  ```markdown
  ## Relations

  - calls: [[payment-service]]
  - uses-table: [[orders]]
  - publishes: [[order-created]]
  ```

  | Relation | Meaning | Read from the other side |
  |---|---|---|
  | `calls` | calls an API or a function of the target | called by |
  | `uses-table` | reads or writes the target table | used by |
  | `publishes` | sends messages to the target topic | published by |
  | `consumes` | receives messages from the target topic | consumed by |
  | `depends-on` | cannot work without the target | needed by |
  | `part-of` | belongs to the target | has part |
  | `related` | worth reading together | related |

  Write a relation once, on the note that does it; never write the reverse line on the target.
- A link to a note that does not exist yet is allowed in a draft only when the same batch of drafts creates
  that note; otherwise `validate` reports a broken link.

## Sources

- Every claim that is not the user's own experience has a source in `source` or in "References".
- Prefer the primary source (official documentation, the paper, the code) to a blog repeating it. Give the
  date read for a page that changes.
- Never give as a source something that was not read.
