#!/usr/bin/env python3
"""rclone registered local folders to/from Google Drive or OneDrive.

Folders live in folders.json (same directory). Direction defaults to push
(local -> remote). Default transfer is rclone copy (additive). --delete
switches to rclone sync (exact mirror). --bisync is bidirectional and
must be requested explicitly.

Usage:
  py rclone_sync.py --list
  py rclone_sync.py --status
  py rclone_sync.py --setup [gdrive|onedrive]
  py rclone_sync.py <folder> [--dry-run] [--push|--pull|--bisync] [--delete]
  py rclone_sync.py <folder> --max-age 1y --order-by modtime,descending
  py rclone_sync.py --all [--dry-run]
  py rclone_sync.py --local PATH --remote REMOTE:PATH --push [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
DEFAULT_CONFIG = os.path.join(SCRIPT_DIR, "folders.json")

REMOTE_TYPES = {
    "gdrive": "drive",
    "onedrive": "onedrive",
}

DEFAULT_EXCLUDES = [
    ".git/**",
    "account/**",
    "notes/account/**",
    "~$*",
    ".~*",
    "desktop.ini",
    "Thumbs.db",
    ".DS_Store",
]

WIN_RCLONE_CANDIDATES = [
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\rclone.exe"),
    os.path.expandvars(r"%ProgramFiles%\rclone\rclone.exe"),
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\rclone\rclone.exe"),
]


def _winget_rclone() -> str | None:
    root = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages")
    if not os.path.isdir(root):
        return None
    for dirpath, _dirnames, filenames in os.walk(root):
        if "rclone.exe" in filenames:
            return os.path.join(dirpath, "rclone.exe")
    return None


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def native_path(path: str) -> str:
    """Translate a configured /mnt/<drive>/ path for native Windows tools."""
    if os.name == "nt" and path.startswith("/mnt/") and len(path) > 6 and path[6] == "/":
        return f"{path[5]}:{path[6:]}"
    return path


def resolve_local(path: str) -> str:
    path = native_path(path)
    if os.path.isabs(path):
        return os.path.normpath(path)
    return os.path.normpath(os.path.join(REPO_ROOT, path))


def load_registry(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        die(f"folders.json must be an object: {path}")
    return data


def find_rclone() -> str | None:
    exe = shutil.which("rclone") or shutil.which("rclone.exe")
    if exe:
        return exe
    if os.name == "nt":
        for candidate in WIN_RCLONE_CANDIDATES:
            if candidate and os.path.isfile(candidate):
                return candidate
        found = _winget_rclone()
        if found:
            return found
    return None


def run(cmd: list[str], check: bool = False, capture: bool = True) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}")
    r = subprocess.run(cmd, text=True, capture_output=capture)
    if capture:
        if r.stdout and r.stdout.strip():
            print(r.stdout.rstrip())
        if r.stderr and r.stderr.strip():
            print(r.stderr.rstrip(), file=sys.stderr)
    if check and r.returncode != 0:
        die(f"command failed ({r.returncode}): {' '.join(cmd)}")
    return r


def list_remotes(rclone: str) -> list[str]:
    r = subprocess.run([rclone, "listremotes"], text=True, capture_output=True)
    if r.returncode != 0:
        die("rclone listremotes failed:\n" + (r.stderr or r.stdout or ""))
    return [line.strip().rstrip(":") for line in r.stdout.splitlines() if line.strip()]


def remote_name(spec: str) -> str:
    if ":" not in spec:
        die(f"remote path must look like remote:path, got {spec!r}")
    return spec.split(":", 1)[0]


def is_account_path(path: str) -> bool:
    norm = os.path.normpath(path).replace("\\", "/").rstrip("/").lower()
    return norm.endswith("/account") or norm.endswith("\\account") or "/notes/account" in norm


def print_registry(registry: dict) -> None:
    if not registry:
        print("No folders registered yet. Edit folders.json (see folders.example.json).")
        return
    print("Registered folders:")
    for name, entry in sorted(registry.items()):
        enabled = "" if entry.get("enabled", True) else "  [disabled]"
        print(
            f"  - {name}: {entry.get('local')}  <=>  {entry.get('remote')}  "
            f"({entry.get('direction', 'push')}){enabled}"
        )


def install_rclone() -> str:
    if os.name == "nt":
        winget = shutil.which("winget")
        if not winget:
            die(
                "rclone is not installed and winget was not found. "
                "Install from https://rclone.org/downloads/ then re-run --setup."
            )
        print("Installing rclone via winget…")
        run([
            winget, "install", "--id", "Rclone.Rclone", "-e",
            "--disable-interactivity",
            "--accept-package-agreements",
            "--accept-source-agreements",
        ], capture=False)
    else:
        if shutil.which("apt-get") and os.geteuid() == 0:
            run(["apt-get", "update"], check=True, capture=False)
            run(["apt-get", "install", "-y", "rclone"], check=True, capture=False)
        else:
            die(
                "rclone is not installed. On Debian/Ubuntu: sudo apt-get install rclone\n"
                "Or: curl https://rclone.org/install.sh | sudo bash"
            )
    rclone = find_rclone()
    if not rclone:
        die(
            "rclone installed but not on PATH. Open a new terminal, or add it to PATH, then re-run --status."
        )
    return rclone


def setup_remote(rclone: str, name: str) -> None:
    if name not in REMOTE_TYPES:
        die(f"unknown remote {name!r}. Known: {', '.join(REMOTE_TYPES)}")
    existing = list_remotes(rclone)
    if name in existing:
        print(f"Remote {name}: already configured.")
        return
    backend = REMOTE_TYPES[name]
    print()
    print(f"Creating rclone remote {name!r} (type={backend}).")
    print("A browser window should open so you can sign in. Complete the login,")
    print("then return here. If nothing opens, run this yourself in a terminal:")
    print(f"  {rclone} config create {name} {backend}")
    print()
    r = run([rclone, "config", "create", name, backend], capture=False)
    if r.returncode != 0:
        die(
            f"could not create remote {name!r}. Run interactively:\n"
            f"  {rclone} config\n"
            f"and add a {backend} remote named {name}."
        )
    if name not in list_remotes(rclone):
        die(f"remote {name!r} still missing after config create. Finish setup with: {rclone} config")
    print(f"Remote {name}: created.")


def status(rclone: str | None, registry: dict) -> None:
    if not rclone:
        print("rclone: NOT installed")
        print("Run: py .github/skills/rclone-sync/rclone_sync.py --setup")
        return
    run([rclone, "version"])
    remotes = list_remotes(rclone)
    print("Configured remotes:", ", ".join(remotes) if remotes else "(none)")
    needed = sorted({remote_name(e["remote"]) for e in registry.values() if e.get("remote")})
    missing = [n for n in needed if n not in remotes]
    if missing:
        print("Missing remotes used by folders.json:", ", ".join(missing))
        print(f"Run: py .github/skills/rclone-sync/rclone_sync.py --setup {' '.join(missing)}")
    else:
        print("All remotes used by folders.json are configured.")
    print()
    print_registry(registry)


def exclude_flags(extra: list[str] | None) -> list[str]:
    flags: list[str] = []
    seen: set[str] = set()
    for pattern in DEFAULT_EXCLUDES + (extra or []):
        if pattern in seen:
            continue
        seen.add(pattern)
        flags.extend(["--exclude", pattern])
    return flags


def transfer(
    rclone: str,
    local: str,
    remote: str,
    direction: str,
    dry_run: bool,
    delete: bool,
    resync: bool,
    extra_exclude: list[str] | None,
    quiet: bool,
    max_age: str | None = None,
    order_by: str | None = None,
) -> int:
    if direction not in ("push", "pull", "bisync"):
        die(f"direction must be push, pull, or bisync (got {direction!r})")
    if is_account_path(local):
        die(f"refusing to touch credential folder: {local}")

    src, dst = (local, remote) if direction == "push" else (remote, local)
    if direction == "bisync":
        src, dst = local, remote

    if direction != "push" and not os.path.isdir(local):
        os.makedirs(local, exist_ok=True)

    if direction == "push" and not os.path.isdir(local):
        die(f"local folder does not exist: {local}")

    mode = "rclone sync (mirror, deletes extras on dest)" if delete else "rclone copy (additive)"
    if direction == "bisync":
        mode = "rclone bisync (bidirectional)"
        if delete:
            die("--delete does not apply to --bisync")

    print(f"Transfer: {direction}")
    print(f"  local  : {local}")
    print(f"  remote : {remote}")
    print(f"  mode   : {mode}")
    if dry_run:
        print("  (dry run — no files will be written)")
    print()

    cmd = [rclone]
    if direction == "bisync":
        cmd += ["bisync", local, remote]
        if resync:
            cmd.append("--resync")
    else:
        cmd += ["sync" if delete else "copy", src, dst]

    cmd += exclude_flags(extra_exclude)
    cmd += ["--modify-window", "2s"]
    if max_age:
        cmd += ["--max-age", max_age]
        print(f"  max-age: {max_age} (skip older files)")
    if order_by:
        cmd += ["--order-by", order_by]
        print(f"  order-by: {order_by}")
    if not quiet:
        cmd += ["-v", "--stats-one-line"]
    if dry_run:
        cmd.append("--dry-run")

    r = run(cmd, capture=False)
    return r.returncode


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", help="name registered in folders.json")
    ap.add_argument("-n", "--dry-run", action="store_true", help="show what would change; write nothing")
    ap.add_argument("--list", action="store_true", help="list registered folders and exit")
    ap.add_argument("--status", action="store_true", help="rclone version, remotes, registry")
    ap.add_argument("--setup", nargs="*", metavar="REMOTE", help="install rclone and create remotes (gdrive, onedrive)")
    ap.add_argument("--all", action="store_true", help="run every enabled folder in folders.json")
    ap.add_argument("--push", action="store_true", help="local -> remote (overrides folders.json)")
    ap.add_argument("--pull", action="store_true", help="remote -> local (overrides folders.json)")
    ap.add_argument("--bisync", action="store_true", help="bidirectional rclone bisync (explicit only)")
    ap.add_argument("--delete", action="store_true", help="exact mirror: rclone sync (deletes extras on dest)")
    ap.add_argument("--resync", action="store_true", help="first-time bisync: pass --resync")
    ap.add_argument("--local", help="one-shot local path (skip folders.json)")
    ap.add_argument("--remote", help="one-shot remote:path (skip folders.json)")
    ap.add_argument("-q", "--quiet", action="store_true", help="less rclone chatter")
    ap.add_argument("--max-age", help="only transfer files younger than this (e.g. 180d, 1y)")
    ap.add_argument("--order-by", help="rclone transfer order (e.g. modtime,descending)")
    ap.add_argument("--config", default=DEFAULT_CONFIG, help="path to folders.json")
    return ap.parse_args()


def direction_from_args(args: argparse.Namespace, default: str = "push") -> str:
    flags = [name for name, on in (("push", args.push), ("pull", args.pull), ("bisync", args.bisync)) if on]
    if len(flags) > 1:
        die("use only one of --push, --pull, --bisync")
    return flags[0] if flags else default


def run_entry(rclone: str, name: str, entry: dict, args: argparse.Namespace) -> int:
    if not entry.get("enabled", True) and args.folder is None:
        print(f"  - skip {name} (disabled)")
        return 0
    local = resolve_local(entry["local"])
    remote = entry["remote"]
    direction = direction_from_args(args, entry.get("direction", "push"))
    print(f"== {name} ==")
    return transfer(
        rclone,
        local,
        remote,
        direction,
        dry_run=args.dry_run,
        delete=args.delete,
        resync=args.resync,
        extra_exclude=entry.get("exclude") or [],
        quiet=args.quiet,
        max_age=args.max_age,
        order_by=args.order_by,
    )


def main() -> None:
    args = parse_args()
    registry = load_registry(args.config)
    rclone = find_rclone()

    if args.list:
        print_registry(registry)
        return

    if args.status:
        status(rclone, registry)
        return

    if args.setup is not None:
        if not rclone:
            rclone = install_rclone()
        targets = args.setup or ["gdrive", "onedrive"]
        for name in targets:
            setup_remote(rclone, name)
        status(rclone, registry)
        return

    if not rclone:
        die("rclone is not installed. Run --setup first, or install from https://rclone.org/downloads/")

    if args.local or args.remote:
        if not (args.local and args.remote):
            die("--local and --remote must be used together")
        code = transfer(
            rclone,
            resolve_local(args.local),
            args.remote,
            direction_from_args(args, "push"),
            dry_run=args.dry_run,
            delete=args.delete,
            resync=args.resync,
            extra_exclude=[],
            quiet=args.quiet,
            max_age=args.max_age,
            order_by=args.order_by,
        )
        sys.exit(code)

    if args.all:
        if not registry:
            die(f"no folders in {args.config}")
        rc = 0
        for name, entry in registry.items():
            rc = run_entry(rclone, name, entry, args) or rc
        sys.exit(rc)

    if not args.folder:
        print_registry(registry)
        print("\nUsage: py rclone_sync.py <folder> [--dry-run] [--push|--pull]")
        sys.exit(1)

    key = args.folder.lower()
    # allow exact key too (names are already kebab-case)
    entry = registry.get(key) or registry.get(args.folder)
    if entry is None:
        print(f"Unknown folder '{args.folder}'.\n")
        print_registry(registry)
        print(f"\nTo register it, add an entry to {args.config}:")
        print(json.dumps({
            key: {
                "local": "<repo-relative or absolute path>",
                "remote": "gdrive:<BrainName>/<folder>",
                "direction": "push",
            }
        }, indent=2))
        sys.exit(1)

    sys.exit(run_entry(rclone, args.folder, entry, args))


if __name__ == "__main__":
    main()
