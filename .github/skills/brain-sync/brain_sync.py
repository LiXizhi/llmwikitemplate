#!/usr/bin/env python3
"""Mechanical helper for the brain-sync skill.

Generic knowledge-sync bookkeeping between LLM-brain git repos (repos that
follow the CLAUDE.md + `_wiki/` second-brain schema). This same script is
installed in every brain repo at `.github/skills/brain-sync/`. It computes
what needs pushing/pulling between *this* brain and its configured peers, and
records sync state. All *judgment* work (deciding what to share, sanitizing
content, folding pulled knowledge into pages) is done by the LLM per SKILL.md.

Usage (run from the brain repo root):
  python3 .github/skills/brain-sync/brain_sync.py status [--peer NAME] [--auto]
  python3 .github/skills/brain-sync/brain_sync.py mark-synced --peer NAME --pages P [P ...]
  python3 .github/skills/brain-sync/brain_sync.py mark-pulled --peer NAME

Config:
  peers.json        tracked — this brain's identity (`self`) + peer registry
  peers.local.json  gitignored — per-machine overrides (e.g. local `path` of a
                    peer repo on this computer); deep-merged over peers.json
State:
  state/<peer>.json tracked — per-page content hash at last push, peer repo
                    commit at last pull (so all maintainers/machines agree)
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
REPO_ROOT = SKILL_DIR.parents[2]  # .github/skills/brain-sync -> repo root
WIKI_DIR = REPO_ROOT / "_wiki"
STATE_DIR = SKILL_DIR / "state"


def load_config():
    cfg_file = SKILL_DIR / "peers.json"
    if not cfg_file.exists():
        sys.exit(f"missing config: {cfg_file}")
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    local = SKILL_DIR / "peers.local.json"
    if local.exists():
        overrides = json.loads(local.read_text(encoding="utf-8"))
        for name, fields in overrides.get("peers", {}).items():
            cfg.setdefault("peers", {}).setdefault(name, {}).update(fields)
        cfg.setdefault("self", {}).update(overrides.get("self", {}))
    return cfg


def state_path(peer):
    return STATE_DIR / f"{peer}.json"


def load_state(peer):
    p = state_path(peer)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"pushed": {}, "last_pulled_commit": None, "last_pulled_date": None}


def save_state(peer, state):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_path(peer).write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def sha256(path: Path):
    """Content hash of a page, with line endings normalised to LF.

    Normalising matters: with `core.autocrlf=true` (the Windows default) a fresh
    clone materialises every file with CRLF, so hashing raw bytes would make a
    whole checkout look "changed" against hashes recorded on an LF machine — and
    an auto/manual push would then rewrite the peer repo with no real content
    change. Hashing the normalised bytes makes Windows and macOS/Linux agree.
    """
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def frontmatter_field(text, field):
    """Naive YAML: return list value of `field:` (inline [a, b] or block list)."""
    m = FM_RE.match(text)
    if not m:
        return []
    fm = m.group(1)
    inline = re.search(rf"^{field}:\s*\[(.*?)\]\s*$", fm, re.MULTILINE)
    if inline:
        return [x.strip().strip("'\"") for x in inline.group(1).split(",") if x.strip()]
    block = re.search(rf"^{field}:\s*$((?:\n[ \t]+-[^\n]*)+)", fm, re.MULTILINE)
    if block:
        return [
            line.strip().lstrip("-").strip().strip("'\"")
            for line in block.group(1).strip().splitlines()
        ]
    scalar = re.search(rf"^{field}:\s*(\S.*)$", fm, re.MULTILINE)
    return [scalar.group(1).strip().strip("'\"")] if scalar else []


def shared_pages(peer):
    """All _wiki pages whose frontmatter `share:` includes this peer (or 'all')."""
    pages = {}
    for p in sorted(WIKI_DIR.rglob("*.md")):
        rel = p.relative_to(WIKI_DIR).as_posix()
        share = frontmatter_field(p.read_text(encoding="utf-8", errors="replace"), "share")
        if peer in share or "all" in share:
            pages[rel] = p
    return pages


def git(repo, *args):
    r = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True
    )
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: {r.stderr.strip()}")
    return r.stdout


def pull_worklist(self_name, peer_cfg, state):
    """Peer-repo _wiki files changed since last pull, excluding our own pushes."""
    path = peer_cfg.get("path")
    if not path:
        return None, ["peer has no local `path` on this machine — set it in peers.local.json"]
    repo = Path(path)
    if not (repo / ".git").exists():
        return None, [f"peer repo not found or not a git repo: {repo}"]
    try:
        head = git(repo, "rev-parse", "HEAD").strip()
    except RuntimeError:
        return "(no commits yet)", []
    last = state.get("last_pulled_commit")
    if last == head:
        return head, []
    rng = f"{last}..HEAD" if last else "HEAD"
    try:
        out = git(repo, "log", "--name-only", "--pretty=format:", rng, "--", "_wiki/")
    except RuntimeError:
        # last commit unknown (e.g. history rewritten) — fall back to full listing
        out = git(repo, "ls-files", "_wiki/")
    changed = sorted({f for f in out.splitlines() if f.strip().endswith(".md")})
    items = []
    for f in changed:
        fp = repo / f
        if not fp.exists():
            items.append(f"{f}  (deleted in peer repo)")
            continue
        origin = frontmatter_field(
            fp.read_text(encoding="utf-8", errors="replace"), "synced_from"
        )
        if any(o.split("/")[0] == self_name for o in origin):
            continue  # our own pushed page — nothing to pull
        items.append(f)
    return head, items


def cmd_status(args):
    cfg = load_config()
    self_name = cfg.get("self", {}).get("name", REPO_ROOT.name)
    peers = cfg.get("peers", {})
    names = [args.peer] if args.peer else list(peers)
    if args.peer and args.peer not in peers:
        sys.exit(f"unknown peer: {args.peer} (known: {', '.join(peers)})")
    print(f"self: {self_name} — {cfg.get('self', {}).get('description', '')}")
    for name in names:
        pcfg = peers[name]
        state = load_state(name)
        print(f"\n=== peer: {name} ({pcfg.get('name', name)}) -> {pcfg.get('path')}")
        print(f"    interests: {pcfg.get('interests', '(none declared)')}")
        policy = pcfg.get("sync", {})
        print(f"    policy: push={policy.get('push', 'manual')}, pull={policy.get('pull', 'manual')}")

        pages = shared_pages(name)
        to_push = []
        for rel, p in pages.items():
            h = sha256(p)
            if state["pushed"].get(rel, {}).get("hash") != h:
                to_push.append(rel)
        gone = [rel for rel in state["pushed"] if rel not in pages]

        print(f"\n  PUSH — shared pages: {len(pages)}, needing push: {len(to_push)}")
        for rel in to_push:
            prev = "update" if rel in state["pushed"] else "NEW (needs full sanitization review)"
            print(f"    * _wiki/{rel}  [{prev}]")
        for rel in gone:
            print(f"    ! _wiki/{rel} was pushed before but is no longer shared/exists"
                  f" — consider removing it from the peer repo (then mark-synced will forget it)")

        head, items = pull_worklist(self_name, pcfg, state)
        if head is None:
            print(f"\n  PULL — ERROR: {items[0]}")
        else:
            print(f"\n  PULL — last pulled: {state.get('last_pulled_commit') or '(never)'}"
                  f" ({state.get('last_pulled_date') or '-'}), peer HEAD: {head[:12]}")
            print(f"         files changed by others since last pull: {len(items)}")
            for f in items:
                print(f"    * {f}")


def _require_peer(cfg, name):
    if name not in cfg.get("peers", {}):
        sys.exit(f"unknown peer: {name} (known: {', '.join(cfg.get('peers', {}))})")


def cmd_mark_synced(args):
    cfg = load_config()
    _require_peer(cfg, args.peer)
    docs = SKILL_DIR / "project-docs.json"
    if docs.exists():
        import project_docs
        config = project_docs.load_config(docs)
        if config["repositories"] and config["peer"] == args.peer:
            target = Path(cfg["peers"][args.peer].get("path") or "")
            if not target.is_absolute() or not (target / ".git").exists():
                sys.exit("Configure an existing peer checkout first")
            preview = project_docs.synchronize(config, target.resolve())
            if (preview["actions"] or preview["generated_changed"] or preview["wiki_changed"]
                    or any("conflict" in i["reason"] for i in preview["issues"])):
                sys.exit("Pending project documents or conflicts. Review project_docs.py --peer " + args.peer)
    state = load_state(args.peer)
    today = date.today().isoformat()
    for page in args.pages:
        rel = page.replace("\\", "/")
        rel = rel[len("_wiki/"):] if rel.startswith("_wiki/") else rel
        p = WIKI_DIR / rel
        if p.exists():
            state["pushed"][rel] = {"hash": sha256(p), "date": today}
            print(f"marked synced: _wiki/{rel}")
        elif rel in state["pushed"]:
            del state["pushed"][rel]
            print(f"forgot deleted page: _wiki/{rel}")
        else:
            print(f"warning: no such page: _wiki/{rel}", file=sys.stderr)
    save_state(args.peer, state)


def cmd_mark_pulled(args):
    cfg = load_config()
    _require_peer(cfg, args.peer)
    path = cfg["peers"][args.peer].get("path")
    if not path:
        sys.exit("peer has no local `path` on this machine — set it in peers.local.json")
    state = load_state(args.peer)
    head = git(Path(path), "rev-parse", "HEAD").strip()
    state["last_pulled_commit"] = head
    state["last_pulled_date"] = date.today().isoformat()
    save_state(args.peer, state)
    print(f"marked pulled: {args.peer} @ {head[:12]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("status", help="show push/pull worklist per peer")
    s.add_argument("--peer")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("mark-synced", help="record pushed pages' hashes")
    s.add_argument("--peer", required=True)
    s.add_argument("--pages", nargs="+", required=True)
    s.set_defaults(func=cmd_mark_synced)

    s = sub.add_parser("mark-pulled", help="record peer repo HEAD as pulled")
    s.add_argument("--peer", required=True)
    s.set_defaults(func=cmd_mark_pulled)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
