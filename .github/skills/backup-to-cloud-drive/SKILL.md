---
name: backup-to-cloud-drive
description: >-
  One-directional backup that copies the second-brain wiki folders
  (notes/, _wiki/, _draft/) from this git checkout into the WPS cloud
  drive. Activate when the user asks to back up the wiki, push
  notes/_wiki/_draft to the cloud drive, mirror the repo to WPS, or
  sync the checkout back to the WPS drive.
---

# Backup-to-Cloud-Drive Skill

Push the git-tracked second-brain folders **from this repo into the WPS cloud
drive** so WPS keeps an independent, off-git backup copy.

> **When to activate:** the user asks to back up the wiki / notes, "copy
> notes/_wiki/_draft to the cloud drive", "mirror the repo to WPS", or "sync the
> checkout back to the WPS drive".

---

## Why this exists

The git checkout should live **outside** the WPS drive so WPS can't corrupt
`.git` — see `scripts/link-cloud-drive.ps1` and
`.github/skills/link-cloud-drive/SKILL.md`. That keeps the wiki safe in git, but
its folders no longer ride the WPS cloud backup. This skill restores that second
backup path: it copies `notes/`, `_wiki/`, `_draft/` into the WPS drive root,
where WPS syncs them to the cloud. It also captures the **git-ignored** content
inside `notes/` (images, and anything else not committed) that git alone would
never back up.

This skill is **Windows / WPS only**. On Mac the live raw tree is usually
OneDrive (see `link-cloud-drive`); do not point `--dest` at an OneDrive
symlink. Offsite copies to Google Drive / OneDrive use `rclone-sync`.

---

## Direction & safety (read before running)

- **One way only: repo → cloud drive.** The script never reads the cloud drive
  back into the repo. The opposite direction (cloud → repo) is junctions, handled
  by `scripts/link-cloud-drive.ps1` — not this skill.
- **Additive by default** — files deleted in the repo are **left in place** on the
  cloud drive. A backup can only accumulate; it never deletes your cloud copy.
- **`--delete` turns it into an exact mirror** — repo deletions/renames then
  propagate to the cloud drive. Use only when you deliberately want WPS to match
  the repo exactly.
- **`notes/account` is skipped.** It is a symlink whose canonical home is already
  the cloud drive (`WPS云盘/notes/account`, git-ignored). The script excludes it so
  it is never copied onto itself or removed by `--delete`.

---

## Quick Start

```bash
# Dry run first — shows exactly what would change, writes nothing
.github/skills/backup-to-cloud-drive/backup-to-cloud-drive.sh --dry-run

# Do the backup (additive — never deletes anything on the cloud drive)
.github/skills/backup-to-cloud-drive/backup-to-cloud-drive.sh

# Exact mirror — also remove cloud files that no longer exist in the repo
.github/skills/backup-to-cloud-drive/backup-to-cloud-drive.sh --delete

# Quiet (only the per-folder summary, no per-file lines)
.github/skills/backup-to-cloud-drive/backup-to-cloud-drive.sh -q
```

Double-click `backup-to-cloud-drive.cmd` on Windows to run it via WSL.

---

## Options

| Flag | Effect |
|------|--------|
| `-n`, `--dry-run` | Show what would change (itemized), write nothing. |
| `--delete` | Exact mirror: remove cloud files absent from the repo. Off by default. |
| `-d`, `--dest PATH` | Override the destination WPS drive root. |
| `-q`, `--quiet` | Per-folder summary only; suppress per-file output. |
| `-h`, `--help` | Usage. |

---

## How the destination is found

Resolved in this order (first hit wins):

1. `--dest "<path>"` argument
2. `WIKI_CLOUD_DRIVE` environment variable
3. Auto-detect: `/mnt/c/Users/*/Documents/WPSDrive/*/WPS云盘`

Only the Windows user name and WPS account-id differ between machines — both are
globbed, so nothing is hard-coded. If detection fails (drive on another path),
pass `--dest` or set `WIKI_CLOUD_DRIVE`.

---

## What gets copied

| Source (repo) | Destination (cloud drive) |
|---------------|---------------------------|
| `notes/`  | `WPS云盘/notes/`  |
| `_wiki/`  | `WPS云盘/_wiki/`  |
| `_draft/` | `WPS云盘/_draft/` |

Excluded everywhere: `notes/account` (lives on the drive already), `.git/`,
office lock/temp files (`~$*`, `.~*`), `desktop.ini`, `Thumbs.db`.

---

## Implementation notes

- Uses `rsync -rt --modify-window=2 --no-perms --no-owner --no-group`. The
  `--modify-window=2` and dropped perms/owner/group are required because the
  `/mnt/c` (DrvFs) boundary does not map Linux timestamps/permissions cleanly —
  without them rsync re-copies unchanged files every run.
- The **first** run copies everything (including diary image assets) and can take
  several minutes; it also wakes WPS sync, which then locks each new file to
  upload it — so writes contend with the sync daemon. Subsequent runs are
  incremental and fast. Because the destination is a **live WPS-synced folder**,
  rsync runs with `--timeout=600`: if a write stalls on a WPS-locked file it
  aborts (exit 30) rather than hanging forever — just re-run; additive mode picks
  up whatever was skipped and loses nothing.
- Refuses to run if the resolved destination is the repo root itself.
- Edit the `SUBDIRS=(notes _wiki _draft)` array near the top of the script to
  change which folders are backed up.

---

## Rules

1. **Never the other direction.** This script only writes to the cloud drive; it
   never modifies the repo. Cloud → repo is the junction script's job.
2. **Default stays additive.** Don't add `--delete` to an unattended/scheduled
   invocation unless the user explicitly wants an exact mirror.
3. **Dry-run when unsure.** Show `--dry-run` output before a first real run on a
   new machine so the human can confirm the destination.
