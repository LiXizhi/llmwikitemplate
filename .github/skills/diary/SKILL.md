---
name: diary
description: >-
  Co-write a personal diary entry through an iterative draft→merge→refine
  loop. Activate when the user gives a diary title and wants a draft, writes
  thoughts at the end of a diary file to be merged forward, says "write a
  diary / new diary / continue the diary", or asks to critique an entry.
---

# Diary Skill

A collaborative loop for writing entries in `notes/Diary/`. The human supplies
the title and the thinking; **you** supply the first scaffold, then keep merging
their words to the front and demoting your material to a terse reference tail.
The entry is *their* diary in *their* first-person voice — you are the editor,
never the author of the conclusions.

> **When to activate:** the user gives a diary title and asks for a draft; or
> writes new thoughts at the end of an existing diary file; or says "write a
> diary", "new diary", "continue the diary", "merge my thoughts"; or asks to
> critique the entry.

---

## The file

- **Location:** `notes/Diary/` (raw source, **git-ignored** unless the owner
  changes that — not the `_wiki/` mirror).
- **Filename:** `<YYYY.MM.DD> <Title>.md` — date **first** so the folder sorts
  chronologically, with **zero-padding** on month and day. Use today's date
  from the session context.
- **Shape of a finished entry:**
  ```
  # <Title>

  <YYYY.MM.DD>

  <body — THEIR thoughts, refined, in first person>

  ---

  *Reference — <one or two concise lines, position-only, with [[wikilinks]]>.*
  ```

---

## The loop

Each user turn is one iteration. **Always begin every iteration by re-reading
the entire file** — they edit it directly between turns, so your in-context
copy is stale.

### Step 1 — Draft from a title

When they give only a title and ask for a draft:

1. Search the wiki for grounding (`_wiki/`, relevant entities). Pull what they
   already believe so the draft sounds like them.
2. Write a structured scaffold in their first-person voice. Ground claims per
   `AGENTS.md`.
3. State plainly that it is **scaffolding to react to, not a finished view**.

### Step 2 — They write thoughts at the end

They append raw thinking to the bottom of the file. This is the signal to merge.

### Step 3 — Merge their thoughts to the front

1. **Their words become the body, at the front** — lightly edited for flow,
   never for substance. Their framing wins.
2. **Your earlier draft collapses into the Reference tail** — distilled to a
   few *position-only* lines with `[[wikilinks]]`.
3. Keep the title + date line at top, `---` separator before Reference.

### Step 4 — Iterate

Re-read the whole file every turn. Refine with them; keep it their voice.

### Step 5 — Critique (chat only)

When they ask for a critique, give it **in the conversation**, not inside the
diary file, unless they ask to fold a point in.

The loop ends when they say it's done.

---

## Rules

- **Their voice, their conclusions.** You scaffold, edit, and connect.
- **Reference = position only.** Terse pointers, not paragraphs.
- **Ground everything** (`AGENTS.md`).
- **Don't touch `_wiki/` automatically.** The diary is a raw source. Only after
  they say so, run the **ingest** workflow.
