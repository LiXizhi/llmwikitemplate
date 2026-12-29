#!/usr/bin/env python3
"""Build a self-contained Obsidian-like graph view for _wiki/.

Reads every markdown page under _wiki/, extracts frontmatter + [[wikilinks]],
and writes _wiki/graph.html (no external dependencies).

Usage:
    python .github/skills/wiki-graph/build_wiki_graph.py
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WIKI = ROOT / "_wiki"
OUT = WIKI / "graph.html"
TEMPLATE = Path(__file__).resolve().parent / "wiki_graph_template.html"

FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|([^\]]+))?\]\]")
HEADING_RE = re.compile(r"^#+\s+.*$", re.MULTILINE)
CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`]+`")


def parse_frontmatter(text: str) -> tuple[dict, str]:
    m = FM_RE.match(text)
    if not m:
        return {}, text
    raw = m.group(1)
    meta: dict = {}
    key = None
    list_acc: list[str] | None = None
    for line in raw.splitlines():
        if list_acc is not None:
            stripped = line.strip()
            if stripped.startswith("- "):
                list_acc.append(stripped[2:].strip().strip("'\""))
                continue
            meta[key] = list_acc
            list_acc = None
            key = None
        km = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if not km:
            continue
        key, val = km.group(1), km.group(2).strip()
        if val == "":
            list_acc = []
            continue
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            if not inner:
                meta[key] = []
            else:
                meta[key] = [p.strip().strip("'\"") for p in inner.split(",") if p.strip()]
        else:
            meta[key] = val.strip("'\"")
    if list_acc is not None and key:
        meta[key] = list_acc
    return meta, text[m.end() :]


def strip_md(text: str) -> str:
    text = CODE_FENCE_RE.sub(" ", text)
    text = INLINE_CODE_RE.sub(" ", text)
    text = HEADING_RE.sub(" ", text)
    text = WIKILINK_RE.sub(lambda m: (m.group(2) or m.group(1)).split("/")[-1], text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_~>`|#]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def first_paragraph(body: str) -> str:
    body = CODE_FENCE_RE.sub("", body)
    chunks = re.split(r"\n\s*\n", body.strip())
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk or chunk.startswith("#"):
            continue
        if chunk.startswith(">") or chunk.startswith("|") or chunk.startswith("- "):
            continue
        plain = strip_md(chunk)
        if len(plain) < 40:
            continue
        return plain[:420] + ("…" if len(plain) > 420 else "")
    plain = strip_md(body)
    return (plain[:420] + ("…" if len(plain) > 420 else "")) if plain else ""


def extract_links(body: str) -> list[tuple[str, str]]:
    body = CODE_FENCE_RE.sub("", body)
    body = INLINE_CODE_RE.sub("", body)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for m in WIKILINK_RE.finditer(body):
        target = m.group(1).strip().replace("\\", "/")
        alias = (m.group(2) or "").strip().replace("\\", "/")
        key = target + "|" + alias
        if not target or key in seen:
            continue
        seen.add(key)
        out.append((target, alias))
    return out


def folder_of(rel: Path) -> str:
    parts = rel.parts
    if len(parts) == 1:
        return "root"
    return parts[0]


def collect_pages() -> tuple[list[dict], dict[str, str]]:
    pages: list[dict] = []
    files = sorted(WIKI.rglob("*.md"))
    stem_ids: dict[str, list[str]] = {}
    for path in files:
        rel = path.relative_to(WIKI)
        text = path.read_text(encoding="utf-8", errors="replace")
        meta, body = parse_frontmatter(text)
        stem = path.stem
        folder = folder_of(rel)
        rel_id = str(rel.with_suffix("")).replace("\\", "/")
        page_type = str(meta.get("type") or folder.rstrip("s") or "note")
        if folder == "log-archive":
            page_type = "log"
        tags = meta.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        pages.append(
            {
                "id": rel_id,
                "slug": stem,
                "title": str(meta.get("title") or stem),
                "type": page_type,
                "folder": folder,
                "tags": tags,
                "path": str(rel).replace("\\", "/"),
                "updated": str(meta.get("updated") or ""),
                "summary": first_paragraph(body),
                "links": extract_links(body),
                "exists": True,
            }
        )
        stem_ids.setdefault(stem, []).append(rel_id)

    slug_to_id: dict[str, str] = {}
    for p in pages:
        slug_to_id[p["id"]] = p["id"]
        slug_to_id[p["path"]] = p["id"]
    for stem, ids in stem_ids.items():
        preferred = [i for i in ids if not i.startswith("log-archive/")]
        slug_to_id[stem] = (preferred or ids)[0]
    return pages, slug_to_id


def build_graph(pages: list[dict], slug_to_id: dict[str, str]) -> dict:
    by_id = {p["id"]: p for p in pages}
    unresolved: dict[str, dict] = {}
    edges: list[dict] = []
    seen_e: set[tuple[str, str]] = set()

    def resolve(target: str, alias: str) -> str:
        candidates = [target, target.split("/")[-1].replace(" ", "-")]
        if alias:
            candidates.append(alias)
            candidates.append(alias.split("/")[-1])
        for c in candidates:
            hit = slug_to_id.get(c) or slug_to_id.get(c.replace(" ", "-"))
            if hit:
                return hit
        return target.split("/")[-1].replace(" ", "-")

    for p in pages:
        resolved: list[str] = []
        seen_t: set[str] = set()
        for target, alias in p["links"]:
            dest = resolve(target, alias)
            if not dest:
                continue
            if dest not in by_id and dest not in unresolved:
                unresolved[dest] = {
                    "id": dest,
                    "slug": dest,
                    "title": dest,
                    "type": "unresolved",
                    "folder": "unresolved",
                    "tags": [],
                    "path": "",
                    "updated": "",
                    "summary": "Linked from other pages, but no wiki file exists yet.",
                    "links": [],
                    "exists": False,
                }
            if dest not in seen_t:
                seen_t.add(dest)
                resolved.append(dest)
            a, b = p["id"], dest
            key = (a, b)
            if key in seen_e or a == b:
                continue
            seen_e.add(key)
            edges.append({"from": a, "to": b})
        p["links"] = resolved

    nodes = pages + list(unresolved.values())
    return {
        "generated": date.today().isoformat(),
        "nodes": nodes,
        "edges": edges,
    }


def main() -> None:
    pages, slug_to_id = collect_pages()
    graph = build_graph(pages, slug_to_id)
    template = TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps(graph, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = template.replace("/*__GRAPH_DATA__*/", payload)
    OUT.write_text(html, encoding="utf-8")
    n_unres = sum(1 for n in graph["nodes"] if not n["exists"])
    print(
        f"Wrote {OUT.relative_to(ROOT)} — "
        f"{len(pages)} pages, {n_unres} unresolved, {len(graph['edges'])} links"
    )


if __name__ == "__main__":
    main()
