#!/usr/bin/env python3
"""Mechanical helper for the fork-brain skill.

Fork a personal second-brain git repo from the current (usually company) brain,
then align `_wiki/` from the upstream checkout. Judgment — whose brain, what
to say it will carry, rewriting AGENTS.md — stays in SKILL.md.

Run from the *source* brain root for plan/create; from the *personal* brain
root for align.

  python .github/skills/fork-brain/fork_brain.py plan --name ZhangSanDocs --owner "张三" --dest ../ZhangSanDocs
  python .github/skills/fork-brain/fork_brain.py create --name ZhangSanDocs --owner "张三" --dest ../ZhangSanDocs --yes
  python .github/skills/fork-brain/fork_brain.py align
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
REPO_ROOT = SKILL_DIR.parents[2]
TODAY = date.today().isoformat()

FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
COMMENT_HEADINGS = ("## Team comments", "## Personal comments")
SKIP_ALIGN = {"log.md"}  # index.md is merged, not skipped

# After clone, drop other people's live AgentTeams roster if present.
AGENT_JSON_CANDIDATES = (
    Path(".github/skills/AgentTeams/agents.json"),
    Path(".github/skills/agent-teams/agents.json"),
)


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
    )
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed in {repo}: {r.stderr.strip()}")
    return r


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def source_identity() -> dict:
    peers = load_json(REPO_ROOT / ".github/skills/brain-sync/peers.json", {}) or {}
    self = peers.get("self") or {}
    name = self.get("name") or REPO_ROOT.name
    r = git(REPO_ROOT, "remote", "get-url", "origin", check=False)
    remote = r.stdout.strip() if r.returncode == 0 else None
    return {
        "name": name,
        "owner": self.get("owner") or "",
        "description": self.get("description") or "",
        "interests": self.get("interests") or "",
        "remote": remote,
        "path": str(REPO_ROOT).replace("\\", "/"),
    }


def looks_personal(ident: dict) -> bool:
    blob = " ".join(
        str(ident.get(k) or "") for k in ("description", "owner", "interests")
    ).lower()
    return any(
        x in blob
        for x in ("founder-private", "personal", "私人", "个人第二大脑", "owner-only")
    )


def print_payload(ident: dict, name: str, owner: str, dest: Path) -> None:
    print(f"上游大脑: {ident['name']}  ({ident['path']})")
    print(f"新大脑:   {name} / {owner}")
    print(f"本地路径: {dest}")
    if looks_personal(ident):
        print(
            "\n[!] 当前仓看起来像私人脑。通常应从公司大脑 fork。"
            " 请向用户确认上游是否选对。\n"
        )
    print("会携带:")
    print("  - _wiki/ 全部知识页（公司内部知识，不是公开站）")
    print("  - AGENTS.md / CLAUDE.md（随后改成此人身份）")
    print("  - .github/skills/ 工作流（brain-sync、fork-brain、钉钉/飞书路由等）")
    print("  - 上游登记: peers.json role=upstream, pull=auto, push=manual")
    print("不会携带:")
    print("  - notes/account/、密钥、token、密码（gitignored，clone 带不走）")
    print("  - 日记原文、薪酬、人事评价（上游本就不该有）")
    print("  - 向上游 push 的权限（upstream 只拉）")
    print("  - 他人 AgentTeams 花名册（create 后换成空表）")
    print("之后:")
    print("  - 个人脑 = 公司 wiki 超集；对齐用 fork-brain align + brain-sync")
    print("  - 回推公司必须 share: [upstream] 并按 brain-sync 去敏")
    print("  - create 完成后问：有无 WPS / OneDrive / Google Drive 个人内容，要不要 mount")


def cmd_plan(args) -> None:
    ident = source_identity()
    dest = Path(args.dest).expanduser().resolve()
    print_payload(ident, args.name, args.owner, dest)
    print("\n未加 --yes 的 create 不会写盘。先得到用户同意。")


def empty_agents_json(path: Path) -> None:
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = {}
    if isinstance(data, dict):
        if "agents" in data:
            data["agents"] = []
        elif "team" in data:
            data["team"] = []
        else:
            data = {"agents": []}
    else:
        data = {"agents": []}
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"cleared AgentTeams roster: {path.as_posix()}")


def insert_fm_fields(text: str, fields: dict[str, str]) -> str:
    m = FM_RE.match(text)
    if not m:
        lines = "\n".join(f"{k}: {v}" for k, v in fields.items())
        return f"---\n{lines}\n---\n{text}"
    fm = m.group(1)
    for key, val in fields.items():
        if re.search(rf"^{re.escape(key)}:", fm, re.MULTILINE):
            continue
        fm = fm.rstrip() + f"\n{key}: {val}"
    return f"---\n{fm}\n---\n{text[m.end():]}"


def drop_share(text: str) -> str:
    m = FM_RE.match(text)
    if not m:
        return text
    fm = m.group(1)
    lines = fm.splitlines()
    out = []
    skip_list = False
    for line in lines:
        if skip_list:
            if re.match(r"^\s+- ", line) or (line.startswith(" ") and line.strip()):
                continue
            skip_list = False
        if re.match(r"^share:\s*$", line):
            skip_list = True
            continue
        if re.match(r"^share:\s*", line):
            continue
        out.append(line)
    return f"---\n{chr(10).join(out)}\n---\n{text[m.end():]}"


def stamp_wiki(dest: Path, upstream_name: str) -> int:
    wiki = dest / "_wiki"
    if not wiki.exists():
        return 0
    n = 0
    for p in wiki.rglob("*.md"):
        rel = p.relative_to(wiki).as_posix()
        if rel in ("log.md",):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        text = drop_share(text)
        if re.search(r"^synced_from:", text, re.MULTILINE):
            p.write_text(text, encoding="utf-8", newline="\n")
            n += 1
            continue
        text = insert_fm_fields(
            text,
            {
                "synced_from": f"{upstream_name}/_wiki/{rel}",
                "synced": TODAY,
            },
        )
        p.write_text(text, encoding="utf-8", newline="\n")
        n += 1
    return n


def write_peers(dest: Path, ident: dict, name: str, owner: str) -> None:
    skill = dest / ".github/skills/brain-sync"
    skill.mkdir(parents=True, exist_ok=True)
    dump_json(
        skill / "peers.json",
        {
            "self": {
                "name": name,
                "owner": owner,
                "description": f"{owner}'s personal second brain — private superset of {ident['name']}",
                "interests": f"all of {ident['name']} wiki, plus the owner's personal notes and projects",
            },
            "peers": {
                "upstream": {
                    "name": ident["name"],
                    "role": "upstream",
                    "path": None,
                    "remote": None,
                    "interests": f"all company wiki — {name} is a superset",
                    "audience": "company-internal (sanitized when pushing back)",
                    "sync": {"push": "manual", "pull": "auto"},
                }
            },
        },
    )
    dump_json(
        skill / "peers.local.json",
        {"peers": {"upstream": {"path": ident["path"], "remote": ident.get("remote")}}},
    )
    state_dir = skill / "state"
    if state_dir.exists():
        for p in state_dir.glob("*.json"):
            p.unlink()
    state_dir.mkdir(exist_ok=True)
    (state_dir / ".gitkeep").write_text("", encoding="utf-8")
    dump_json(
        dest / ".github/skills/fork-brain/fork.json",
        {
            "forked_from": ident["name"],
            "name": name,
            "owner": owner,
            "forked": TODAY,
        },
    )


def cmd_create(args) -> None:
    if not args.yes:
        sys.exit("refusing to write: pass --yes after the user agrees (see SKILL.md interview)")
    dest = Path(args.dest).expanduser().resolve()
    if dest.exists():
        sys.exit(f"dest already exists: {dest}")
    ident = source_identity()
    print_payload(ident, args.name, args.owner, dest)
    print("\ncloning…")
    r = subprocess.run(
        ["git", "clone", "--", str(REPO_ROOT), str(dest)],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        sys.exit(f"git clone failed: {r.stderr.strip()}")
    git(dest, "remote", "rename", "origin", "upstream", check=False)
    # Block accidental pushes to the company repo.
    git(dest, "remote", "set-url", "--push", "upstream", "DO-NOT-PUSH-TO-UPSTREAM")
    if ident.get("remote"):
        git(dest, "remote", "set-url", "upstream", ident["remote"])
        git(dest, "remote", "set-url", "--push", "upstream", "DO-NOT-PUSH-TO-UPSTREAM")
    write_peers(dest, ident, args.name, args.owner)
    for rel in AGENT_JSON_CANDIDATES:
        empty_agents_json(dest / rel)
    n = stamp_wiki(dest, ident["name"])
    print(f"stamped synced_from on {n} wiki pages that lacked it")
    print(f"\ncreated {dest}")
    print("Next: rewrite AGENTS.md + README for this owner, first commit, never git push upstream.")
    print("Then ask: WPS / OneDrive / Google Drive personal folders to mount?")
    print("  If dest lacks link-cloud-drive, copy generic skills from ../llmwikitemplate.")
    print("  Do not create junctions/symlinks until the user says yes.")


def split_comments(text: str) -> tuple[str, str]:
    body, comments = text, ""
    for heading in COMMENT_HEADINGS:
        marker = "\n" + heading
        i = body.find(marker)
        if i != -1:
            comments = body[i:] + comments
            body = body[:i]
    return body, comments


def merge_index(local: str, upstream: str) -> str:
    local_lines = local.splitlines()
    have = {ln.strip() for ln in local_lines if ln.strip().startswith("- [[")}
    extra = []
    for ln in upstream.splitlines():
        s = ln.strip()
        if s.startswith("- [[") and s not in have:
            extra.append(ln)
    if not extra:
        return local
    out = list(local_lines)
    insert_at = len(out)
    for i, ln in enumerate(out):
        if ln.startswith("## Updated") or ln.startswith("## Write-this-later"):
            insert_at = i
            break
    out[insert_at:insert_at] = extra + [""]
    return "\n".join(out).rstrip() + "\n"


def cmd_align(args) -> None:
    dest = Path(args.dest).expanduser().resolve() if args.dest else REPO_ROOT
    peers = load_json(dest / ".github/skills/brain-sync/peers.json", {}) or {}
    local = load_json(dest / ".github/skills/brain-sync/peers.local.json", {}) or {}
    pcfg = (peers.get("peers") or {}).get("upstream") or {}
    pcfg.update((local.get("peers") or {}).get("upstream") or {})
    up_path = pcfg.get("path")
    up_name = pcfg.get("name") or "upstream"
    if not up_path:
        sys.exit("no upstream.path — set peers.local.json peers.upstream.path")
    upstream = Path(up_path)
    src_wiki = upstream / "_wiki"
    dst_wiki = dest / "_wiki"
    if not src_wiki.is_dir():
        sys.exit(f"upstream wiki missing: {src_wiki}")
    if (upstream / ".git").exists():
        git(upstream, "pull", "--rebase", check=False)
    copied, skipped, conflicts = 0, 0, []
    for p in sorted(src_wiki.rglob("*.md")):
        rel = p.relative_to(src_wiki).as_posix()
        if rel in SKIP_ALIGN:
            continue
        src_text = p.read_text(encoding="utf-8", errors="replace")
        dst = dst_wiki / rel
        if rel == "index.md" and dst.exists():
            merged = merge_index(
                dst.read_text(encoding="utf-8", errors="replace"), src_text
            )
            dst.write_text(merged, encoding="utf-8", newline="\n")
            copied += 1
            continue
        if dst.exists():
            old = dst.read_text(encoding="utf-8", errors="replace")
            has_origin = bool(re.search(r"^synced_from:", old, re.MULTILINE))
            if not has_origin:
                conflicts.append(rel)
                skipped += 1
                continue
            _, comments = split_comments(old)
            new = drop_share(src_text)
            if comments:
                new = new.rstrip() + "\n" + comments.lstrip("\n")
                if not new.endswith("\n"):
                    new += "\n"
            dst.write_text(new, encoding="utf-8", newline="\n")
            copied += 1
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            new = drop_share(src_text)
            if not re.search(r"^synced_from:", new, re.MULTILINE):
                new = insert_fm_fields(
                    new,
                    {
                        "synced_from": f"{up_name}/_wiki/{rel}",
                        "synced": TODAY,
                    },
                )
            dst.write_text(new, encoding="utf-8", newline="\n")
            copied += 1
    print(f"aligned from {up_name} ({upstream})")
    print(f"  copied/updated: {copied}")
    print(f"  skipped private-local: {skipped}")
    for rel in conflicts:
        print(f"  ! conflict (local page has no synced_from): _wiki/{rel}")
    print("Next: brain_sync.py status --peer upstream, then mark-pulled; append _wiki/log.md.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_id(p):
        p.add_argument("--name", required=True, help="brain repo name, e.g. ZhangSanDocs")
        p.add_argument("--owner", required=True, help="person's name")
        p.add_argument("--dest", required=True, help="local path for the new brain")

    s = sub.add_parser("plan", help="print what the fork will carry; no writes")
    add_id(s)
    s.set_defaults(func=cmd_plan)

    s = sub.add_parser("create", help="clone + wire upstream; requires --yes")
    add_id(s)
    s.add_argument("--yes", action="store_true", help="user already agreed after the interview")
    s.set_defaults(func=cmd_create)

    s = sub.add_parser("align", help="mirror upstream _wiki/ into this personal brain")
    s.add_argument("--dest", help="personal brain root (default: current repo)")
    s.set_defaults(func=cmd_align)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
