---
name: wiki-graph
description: >-
  Rebuild the Obsidian-style wiki knowledge graph at _wiki/graph.html from
  current _wiki/**/*.md pages and [[wikilinks]]. Use when the user asks to
  rebuild the graph, refresh graph.html, regenerate the wiki graph view, or
  after a substantial ingest that adds/renames/removes wiki pages. Optionally
  copy the generated HTML to a public site if the brain has one configured.
---

# Wiki Graph

Zero-dependency static graph of this brain's `_wiki/` pages. Local output:
`_wiki/graph.html`.

> **When to activate:** "rebuild the graph", "refresh graph.html", "wiki graph",
> "regenerate knowledge graph", or after ingest that changes many pages/links.

---

## Rebuild (always do this)

From the repo root:

```bash
python .github/skills/wiki-graph/build_wiki_graph.py
```

Stdlib only. Prints page / unresolved / link counts and overwrites `_wiki/graph.html`.

Do **not** hand-edit `graph.html` — it is generated. Change the viewer in
`wiki_graph_template.html`, then rebuild.

---

## Optional publish

Rebuild is local-only. If this brain has a public site (the graph template's
`#site-home` link / `__SITE_HOME__`), **ask** before copying `_wiki/graph.html`
there. Never publish unless the user confirms.

---

## Local viewing

Open `_wiki/graph.html` in a browser. Relative note links are `notes/foo.md`
(next to the HTML). Repo-relative display is `_wiki/notes/foo.md`.
Markdown preview in the side panel needs HTTP (not `file://`).

---

## What the builder does

- Scans `_wiki/**/*.md`.
- Reads YAML frontmatter (`title`, `type`, `tags`, `updated`) and `[[wikilinks]]`
  (skips fenced/inline code).
- Embeds `{generated, nodes, edges}` into `wiki_graph_template.html`.
- Unresolved wikilinks become hollow nodes.

Default UI hides **index** and **log** types so the catalog hub does not collapse
the graph; they can be turned back on in Filters.

---

## Editing the viewer

Template: `.github/skills/wiki-graph/wiki_graph_template.html`

Keep it a **single HTML file, no CDN / npm**. Canvas + vanilla JS. Placeholder
in the template must stay exactly `/*__GRAPH_DATA__*/`.
