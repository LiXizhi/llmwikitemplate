#!/usr/bin/env python3
"""Scaffold a new LLM-wiki second brain from this template.

Usage (from the template repo root):
  python scripts/init_brain.py --name ZhangSanDocs --owner "张三" --kind personal --dest ../ZhangSanDocs
  python scripts/init_brain.py --name AcmeDocs --owner "Acme" --kind company --dest ./AcmeDocs
  python scripts/init_brain.py --name ZhangSanDocs --owner "张三" --in-place
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parents[1]

TOKENS = (
    "BRAIN_NAME",
    "OWNER",
    "OWNER_SLUG",
    "KIND",
    "INTERESTS",
    "AUDIENCE",
    "OWNER_CONTEXT",
    "DATE",
    "SITE_HOME",
)

MANIFEST = "scripts/template-files.json"

# Do not rewrite the installer or this script — they must stay generic.
SKIP_SUBSTITUTE_NAMES = {"LICENSE"}
SKIP_SUBSTITUTE_REL = {
    MANIFEST,
    "scripts/init_brain.py",
    "SKILL.md",
    ".github/skills/init-second-brain/SKILL.md",
}

TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".json",
    ".html",
    ".txt",
    ".yml",
    ".yaml",
    ".toml",
    ".example",
    ".gitignore",
    ".gitattributes",
    ".cmd",
    ".sh",
    ".ps1",
}


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def slugify(name: str) -> str:
    s = name.strip().replace(" ", "-")
    s = re.sub(r"[/\\]+", "-", s)
    ascii_part = re.sub(r"[^A-Za-z0-9_-]+", "", s)
    if ascii_part:
        return ascii_part.lower().strip("-_") or "brain"
    return "brain"


def validate_name(name: str) -> str:
    name = name.strip()
    if not name:
        die("brain name is required")
    if ".." in name or "/" in name or "\\" in name:
        die("brain name cannot contain path separators")
    return name


def default_dest(brain_name: str) -> Path:
    cwd = Path.cwd()
    return (cwd.parent if cwd == TEMPLATE_ROOT else cwd) / brain_name


def is_text_file(path: Path) -> bool:
    if path.name in {".gitignore", ".gitattributes"}:
        return True
    if path.suffix.lower() in TEXT_SUFFIXES:
        return True
    if path.name.endswith(".json.example"):
        return True
    return False


def checked_path(root: Path, rel: str) -> Path:
    path = root / rel
    if (not rel or Path(rel).is_absolute() or ".." in Path(rel).parts
            or ":" in rel or "\\" in rel or ".git" in Path(rel).parts
            or path.resolve() != path):
        die(f"unsafe or linked template path: {rel}")
    return path


def template_files(src: Path) -> list[str]:
    # An explicit release list also works in a downloaded archive without Git.
    manifest = checked_path(src, MANIFEST)
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    for rel, expected in entries.items():
        path = checked_path(src, rel)
        if not path.is_file():
            die(f"missing template file: {rel}")
        if expected:
            data = path.read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(data).hexdigest() != expected:
                die(f"customized seed or settings: {rel}. Use a fresh template.")
    return [MANIFEST, *entries]


def copy_template(src: Path, dest: Path, files: list[str]) -> None:
    for rel in files:
        target = checked_path(dest, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, target)


def substitute_tree(root: Path, files: list[str], mapping: dict[str, str]) -> int:
    n = 0
    for rel in files:
        path = root / rel
        if not path.is_file():
            continue
        if path.name in SKIP_SUBSTITUTE_NAMES or rel in SKIP_SUBSTITUTE_REL:
            continue
        if not is_text_file(path):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        new = text
        for key, val in mapping.items():
            new = new.replace(f"__{key}__", val)
        if new != text:
            path.write_text(new, encoding="utf-8")
            n += 1
    return n


def leftover_tokens(root: Path, files: list[str]) -> list[str]:
    pattern = re.compile(r"__(" + "|".join(TOKENS) + r")__")
    hits: list[str] = []
    for rel in files:
        path = root / rel
        if not path.is_file() or not is_text_file(path):
            continue
        if path.name in SKIP_SUBSTITUTE_NAMES or rel in SKIP_SUBSTITUTE_REL:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if pattern.search(text):
            hits.append(rel)
    return hits


def write_brain_readme(dest: Path, mapping: dict[str, str]) -> None:
    kind_cn = "个人" if mapping["KIND"] == "personal" else "企业/团队"
    (dest / "README.md").write_text(
        f"""# {mapping["BRAIN_NAME"]}

这是 **{mapping["OWNER"]}** 的{kind_cn}第二大脑（LLM wiki）。

- 知识入口：[`_wiki/index.md`](_wiki/index.md)
- 图谱：[`_wiki/graph.html`](_wiki/graph.html)
- AI 规则：[`AGENTS.md`](AGENTS.md)（Claude Code 读 [`CLAUDE.md`](CLAUDE.md)）

常用指令：

- 「我们关于 X 有哪些信息？」
- 「ingest <文件或链接>」
- 「rebuild the graph」
- 「同步知识」
- 「创建角色」/「恢复角色」/「设置定时任务」见 [Agent Teams](.github/skills/agent-teams/PORTABLE.md)
- 工作大脑请单独使用私有仓库。中国用户可选 Gitee，国际用户可选 GitHub。
- 「TODO」 / 「我的任务」（先配置 `.github/skills/personal-task-management/config.json`）
- 「rclone」 / 「同步到 Google Drive」

由 [LLMWikiTemplate](https://gitee.com/paracraft/llmwikitemplate) 于 {mapping["DATE"]} 初始化。
""",
        encoding="utf-8",
    )


def write_owner_entity(dest: Path, mapping: dict[str, str]) -> None:
    slug = mapping["OWNER_SLUG"]
    page = dest / "_wiki" / "entities" / f"{slug}.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        f"""---
title: {mapping["OWNER"]}
type: entity
tags: [owner]
sources: [AGENTS.md]
updated: {mapping["DATE"]}
---

# {mapping["OWNER"]}

Owner of this second brain (**{mapping["BRAIN_NAME"]}**). Kind: `{mapping["KIND"]}`.

Audience: {mapping["AUDIENCE"]}

Interests: {mapping["INTERESTS"]}
""",
        encoding="utf-8",
    )


def write_index(dest: Path, mapping: dict[str, str]) -> None:
    slug = mapping["OWNER_SLUG"]
    (dest / "_wiki" / "index.md").write_text(
        f"""---
title: Wiki Index
type: index
updated: {mapping["DATE"]}
---

# {mapping["BRAIN_NAME"]} — Index

Content catalog for this second brain. Every page is listed once with a
one-line summary, grouped by category. See [[log]] for history.

**Knowledge graph:** [graph.html](graph.html)

## Notes

- [[getting-started]] — how to use this brain (ingest / query / lint / sync).

## Concepts

- [[llm-wiki]] — three-layer LLM wiki schema this repo follows.

## Entities

- [[{slug}|{mapping["OWNER"]}]] — owner of **{mapping["BRAIN_NAME"]}**.

## Projects

*(none yet)*
""",
        encoding="utf-8",
    )


def append_log(dest: Path, mapping: dict[str, str]) -> None:
    log = dest / "_wiki" / "log.md"
    extra = (
        f"\n## [{mapping['DATE']}] init | {mapping['BRAIN_NAME']}\n\n"
        f"Initialized from [LLMWikiTemplate](https://gitee.com/paracraft/llmwikitemplate) "
        f"for **{mapping['OWNER']}** (`{mapping['KIND']}`).\n"
        f"Installed skills: init-second-brain, brain-sync, wiki-graph, docs-to-md, diary, venture-stress-test, dingtalk-cli, lark-cli, meeting-ingest, agent-teams, project-management, link-cloud-drive, backup-to-cloud-drive, rclone-sync.\n"
    )
    text = log.read_text(encoding="utf-8") if log.exists() else ""
    if extra.strip() not in text:
        log.write_text(text.rstrip() + extra + "\n", encoding="utf-8")


def maybe_add_peer(dest: Path, peer_name: str | None, peer_path: str | None) -> None:
    if not peer_name:
        return

    cfg_path = dest / ".github" / "skills" / "brain-sync" / "peers.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    key = slugify(peer_name)
    cfg.setdefault("peers", {})[key] = {
        "name": peer_name,
        "path": None,
        "remote": None,
        "interests": "",
        "audience": "",
        "sync": {"push": "manual", "pull": "manual"},
    }
    cfg_path.write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if peer_path:
        local = dest / ".github" / "skills" / "brain-sync" / "peers.local.json"
        local.write_text(
            json.dumps({"peers": {key: {"path": peer_path}}}, indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )


def git_init(dest: Path, files: list[str], brain_name: str, remote: str | None) -> None:
    subprocess.run(["git", "init"], cwd=dest, check=True)
    subprocess.run(["git", "add", "--", *files], cwd=dest, check=True)
    subprocess.run(
        ["git", "commit", "-m", f"wiki: init {brain_name} second brain"],
        cwd=dest,
        check=True,
    )
    if remote:
        subprocess.run(["git", "remote", "add", "origin", remote], cwd=dest, check=True)


def build_graph(dest: Path) -> None:
    script = dest / ".github" / "skills" / "wiki-graph" / "build_wiki_graph.py"
    if not script.is_file():
        return
    subprocess.run([sys.executable, str(script)], cwd=dest, check=False)


def dir_is_empty(path: Path) -> bool:
    if not path.exists():
        return True
    if not path.is_dir():
        return False
    return not any(path.iterdir())


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", required=True, help="Brain name (person or company)")
    ap.add_argument("--owner", help="Display name; default = --name")
    ap.add_argument("--kind", choices=["personal", "company"], default="personal")
    ap.add_argument("--dest", help="New workspace directory")
    ap.add_argument("--in-place", action="store_true", help="Personalize the current template clone")
    ap.add_argument("--interests", default="")
    ap.add_argument("--audience", default="")
    ap.add_argument("--context", default="")
    ap.add_argument("--site-home", default="#")
    ap.add_argument("--remote", default="")
    ap.add_argument("--peer-name", default="")
    ap.add_argument("--peer-path", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--from", dest="template", default=str(TEMPLATE_ROOT))
    return ap.parse_args()


def main() -> None:
    args = parse_args()
    brain_name = validate_name(args.name)
    owner = (args.owner or brain_name).strip()
    kind = args.kind
    interests = args.interests.strip() or (
        "everything the owner works on"
        if kind == "personal"
        else "product, tech, operations, and strategy relevant to the whole team"
    )
    audience = args.audience.strip() or (
        "the owner only (private)"
        if kind == "personal"
        else "all team members (company-internal)"
    )
    context = args.context.strip() or (
        f"{owner}'s personal knowledge workspace"
        if kind == "personal"
        else f"shared company/team knowledge workspace of {owner}"
    )
    site_home = (args.site_home or "#").strip() or "#"
    today = dt.date.today().isoformat()
    owner_slug = slugify(owner if re.search(r"[A-Za-z0-9]", owner) else brain_name)

    mapping = {
        "BRAIN_NAME": brain_name,
        "OWNER": owner,
        "OWNER_SLUG": owner_slug,
        "KIND": kind,
        "INTERESTS": interests,
        "AUDIENCE": audience,
        "OWNER_CONTEXT": context,
        "DATE": today,
        "SITE_HOME": site_home,
    }

    src = Path(args.template).resolve()
    if not (src / "AGENTS.md").is_file() or not (src / "scripts" / "init_brain.py").is_file():
        die(f"not a template root: {src}")

    files = template_files(src)
    if args.in_place:
        dest = src
        if dest == TEMPLATE_ROOT.resolve() and not args.force:
            die(
                "refusing --in-place on the canonical template checkout "
                f"({dest}). Clone it somewhere else, or pass --force."
            )
    else:
        dest = Path(args.dest).expanduser().resolve() if args.dest else default_dest(brain_name)
        if dest.exists() and not dir_is_empty(dest) and not args.force:
            die(f"destination is not empty: {dest} (pass --force to copy over existing files)")
        print(f"copying template -> {dest}")
        dest = dest.resolve()
        if dest == src or dest in src.parents:
            die("use a separate destination or --in-place")
        if (dest / ".git").exists() and not args.no_git:
            die("refusing to initialize Git over an existing repository")
        copy_template(src, dest, files)

    owner_file = f"_wiki/entities/{owner_slug}.md"
    checked_path(dest, owner_file)
    checked_path(dest, ".github/skills/brain-sync/peers.local.json")
    (dest / "_draft").mkdir(exist_ok=True)
    n = substitute_tree(dest, files, mapping)
    write_brain_readme(dest, mapping)
    write_owner_entity(dest, mapping)
    write_index(dest, mapping)
    append_log(dest, mapping)
    maybe_add_peer(dest, args.peer_name.strip() or None, args.peer_path.strip() or None)

    leftovers = leftover_tokens(dest, files)
    if leftovers:
        print("warning: leftover placeholders in:", file=sys.stderr)
        for rel in leftovers:
            print(f"  {rel}", file=sys.stderr)

    # A forced overlay may contain unrelated private pages. Do not embed
    # them in an automatically staged graph.
    if not any(p.relative_to(dest).as_posix() not in files + [owner_file]
               for p in (dest / "_wiki").rglob("*.md")):
        build_graph(dest)
    else:
        print("Skipped graph build: additional wiki pages require review.", file=sys.stderr)

    if not args.no_git and not args.in_place:
        git_init(dest, files + [owner_file], brain_name, args.remote.strip() or None)
    elif args.remote and args.in_place:
        subprocess.run(["git", "remote", "add", "origin", args.remote], cwd=dest, check=False)

    print(f"initialized {brain_name} at {dest}")
    print(f"substituted {n} files; owner slug={owner_slug}")
    print("next: open this folder as the workspace, then ingest sources")


if __name__ == "__main__":
    main()
