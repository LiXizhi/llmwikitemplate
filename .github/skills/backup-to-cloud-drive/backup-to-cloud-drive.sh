#!/usr/bin/env bash
#
# backup-to-cloud-drive.sh — one-directional backup of the second-brain wiki
# folders FROM this git checkout INTO the WPS cloud drive.
#
# Keep the git checkout OUTSIDE the WPS drive so WPS can't corrupt .git.
# notes/, _wiki/ and _draft/ are real git-tracked folders in the checkout —
# git already versions them, but this script ALSO mirrors them into the WPS
# cloud drive so WPS keeps an independent off-git backup copy (and so
# notes/account + notes images, which are git-IGNORED, get backed up too).
#
# Direction is ALWAYS repo -> cloud drive. It never reads back from the cloud
# drive into the repo. Default mode is ADDITIVE: files deleted in the repo are
# left untouched on the cloud drive (a backup can only accumulate). Opt into an
# exact mirror with --delete.
#
# Usage:
#   backup-to-cloud-drive.sh [--dry-run] [--delete] [--dest PATH] [-q] [-h]
#
set -euo pipefail

# --- locate the repo root (script lives in .github/skills/backup-to-cloud-drive/) ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

# Folders to back up (relative to repo root). Whole on-disk folder is copied,
# including git-ignored content (notes/account, notes images).
SUBDIRS=(notes _wiki _draft)

DRY_RUN=0
DELETE=0
QUIET=0
DEST_OVERRIDE=""

usage() {
  cat <<'EOF'
backup-to-cloud-drive.sh — one-directional backup of the second-brain wiki
folders (notes/, _wiki/, _draft/) FROM this git checkout INTO the WPS cloud drive.

Direction is ALWAYS repo -> cloud drive; it never reads the cloud drive back into
the repo. Default mode is ADDITIVE (deletions in the repo are NOT propagated — a
backup can only accumulate). Opt into an exact mirror with --delete.

Usage:
  backup-to-cloud-drive.sh [options]

Options:
  -n, --dry-run     Show what would change (itemized); write nothing.
      --delete      Exact mirror: also remove cloud files absent from the repo.
  -d, --dest PATH   Override the destination WPS cloud-drive root.
  -q, --quiet       Per-folder summary only; suppress per-file output.
  -h, --help        Show this help.

Destination is resolved as: --dest > $WIKI_CLOUD_DRIVE > auto-detect
(/mnt/c/Users/*/Documents/WPSDrive/*/WPS云盘).
EOF
  exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n|--dry-run) DRY_RUN=1 ;;
    --delete)     DELETE=1 ;;
    -d|--dest)    DEST_OVERRIDE="${2:-}"; shift ;;
    -q|--quiet)   QUIET=1 ;;
    -h|--help)    usage 0 ;;
    *) echo "Unknown argument: $1" >&2; usage 1 ;;
  esac
  shift
done

# --- resolve the WPS cloud-drive root ---
# Priority: --dest > $WIKI_CLOUD_DRIVE > auto-detect under /mnt/c/Users/*/...
resolve_dest() {
  if [[ -n "$DEST_OVERRIDE" ]]; then
    echo "$DEST_OVERRIDE"; return
  fi
  if [[ -n "${WIKI_CLOUD_DRIVE:-}" ]]; then
    echo "$WIKI_CLOUD_DRIVE"; return
  fi
  # WPS layout: /mnt/c/Users/<user>/Documents/WPSDrive/<account-id>/WPS云盘
  local match
  for match in /mnt/c/Users/*/Documents/WPSDrive/*/WPS云盘; do
    if [[ -d "$match" ]]; then
      echo "$match"; return
    fi
  done
  return 1
}

if ! DEST="$(resolve_dest)"; then
  echo "ERROR: could not locate the WPS cloud drive." >&2
  echo "  Set WIKI_CLOUD_DRIVE or pass --dest '/mnt/c/.../WPS云盘'." >&2
  exit 1
fi

if [[ ! -d "$DEST" ]]; then
  echo "ERROR: destination does not exist: $DEST" >&2
  exit 1
fi

# Guard: never let the destination be the repo itself (would copy onto source).
if [[ "$DEST" -ef "$REPO_ROOT" ]]; then
  echo "ERROR: destination resolves to the repo root — refusing to back up onto the source." >&2
  exit 1
fi

# --- build rsync flags ---
# -rt + --modify-window=2 + --no-{perms,owner,group}: reliable across the DrvFs
# (/mnt/c) boundary, whose timestamps/permissions don't map cleanly to Linux.
# --timeout=600: the destination is a LIVE WPS-synced folder; if the WPS sync
# daemon locks a file mid-upload, a write can block. The timeout makes rsync
# give up on a stalled transfer (exit 30) instead of hanging forever — re-run
# later to pick up whatever was skipped (additive mode loses nothing).
RSYNC_FLAGS=(-rt --modify-window=2 --no-perms --no-owner --no-group --timeout=600)
# /account is a symlink in notes/ pointing AT the cloud drive's own notes/account
# (git-ignored, WPS is its canonical home) — never back it up onto itself.
# Anchored '/' so it only matches the top-level entry of each transferred folder.
RSYNC_FLAGS+=(--exclude='/account' --exclude='.git/' --exclude='~$*' --exclude='.~*' --exclude='desktop.ini' --exclude='Thumbs.db')
[[ $QUIET -eq 0 ]] && RSYNC_FLAGS+=(-v --human-readable)
[[ $DRY_RUN -eq 1 ]] && RSYNC_FLAGS+=(--dry-run --itemize-changes)
[[ $DELETE -eq 1 ]] && RSYNC_FLAGS+=(--delete)

mode="additive (no deletions on cloud drive)"
[[ $DELETE -eq 1 ]] && mode="MIRROR (--delete: removes cloud files missing from repo)"

echo "Backup: repo -> WPS cloud drive"
echo "  source : $REPO_ROOT"
echo "  dest   : $DEST"
echo "  mode   : $mode"
[[ $DRY_RUN -eq 1 ]] && echo "  (dry run — no files will be written)"
echo

rc=0
for sub in "${SUBDIRS[@]}"; do
  src="$REPO_ROOT/$sub"
  if [[ ! -d "$src" ]]; then
    echo "  - skip $sub/ (not present in repo)"
    continue
  fi
  echo "  - $sub/"
  # Trailing slash on src => copy CONTENTS of notes/ into <dest>/notes/.
  rsync "${RSYNC_FLAGS[@]}" "$src/" "$DEST/$sub/" || rc=$?
done

echo
if [[ $rc -eq 0 ]]; then
  echo "Done."
else
  echo "Completed with rsync errors (exit $rc)." >&2
fi
exit $rc
