#!/usr/bin/env bash
# Recreate raw cloud folders inside this git checkout as symlinks.
# macOS (and Linux): OneDrive is the default live tree — see
# .github/skills/link-cloud-drive/SKILL.md
# Windows: use link-cloud-drive.cmd / .ps1 (WPS junctions) instead.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BRAIN_DIR="$(basename "$REPO_ROOT")"
COPY_INSTEAD=(".claude" ".obsidian" ".venv")
SUB_LINKS=("notes/account")
# Enough of these in one directory ⇒ that directory is the cloud root.
MARKER_FOLDERS=("我的文档" "我的PPT" "我的表格" "Documents" "Books" "images")

UNLINK=0
STATUS=0
CLOUD_DRIVE="${WIKI_CLOUD_DRIVE:-${WIKI_ONEDRIVE:-}}"

usage() {
  cat <<'EOF'
Usage: scripts/link-cloud-drive.sh [--status] [--unlink] [--cloud-drive PATH]

macOS / Linux: symlink OneDrive (or --cloud-drive) folders into this repo.
Windows: run scripts/link-cloud-drive.cmd instead (WPS junctions).
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --status|-Status) STATUS=1; shift ;;
    --unlink|-Unlink) UNLINK=1; shift ;;
    --cloud-drive|-CloudDrive)
      [[ $# -ge 2 ]] || { echo "missing path for $1" >&2; exit 2; }
      CLOUD_DRIVE="$2"; shift 2 ;;
    --cloud-drive=*|-CloudDrive=*) CLOUD_DRIVE="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown arg: $1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    echo "On Windows use scripts/link-cloud-drive.cmd (WPS junctions), not this script." >&2
    exit 1
    ;;
esac

in_list() {
  local needle="$1"; shift
  local x
  for x in "$@"; do [[ "$x" == "$needle" ]] && return 0; done
  return 1
}

is_git_ignored() {
  git -C "$REPO_ROOT" check-ignore -q -- "$1"
}

folder_score() {
  local root="$1" n=0 name
  for name in "${MARKER_FOLDERS[@]}"; do
    [[ -d "$root/$name" ]] && n=$((n + 1))
  done
  echo "$n"
}

looks_like_cloud_root() {
  local n
  n="$(folder_score "$1")"
  [[ "$n" -ge 2 ]]
}

collect_onedrive_bases() {
  local d
  if [[ -d "$HOME/Library/CloudStorage" ]]; then
    shopt -s nullglob
    for d in "$HOME/Library/CloudStorage"/OneDrive*; do
      [[ -d "$d" ]] && printf '%s\n' "$d"
    done
    shopt -u nullglob
  fi
  [[ -d "$HOME/OneDrive" ]] && printf '%s\n' "$HOME/OneDrive"
  [[ -d "$HOME/OneDrive - Personal" ]] && printf '%s\n' "$HOME/OneDrive - Personal"
}

resolve_cloud_drive() {
  if [[ -n "$CLOUD_DRIVE" ]]; then
    [[ -d "$CLOUD_DRIVE" ]] || { echo "Specified --cloud-drive not found: $CLOUD_DRIVE" >&2; exit 1; }
    (cd "$CLOUD_DRIVE" && pwd)
    return
  fi

  local bases=() hits=() b nested
  while IFS= read -r b; do
    [[ -n "$b" ]] && bases+=("$b")
  done < <(collect_onedrive_bases | awk 'NF && !seen[$0]++')
  if [[ ${#bases[@]} -eq 0 ]]; then
    echo "No OneDrive folder found under $HOME (checked Library/CloudStorage/OneDrive* and ~/OneDrive)." >&2
    echo "Sign in to OneDrive, or pass --cloud-drive '<path to $BRAIN_DIR or the folder that contains 我的文档 / Documents>'." >&2
    exit 1
  fi

  for b in "${bases[@]}"; do
    nested="$b/$BRAIN_DIR"
    if [[ -d "$nested" ]] && looks_like_cloud_root "$nested"; then
      hits+=("$nested")
    elif looks_like_cloud_root "$b"; then
      hits+=("$b")
    elif [[ -d "$nested" ]]; then
      hits+=("$nested")
    fi
  done

  if [[ ${#hits[@]} -eq 0 ]]; then
    echo "OneDrive is present, but no $BRAIN_DIR / 我的文档 tree was found under:" >&2
    printf '  %s\n' "${bases[@]}" >&2
    echo "Wait for OneDrive to finish syncing, or pass --cloud-drive explicitly." >&2
    exit 1
  fi
  if [[ ${#hits[@]} -gt 1 ]]; then
    echo "Multiple cloud roots found:" >&2
    printf '  %s\n' "${hits[@]}" >&2
    echo "Re-run with --cloud-drive '<the right one>'." >&2
    exit 1
  fi
  (cd "${hits[0]}" && pwd)
}

link_type_label() {
  local path="$1"
  if [[ -L "$path" ]]; then
    echo "symlink -> $(readlink "$path")"
  elif [[ -d "$path" ]]; then
    echo "real folder"
  elif [[ -e "$path" ]]; then
    echo "file"
  else
    echo "missing"
  fi
}

CLOUD="$(resolve_cloud_drive)"
echo ""
echo "Repo root  : $REPO_ROOT"
echo "Cloud drive: $CLOUD"
if [[ "$STATUS" -eq 1 ]]; then
  echo "Mode       : STATUS"
elif [[ "$UNLINK" -eq 1 ]]; then
  echo "Mode       : UNLINK"
else
  echo "Mode       : LINK"
fi
echo ""

list_cloud_dirs() {
  find "$CLOUD" -mindepth 1 -maxdepth 1 -type d | LC_ALL=C sort
}

if [[ "$STATUS" -eq 1 ]]; then
  while IFS= read -r dir; do
    [[ -z "$dir" ]] && continue
    name="$(basename "$dir")"
    [[ "$name" == ".git" ]] && continue
    link="$REPO_ROOT/$name"
    printf '  %-24s  cloud  |  repo: %s\n' "$name" "$(link_type_label "$link")"
  done < <(list_cloud_dirs)
  for rel in "${SUB_LINKS[@]}"; do
    printf '  %-24s  cloud  |  repo: %s\n' "$rel" "$(link_type_label "$REPO_ROOT/$rel")"
  done
  echo ""
  exit 0
fi

created=0; removed=0; present=0; copied=0
skipped=()

should_copy() { in_list "$1" "${COPY_INSTEAD[@]}"; }

process_name() {
  local name="$1" rel="${2:-$1}"
  local target="$CLOUD/$rel"
  local link="$REPO_ROOT/$rel"

  if [[ "$UNLINK" -eq 1 ]]; then
    if [[ -L "$link" ]]; then
      rm "$link"
      removed=$((removed + 1))
      echo "UNLINK  $rel"
    fi
    return
  fi

  if [[ -L "$link" ]]; then
    local current dest
    current="$(readlink "$link")"
    dest="$(cd "$(dirname "$target")" && pwd)/$(basename "$target")"
    if [[ "$current" == "$target" || "$current" == "$dest" ]]; then
      present=$((present + 1))
      echo "ok      $rel  (symlink already present)"
      return
    fi
    skipped+=("$rel  (symlink points elsewhere: $current)")
    return
  fi

  if [[ -e "$link" ]]; then
    if should_copy "$name"; then
      present=$((present + 1))
      echo "ok      $rel  (copy already present)"
      return
    fi
    skipped+=("$rel  (a real folder already exists in the repo -- left untouched)")
    return
  fi

  if ! is_git_ignored "$rel"; then
    skipped+=("$rel  (git-tracked / whitelisted -- skipped, would create git noise)")
    return
  fi

  if [[ ! -d "$target" ]]; then
    skipped+=("$rel  (no matching folder in the cloud drive: $target)")
    return
  fi

  if should_copy "$name"; then
    echo "COPY    $rel  (copying, may take a moment)..."
    mkdir -p "$(dirname "$link")"
    cp -R "$target" "$link"
    copied=$((copied + 1))
    echo "        $rel  copied <- $target"
    return
  fi

  mkdir -p "$(dirname "$link")"
  ln -s "$target" "$link"
  created=$((created + 1))
  echo "LINK    $rel  ->  $target"
}

while IFS= read -r dir; do
  [[ -z "$dir" ]] && continue
  name="$(basename "$dir")"
  [[ "$name" == ".git" ]] && continue
  process_name "$name"
done < <(list_cloud_dirs)

for rel in "${SUB_LINKS[@]}"; do
  process_name "$(basename "$rel")" "$rel"
done

echo ""
if [[ "$UNLINK" -eq 1 ]]; then
  echo "Removed $removed symlink(s)."
else
  echo "Created $created symlink(s); copied $copied folder(s); $present already present."
fi
if [[ ${#skipped[@]} -gt 0 ]]; then
  echo ""
  echo "Skipped:"
  for s in "${skipped[@]}"; do echo "  - $s"; done
fi
echo ""
