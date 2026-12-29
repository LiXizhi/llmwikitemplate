---
name: git-sync-projects
description: >-
  Commit, pull, and push the owner's registered git projects in one run,
  including paused conflict handling. Activate when the user says "sync all
  projects", "commit and pull all repos", "git sync", or names a registered
  repo in a sync/commit/pull/push context. Daily 上班/下班 uses online-offline
  instead of this script's one-shot sync.
---

# Git-Sync-Projects

The owner may work on several git repos in parallel. Register them in
`projects.json` (empty until filled; shape in `projects.example.json`). This
skill runs `pull → stage → commit → push` across the ones they name.

> **When to activate:** "sync all projects", "commit and pull all repos",
> "git sync", "push all my repos", or a registered repo named in a
> commit/pull/push context.

**上班 / 下班** use [online-offline](../online-offline/SKILL.md). That flow
reuses this registry and does **not** call `sync` / `continue`. The second
brain's own publish goes through
[second-brain-git-review](../second-brain-git-review/SKILL.md). Do not
`git add -A` on a brain registered with `"stage": "tracked"`.

```bash
python3 .github/skills/git-sync-projects/git_sync_projects.py <command>
```

| Command | Action |
| --- | --- |
| `list` | Registered projects: path, branch, stage, scope, quick status |
| `status [--all \| <project> …]` | `git status --porcelain=v1 -b` |
| `diff [--all \| <project> …]` | `git --no-pager diff HEAD` |
| `sync [--all \| <project> …] [--message MSG] [--no-pull] [--no-commit] [--no-push] [--dry-run]` | pull (rebase), stage, commit, push |
| `conflicts [--all \| <project> …]` | In-progress rebase/merge and conflict markers |
| `continue [--all \| <project> …] [--no-push] [--dry-run]` | Resume after you resolved and staged |
| `abort [--all \| <project> …] [--dry-run]` | Discard an in-progress rebase/merge. **Only on explicit user request.** |

For every `sync`, per project:

1. **Pull** — `git pull --rebase --no-edit`. Skipped if there is no upstream.
   On conflict the rebase stays **paused** (not auto-aborted). Continue with
   the next project; come back before the run ends.
2. **Stage** — `git add -A`, or `git add -u` when `stage` is `tracked`.
   Use `tracked` for a second brain that lives next to untracked private
   files. New wiki pages are staged by the operation that created them, not
   bulk-added here.
3. **Commit** — `--message` if given, else `<scope>: auto-sync <YYYY-MM-DD>`.
   A clean tree is skipped. If porcelain shows changes but commit says
   nothing to commit, stage mode skipped them (untracked files with
   `stage=tracked`); report that and do not push.
4. **Push** — `git push`. No force, no retry loop.

`--dry-run` prints commands and changes nothing. Use it the first time after
registering a project.

Paths in `/mnt/<drive>/...` form are translated on Windows to `<drive>:/...`.
On macOS they map under the home directory when that top folder already
exists. Native absolute paths are left as written. Run with the host-native
Git and Python; do not mix a Windows checkout through WSL.

## Workflow

1. `list`, then `status --all`.
2. `diff <project>` for anything you have not read. Write a purpose-specific
   message. The auto message is only a fallback.
3. `sync <name> --message "..."` or `sync --all` after a dry-run when unsure.
4. If a project paused on a conflict, resolve it before ending the turn.
5. End with the per-project report.

For the second brain, prefer messages like `wiki: ingest <source>` /
`wiki: lint`. Do not let `wiki: auto-sync <date>` bundle unrelated work.
If the user asked for 上班 or 下班, switch to online-offline instead of `sync`.

## Conflict resolution

The script never force-resolves. A paused rebase is a request for judgment.

1. `conflicts <project>` and read every hunk.
2. Read the full file, not only the diff.
3. Whitespace-only, duplicate lines, and disjoint additions can be merged.
   Same logic rewritten two ways, secrets, build scripts, lockfiles, or
   anything you are not sure about: stop and ask. Do not take a whole file
   with `--ours` / `--theirs` unless the user names that side.
4. Edit the file so no conflict markers remain.
5. `git -C <path> add <resolved files>` — specific paths, never `git add -A`
   on a `tracked` brain.
6. `continue <project>`. A later rebase commit can pause again; repeat.

`abort <project>` only when the user explicitly gives up. Never
`git rebase --skip` or `git push --force`.

## Registering a project

```json
{
  "app": {
    "path": "/mnt/c/work/app",
    "stage": "all",
    "scope": "app"
  }
}
```

Do not guess a path. Ask, add the entry, dry-run, then sync.

## Report

One line per project: `synced` / `clean` / `conflict-resolved` / `ESCALATED`
/ `failed` / `aborted`, plus the commit message or the conflicting files.
If a rebase is still paused, say so and give the next `continue` command.
