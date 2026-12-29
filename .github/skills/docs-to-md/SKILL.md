---
name: docs-to-md
description: >-
  Generate AI-searchable markdown versions of folders containing pptx, docx,
  xlsx files. Compares modification times to avoid re-generating unchanged
  files. Output syncs to _docs. Use when the user asks to index documents,
  generate markdown from office files, sync docs to _docs, or convert
  folders of pptx/docx/xlsx to markdown.
---

# Docs-to-Markdown Indexer Skill

Convert office documents (`.docx`, `.pptx`, `.xlsx`, `.xls`, `.csv`, `.txt`) in
one or more folders into AI-searchable Markdown files under a `_docs/` directory.

> **When to activate:** the user asks to index documents, generate markdown from
> office files, sync docs to `_docs`, make documents searchable, or convert
> folders of pptx/docx/xlsx to markdown.

---

## What it does

1. Recursively scans source folders for supported file types.
2. Compares modification times — only regenerates markdown when the source is
   newer (or the `.md` does not exist).
3. Extracts text into Markdown with YAML front matter (source path, mtime, size).
4. Mirrors folder structure under `_docs/`.
5. Writes `_docs/_index.md`.
6. Optionally cleans orphaned `.md` files (`--clean`).

---

## Setup

Python 3. Requires: `python-docx`, `openpyxl`, `python-pptx`. Optional: `xlrd`
for `.xls`.

```bash
pip install python-docx openpyxl python-pptx xlrd
```

---

## Quick start

From the brain repo root:

```bash
python .github/skills/docs-to-md/docs_to_md.py --output _docs path/to/folder

python .github/skills/docs-to-md/docs_to_md.py --output _docs --force path/to/folder
python .github/skills/docs-to-md/docs_to_md.py --output _docs --clean path/to/folder
python .github/skills/docs-to-md/docs_to_md.py --output _docs --dry-run path/to/folder
```

Default output (if `--output` is omitted) is `_docs/` at the brain repo root
when the script lives in `.github/skills/docs-to-md/`.

---

## Rules

1. **Never modifies source files** — only reads them and writes to `_docs/`.
2. Skips temp/lock files (`~$*`, `.~*`) and `.wpsonline`.
3. UTF-8 everywhere.
4. If a file fails to parse, log the error in its markdown and continue.
5. After a substantial index run, offer to **ingest** new/changed `_docs/`
   files into `_wiki/` per `AGENTS.md`.
