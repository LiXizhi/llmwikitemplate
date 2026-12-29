#!/usr/bin/env python3
"""
git_sync_projects.py — commit, pull, and push multiple git projects in one run.

Each project is registered in projects.json (same folder) as:

  {
    "<name>": {
      "path": "/mnt/c/work/<repo>",          # required; native path or /mnt/<drive>/ form
      "stage": "all" | "tracked",            # default "all"; "tracked" uses git add -u
      "scope": "<scope>",                    # optional, used as commit message prefix
      "branch": "<branch>"                   # optional; omit to use current branch
    }
  }

Subcommands:
  list                                show all registered projects
  status [--all | <project> ...]     git status --porcelain for one or all
  diff   [--all | <project> ...]     git diff HEAD (unstaged + staged) for one or all
  sync   [--all | <project> ...]
        [--message MSG]
        [--no-pull] [--no-commit] [--no-push]
        [--dry-run]                   pull -> stage -> commit -> push

  conflicts [--all | <project> ...]  show in-progress rebase/merge state and
                                     list files with unresolved conflict markers
  continue  [--all | <project> ...] [--no-push] [--dry-run]
                                     resume a paused rebase/merge after the
                                     agent has resolved conflicts and staged
                                     the files; pushes if the resume succeeds
  abort     [--all | <project> ...] [--dry-run]
                                     abort an in-progress rebase/merge, throwing
                                     away local conflict resolution. Use only
                                     when the user explicitly says to give up.

CONFLICT HANDLING
  When `sync` hits a conflict during `git pull --rebase`, the script does
  NOT auto-abort. The rebase stays paused; the script prints the list of
  conflicting files and a hint to run `conflicts <project>` for details.
  The agent is responsible for resolving conflicts (see SKILL.md), staging
  the resolved files with `git add`, and then running `continue <project>`
  to resume. If the agent can't safely resolve, it asks the user; if the
  user gives up, `abort <project>` discards the in-progress rebase/merge.

If --message is omitted, a per-project message is auto-generated from the
changed file extensions and the project's `scope` field. The format is:

  <scope>: auto-sync <YYYY-MM-DD>          # if scope set
  chore: auto-sync <YYYY-MM-DD>            # fallback

A project is skipped (and reported as "nothing to commit") if its working
tree is clean after the pull.

Usage:
  python3 git_sync_projects.py list
  python3 git_sync_projects.py status --all
  python3 git_sync_projects.py diff app
  python3 git_sync_projects.py sync --all --dry-run
  python3 git_sync_projects.py sync docs-brain --message "wiki: ingest foo"
  python3 git_sync_projects.py sync --all
  python3 git_sync_projects.py conflicts app
  python3 git_sync_projects.py continue app
  python3 git_sync_projects.py abort app
"""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import date

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(SCRIPT_DIR, "projects.json")

# File-extension -> commit-message scope. Used when the project's `scope` is
# not set in projects.json. Order matters; first match wins.
EXT_SCOPE = [
    (".md", "docs"),
    (".rst", "docs"),
    (".py", "src"),
    (".ts", "src"),
    (".tsx", "src"),
    (".js", "src"),
    (".jsx", "src"),
    (".lua", "src"),
    (".cpp", "src"),
    (".c", "src"),
    (".h", "src"),
    (".hpp", "src"),
    (".cs", "src"),
    (".go", "src"),
    (".rs", "src"),
    (".java", "src"),
    (".kt", "src"),
    (".swift", "src"),
    (".json", "config"),
    (".yaml", "config"),
    (".yml", "config"),
    (".toml", "config"),
    (".ini", "config"),
    (".sh", "config"),
    (".ps1", "config"),
]


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd, cwd=None, check=False, capture=True):
    """Run a command; print it first. Returns the CompletedProcess."""
    label = f"$ {' '.join(cmd)}"
    if cwd:
        label += f"   (in {cwd})"
    print(label)
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=capture)
    if r.stdout and r.stdout.strip():
        print(r.stdout.rstrip())
    if r.stderr and r.stderr.strip():
        # Don't treat git's normal chatter on stdout-vs-stderr as failure.
        print(r.stderr.rstrip())
    if check and r.returncode != 0:
        die(f"command failed: {' '.join(cmd)}")
    return r


def native_path(path):
    """Translate a portable /mnt/<drive>/... registry path onto this machine.

    Windows: /mnt/c/work/repo -> c:/work/repo.
    macOS: /mnt/c/work/repo -> ~/work/repo when ~/work already exists
    (the repo itself may not be cloned yet). Native absolute paths are
    left unchanged.
    """
    if os.name == "nt" and path.startswith("/mnt/") and len(path) > 6 and path[6] == "/":
        return f"{path[5]}:{path[6:]}"
    if sys.platform == "darwin" and path.startswith("/mnt/") and len(path) > 6 and path[6] == "/":
        rest = path[6:]  # e.g. /work/repo
        home_candidate = os.path.expanduser("~" + rest)
        if os.path.isdir(home_candidate):
            return home_candidate
        top = rest.strip("/").split("/", 1)[0]
        if top and os.path.isdir(os.path.expanduser("~/" + top)):
            return home_candidate
    return path


def load_registry(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    # Drop any _comment / underscore-prefixed keys.
    return {k: v for k, v in data.items() if not k.startswith("_")}


def project_path(entry):
    """Return the native path for a registry entry."""
    raw = entry.get("path") or die("missing 'path' in registry entry")
    return native_path(raw)


def current_branch(path):
    r = subprocess.run(
        ["git", "-C", path, "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=path, text=True, capture_output=True,
    )
    return r.stdout.strip() or "HEAD"


def has_remote(path, branch):
    r = subprocess.run(
        ["git", "-C", path, "rev-parse", "--abbrev-ref", f"{branch}@{{upstream}}"],
        cwd=path, text=True, capture_output=True,
    )
    return r.returncode == 0 and bool(r.stdout.strip())


def porcelain_status(path):
    r = subprocess.run(
        ["git", "-C", path, "status", "--porcelain=v1", "-b"],
        cwd=path, text=True, capture_output=True,
    )
    return r.stdout.strip()


def parse_changed_files(porcelain_out):
    """Return a list of changed file paths (the rightmost column)."""
    files = []
    for line in porcelain_out.splitlines():
        if not line or line.startswith("## "):
            continue
        # porcelain v1: 2 status chars, space, path (possibly ' -> ' for renames)
        path_part = line[3:]
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1]
        files.append(path_part.strip())
    return files


def guess_scope(entry, changed_files):
    """Pick a commit-message scope from extension stats or entry['scope']."""
    if entry.get("scope"):
        return entry["scope"]
    if not changed_files:
        return "chore"
    exts = Counter()
    for f in changed_files:
        ext = os.path.splitext(f)[1].lower()
        if ext:
            exts[ext] += 1
    if not exts:
        return "chore"
    # Most common extension wins, but only if it's in EXT_SCOPE.
    for ext, _count in exts.most_common():
        for match_ext, scope in EXT_SCOPE:
            if ext == match_ext:
                return scope
    return "chore"


def auto_message(entry, changed_files):
    scope = guess_scope(entry, changed_files)
    return f"{scope}: auto-sync {date.today().isoformat()}"


def stage_command(stage_mode):
    if stage_mode == "tracked":
        return ["git", "add", "-u"]
    return ["git", "add", "-A"]


# ---------------------------------------------------------------------------
# Conflict state helpers
# ---------------------------------------------------------------------------


def resolve_git_dir(path):
    """Return the real .git directory path (handles worktrees / submodules
    where `.git` is a file pointing elsewhere)."""
    gdir = os.path.join(path, ".git")
    if os.path.isfile(gdir):
        try:
            with open(gdir, encoding="utf-8") as f:
                line = f.readline().strip()
            if line.startswith("gitdir:"):
                target = line.split(":", 1)[1].strip()
                if not os.path.isabs(target):
                    target = os.path.join(os.path.dirname(gdir), target)
                return os.path.abspath(target)
        except Exception:
            pass
    return gdir


def in_progress_state(path):
    """Return 'rebase', 'merge', or None based on .git state markers."""
    gdir = resolve_git_dir(path)
    if os.path.isdir(os.path.join(gdir, "rebase-merge")) or \
       os.path.isdir(os.path.join(gdir, "rebase-apply")):
        return "rebase"
    if os.path.exists(os.path.join(gdir, "MERGE_HEAD")):
        return "merge"
    return None


def conflicted_files(path):
    """List files with unresolved conflict markers (git diff --diff-filter=U)."""
    r = subprocess.run(
        ["git", "-C", path, "diff", "--diff-filter=U", "--name-only"],
        cwd=path, text=True, capture_output=True,
    )
    return [line.strip() for line in r.stdout.splitlines() if line.strip()]


def has_unstaged_after_resolution(path):
    """True if there are staged-but-modified-again files (re-resolution needed)."""
    r = subprocess.run(
        ["git", "-C", path, "diff", "--name-only"],
        cwd=path, text=True, capture_output=True,
    )
    return bool(r.stdout.strip())


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_list(args, registry):
    if not registry:
        print("No projects registered.")
        return 0
    print("Registered projects:")
    today = date.today().isoformat()
    for name, entry in sorted(registry.items()):
        path = project_path(entry)
        stage = entry.get("stage", "all")
        scope = entry.get("scope", "(auto)")
        branch = entry.get("branch") or "(current)"
        # Quick status probe.
        dirty = "?"
        ahead_behind = ""
        git_marker = os.path.join(path, ".git")
        if os.path.exists(git_marker) and os.path.isdir(path):
            try:
                out = porcelain_status(path)
                changed = parse_changed_files(out)
                dirty = "clean" if not changed else f"{len(changed)} changed"
                # Ahead/behind line.
                for line in out.splitlines():
                    if line.startswith("## "):
                        ahead_behind = "  " + line[3:].strip()
                        break
            except Exception as e:
                dirty = f"unreadable: {e}"
        else:
            dirty = "no .git"
        print(f"  - {name}")
        print(f"      path:   {path}")
        print(f"      branch: {branch}  stage: {stage}  scope: {scope}")
        print(f"      status: {dirty}{ahead_behind}")
    print(f"\nToday: {today}")
    return 0


def cmd_status(args, registry):
    targets = resolve_targets(args, registry)
    for name in targets:
        entry = registry[name]
        path = project_path(entry)
        print(f"=== {name} ({path}) ===")
        out = porcelain_status(path)
        print(out if out else "(clean)")
        print()
    return 0


def cmd_diff(args, registry):
    targets = resolve_targets(args, registry)
    for name in targets:
        entry = registry[name]
        path = project_path(entry)
        print(f"=== {name} ({path}) ===")
        # Combined diff: staged + unstaged. --no-pager for safety.
        subprocess.run(["git", "-C", path, "--no-pager", "diff", "HEAD"],
                       cwd=path)
        print()
    return 0


def cmd_sync(args, registry):
    targets = resolve_targets(args, registry)
    if not targets:
        die("no projects to sync (none registered, or none matched)")
    overall = 0
    for name in targets:
        entry = registry[name]
        path = project_path(entry)
        stage_mode = entry.get("stage", "all")
        branch = entry.get("branch") or current_branch(path)
        print(f"\n=== {name} ({path}) on {branch} ===")

        git_marker = os.path.join(path, ".git")
        if not os.path.exists(git_marker):
            print(f"  skip: {path} is not a git repo (no .git)")
            overall = 1
            continue

        # Step 1: pull (unless --no-pull).
        if not args.no_pull:
            if has_remote(path, branch):
                pull_cmd = ["git", "-C", path, "pull", "--rebase", "--no-edit"]
                if args.dry_run:
                    print(f"(dry-run) would run: {' '.join(pull_cmd)}")
                else:
                    r = run(pull_cmd, cwd=path)
                    if r.returncode != 0:
                        # A conflict may have paused the rebase. DO NOT abort.
                        state = in_progress_state(path)
                        files = conflicted_files(path) if state else []
                        if files:
                            print(f"  CONFLICT in {name}: pull --rebase paused "
                                  f"with {len(files)} conflicting file(s):")
                            for f in files:
                                print(f"    - {f}")
                            print(f"  rebase is PAUSED. Inspect with:")
                            print(f"    py .github/skills/git-sync-projects/"
                                  f"git_sync_projects.py conflicts {name}")
                            print(f"  Resolve, `git -C {path} add <files>`, "
                                  f"then run `continue {name}`.")
                        else:
                            print(f"  pull failed for {name} (not a conflict) "
                                  f"— see output above; rebase state: {state}")
                        overall = 1
                        continue
            else:
                print(f"  no upstream configured for {branch} — skipping pull")

        # Step 2: stage + commit (unless --no-commit).
        committed = False
        changed = []
        if not args.no_commit:
            out = porcelain_status(path)
            changed = parse_changed_files(out)
            if not changed:
                print(f"  nothing to commit for {name}")
            else:
                stage_cmd = stage_command(stage_mode)
                if args.dry_run:
                    print(f"(dry-run) would run: {' '.join(stage_cmd)}")
                else:
                    run(stage_cmd, cwd=path, check=True)
                msg = args.message or auto_message(entry, changed)
                commit_cmd = ["git", "-C", path, "commit", "-m", msg]
                if args.dry_run:
                    print(f"(dry-run) would run: {' '.join(commit_cmd)}")
                else:
                    r = run(commit_cmd, cwd=path)
                    committed = r.returncode == 0
                    if not committed:
                        # Distinguish "nothing staged" from a real failure:
                        # if there's nothing staged, git prints "nothing to
                        # commit" to stderr and returns 1. We already saw
                        # `changed` was non-empty above, so this means the
                        # stage command staged nothing (e.g. stage=tracked
                        # but only untracked new files exist).
                        if "nothing to commit" in (r.stdout + r.stderr).lower():
                            print(f"  nothing staged for {name} (the only "
                                  f"changes were untracked files; "
                                  f"stage={stage_mode} skipped them) "
                                  f"— skipping commit and push")
                        else:
                            print(f"  commit failed for {name} — aborting push")
                        overall = 1
                        continue
        else:
            print("  --no-commit set; skipping stage/commit")

        # Step 3: push (unless --no-push).
        pushed = False
        if not args.no_push:
            if not has_remote(path, branch):
                print(f"  no upstream configured for {branch} — skipping push")
                continue
            push_cmd = ["git", "-C", path, "push"]
            if args.dry_run:
                print(f"(dry-run) would run: {' '.join(push_cmd)}")
            else:
                r = run(push_cmd, cwd=path)
                if r.returncode != 0:
                    print(f"  push failed for {name}")
                    overall = 1
                else:
                    pushed = True
        else:
            print("  --no-push set; skipping push")

        if args.dry_run:
            action = "would sync" if (args.no_commit or changed) else \
                     "would do nothing (no changes)"
        elif committed or pushed:
            action = "synced"
        elif not changed and not args.no_commit:
            action = "nothing to sync (clean tree)"
        else:
            action = "nothing to sync"
        print(f"  done: {name} -> {action}")

    print()
    if overall:
        print(f"completed with errors (exit {overall})")
    else:
        print("all good")
    return overall


def cmd_conflicts(args, registry):
    """Show in-progress rebase/merge state and per-file conflict markers."""
    targets = resolve_targets(args, registry)
    overall = 0
    for name in targets:
        entry = registry[name]
        path = project_path(entry)
        print(f"\n=== {name} ({path}) ===")
        if not os.path.exists(os.path.join(path, ".git")):
            print(f"  skip: {path} is not a git repo (no .git)")
            overall = 1
            continue
        state = in_progress_state(path)
        files = conflicted_files(path)
        print(f"  state: {state or 'none'}")
        if not state and not files:
            print("  no rebase/merge in progress, no unresolved conflicts")
            continue
        if not files:
            print(f"  {state} is in progress with no unresolved conflicts — "
                  f"run `continue {name}` to resume")
            continue
        print(f"  {len(files)} conflicting file(s):")
        for f in files:
            print(f"    - {f}")
        print()
        # Show conflict markers per file (--cc shows combined diff for merge;
        # for rebase, plain diff shows the working-tree conflict markers).
        for f in files:
            print(f"--- {f} ---")
            r = subprocess.run(
                ["git", "-C", path, "--no-pager", "diff", "--cc", "--", f],
                cwd=path, text=True, capture_output=True,
            )
            # Fallback: if --cc shows nothing (common for rebase), show the
            # working-tree diff which includes the <<<<<<< markers.
            if not r.stdout.strip():
                r = subprocess.run(
                    ["git", "-C", path, "--no-pager", "diff", "--", f],
                    cwd=path, text=True, capture_output=True,
                )
            print(r.stdout.rstrip() if r.stdout else "(no diff output)")
            print()
    return overall


def cmd_continue(args, registry):
    """Resume a paused rebase/merge after the agent has resolved conflicts."""
    targets = resolve_targets(args, registry)
    overall = 0
    for name in targets:
        entry = registry[name]
        path = project_path(entry)
        branch = entry.get("branch") or current_branch(path)
        print(f"\n=== {name} ({path}) ===")

        state = in_progress_state(path)
        if not state:
            print(f"  no rebase/merge in progress for {name} — nothing to "
                  f"continue. Did you mean to run `sync {name}`?")
            overall = 1
            continue

        files = conflicted_files(path)
        if files:
            print(f"  cannot continue: {len(files)} unresolved conflict(s):")
            for f in files:
                print(f"    - {f}")
            print("  resolve them (edit files), stage with `git add`, then "
                  "re-run this command.")
            overall = 1
            continue

        if state == "rebase":
            resume_cmd = ["git", "-C", path, "rebase", "--continue"]
        else:  # merge
            resume_cmd = ["git", "-C", path, "merge", "--continue"]
        # Avoid interactive editor popping up; --no-edit is only valid for
        # rebase, so add it conditionally.
        if state == "rebase":
            resume_cmd.append("--no-edit")

        if args.dry_run:
            print(f"(dry-run) would run: {' '.join(resume_cmd)}")
            return 0

        # Set GIT_EDITOR=true so any editor prompt is auto-confirmed.
        env = os.environ.copy()
        env["GIT_EDITOR"] = "true"
        r = subprocess.run(resume_cmd, cwd=path, text=True,
                           capture_output=True, env=env)
        if r.stdout and r.stdout.strip():
            print(r.stdout.rstrip())
        if r.stderr and r.stderr.strip():
            print(r.stderr.rstrip())
        if r.returncode != 0:
            # Maybe a NEW conflict surfaced on the next commit in the rebase.
            new_files = conflicted_files(path)
            if new_files:
                print(f"  {state} --continue revealed {len(new_files)} new "
                      f"conflict(s) in the next commit:")
                for f in new_files:
                    print(f"    - {f}")
                print("  resolve them, stage with `git add`, re-run "
                      "`continue <project>`.")
            else:
                print(f"  {state} --continue failed for {name} "
                      f"(see output above)")
            overall = 1
            continue

        # Rebase/merge finished. Push if appropriate.
        pushed = False
        if not args.no_push and has_remote(path, branch):
            push_cmd = ["git", "-C", path, "push"]
            r = run(push_cmd, cwd=path)
            if r.returncode != 0:
                print(f"  push failed for {name} (rebase finished cleanly)")
                overall = 1
            else:
                pushed = True

        action = (f"{state} continued"
                  + ("" if not pushed else " and pushed"))
        print(f"  done: {name} -> {action}")

    print()
    if overall:
        print(f"completed with errors (exit {overall})")
    else:
        print("all good")
    return overall


def cmd_abort(args, registry):
    """Abort an in-progress rebase/merge. Destructive — only on user
    request. Throws away local conflict resolution."""
    targets = resolve_targets(args, registry)
    overall = 0
    for name in targets:
        entry = registry[name]
        path = project_path(entry)
        print(f"\n=== {name} ({path}) ===")
        state = in_progress_state(path)
        if not state:
            print(f"  no rebase/merge in progress — nothing to abort")
            continue
        if state == "rebase":
            abort_cmd = ["git", "-C", path, "rebase", "--abort"]
        else:  # merge
            abort_cmd = ["git", "-C", path, "merge", "--abort"]
        if args.dry_run:
            print(f"(dry-run) would run: {' '.join(abort_cmd)}")
            continue
        r = run(abort_cmd, cwd=path)
        if r.returncode != 0:
            print(f"  {state} --abort failed for {name}")
            overall = 1
        else:
            print(f"  done: {name} -> {state} aborted")
    return overall


# ---------------------------------------------------------------------------
# Arg parsing
# ---------------------------------------------------------------------------


def resolve_targets(args, registry):
    if not registry:
        die("no projects registered")
    if args.all:
        return sorted(registry.keys())
    targets = args.projects or []
    if not targets:
        die("no project specified. Use --all or name one or more projects.")
    unknown = [t for t in targets if t not in registry]
    if unknown:
        die(f"unknown project(s): {', '.join(unknown)}. "
            f"Registered: {', '.join(sorted(registry))}")
    return targets


def build_parser():
    p = argparse.ArgumentParser(
        prog="git_sync_projects.py",
        description="Commit, pull, and push multiple git projects in one run.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list all registered projects")

    sp = sub.add_parser("status", help="git status --porcelain for project(s)")
    sp.add_argument("projects", nargs="*")
    sp.add_argument("--all", action="store_true",
                    help="operate on every registered project")

    sp = sub.add_parser("diff", help="git diff HEAD for project(s)")
    sp.add_argument("projects", nargs="*")
    sp.add_argument("--all", action="store_true")

    sp = sub.add_parser("sync", help="pull -> stage -> commit -> push")
    sp.add_argument("projects", nargs="*")
    sp.add_argument("--all", action="store_true",
                    help="operate on every registered project")
    sp.add_argument("--message", "-m", default=None,
                    help="commit message (same for every target). "
                         "If omitted, a per-project message is auto-generated.")
    sp.add_argument("--no-pull", action="store_true")
    sp.add_argument("--no-commit", action="store_true",
                    help="skip stage/commit; just pull + push")
    sp.add_argument("--no-push", action="store_true")
    sp.add_argument("--dry-run", action="store_true",
                    help="print what would run, change nothing")

    sp = sub.add_parser(
        "conflicts",
        help="show in-progress rebase/merge state + per-file conflict markers",
    )
    sp.add_argument("projects", nargs="*")
    sp.add_argument("--all", action="store_true")

    sp = sub.add_parser(
        "continue",
        help="resume a paused rebase/merge after resolving conflicts, "
             "then push if appropriate",
    )
    sp.add_argument("projects", nargs="*")
    sp.add_argument("--all", action="store_true")
    sp.add_argument("--no-push", action="store_true",
                    help="don't push after the rebase/merge resumes")
    sp.add_argument("--dry-run", action="store_true")

    sp = sub.add_parser(
        "abort",
        help="abort an in-progress rebase/merge (destructive — only on "
             "explicit user request)",
    )
    sp.add_argument("projects", nargs="*")
    sp.add_argument("--all", action="store_true")
    sp.add_argument("--dry-run", action="store_true")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    registry = load_registry(DEFAULT_CONFIG)
    if args.cmd == "list":
        return cmd_list(args, registry)
    if args.cmd == "status":
        return cmd_status(args, registry)
    if args.cmd == "diff":
        return cmd_diff(args, registry)
    if args.cmd == "sync":
        return cmd_sync(args, registry)
    if args.cmd == "conflicts":
        return cmd_conflicts(args, registry)
    if args.cmd == "continue":
        return cmd_continue(args, registry)
    if args.cmd == "abort":
        return cmd_abort(args, registry)
    die(f"unknown command: {args.cmd}")


if __name__ == "__main__":
    sys.exit(main())
