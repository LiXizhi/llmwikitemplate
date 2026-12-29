---
title: LLM wiki (second brain schema)
type: concept
tags: [schema, llm-wiki, second-brain]
sources:
  - https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
  - AGENTS.md
  - SKILL.md
updated: 2026-08-21
---

# LLM wiki

A git-backed knowledge repo designed so an LLM can maintain it. Origin:
[Karpathy's gist](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).

This template ships the same three layers used by personal brains (for
example a founder's private wiki) and company brains (a shared team wiki):

1. **Raw sources** — originals stay originals. Markdown mirrors live in `_docs/`.
2. **`_wiki/`** — the knowledge layer the AI writes: notes, entities, concepts,
   projects, plus `index.md` and an append-only `log.md`.
3. **`AGENTS.md` / `CLAUDE.md`** — whose brain this is, what it is interested
   in, and the operations (ingest, query, lint, sync).

Pages use YAML frontmatter, `[[wikilinks]]`, and `sources:` on every claim.
Conflicts are flagged, not silently overwritten.

## Distributed brains

Each brain is a git repo. The `brain-sync` skill copies **opt-in** wiki pages
(`share: [peer]`) to a peer, sanitized for that peer's audience. Raw dumps and
`notes/account/` never leave the origin brain.

Init a new brain with the public skill:
https://gitee.com/paracraft/llmwikitemplate/raw/master/SKILL.md
