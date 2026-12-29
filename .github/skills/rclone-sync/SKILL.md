---
name: rclone-sync
description: >-
  Copy or sync registered local folders to and from Google Drive or OneDrive
  using rclone. Use when the user asks to rclone a folder, push/pull/sync to
  Google Drive or OneDrive, authorize those remotes, or register a new folder
  mapping. Do not use for local folder links (link-cloud-drive), WPS
  (backup-to-cloud-drive), or GitHub backups.
---

# rclone-sync — Google Drive / OneDrive

Copy **registered** local folders to and from **Google Drive** or **OneDrive**
via [rclone](https://rclone.org). This is an offsite path next to a WPS
backup; it is not a replacement for git or the local cloud-client links.

> **When to activate:** the user says "rclone …", "push/pull/sync to Google
> Drive / OneDrive", "authorize gdrive/onedrive", or "register this folder for
> rclone". **Not** local folder links (`link-cloud-drive`), **not** WPS
> (`backup-to-cloud-drive`).

---

## New computer (local links first)

This skill **copies** to Drive. It does **not** create `我的文档/` etc.

- **Windows:** WPS (or another client) junctions via `link-cloud-drive`.
  rclone can then push those folders to OneDrive / Google Drive as an
  offsite copy.
- **Mac:** OneDrive symlinks via `link-cloud-drive`. Do **not** rclone
  `--push` / `--pull` a folder that is already a symlink into
  `onedrive:__BRAIN_NAME__/…` — that is the same tree.

Follow `.github/skills/link-cloud-drive/SKILL.md`.

---

## Direction & safety (read before running)

- **Named folders only.** Paths live in `folders.json`. If the user names a
  folder that is not registered, **ask** for `local`, `remote`, and `direction`,
  then add the entry — do not invent a remote path.
- **Default is push + additive.** `rclone copy` local → remote. Files deleted
  locally stay on the remote.
- **`--delete` is an exact mirror** (`rclone sync`) and removes extras on the
  destination. Use only when the user explicitly wants that.
- **`--pull` writes into the local folder.** Confirm first if the destination
  is git-tracked (`_wiki/`, `_draft/`) or a live WPS junction / OneDrive symlink.
- **`--bisync` is bidirectional** and needs a first-time `--resync`. Do not
  use it unless the user asked for two-way sync.
- **`notes/account` is never transferred.** Tokens live in rclone's own
  config (`%APPDATA%\rclone\rclone.conf` on Windows), not in `_wiki/` and
  not in `folders.json`.
- **Dry-run on a first real run** (new machine, new remote, or new folder).

---

## Quick start

On Windows use native `py` / `rclone.exe`. Do not route this through WSL.

```powershell
# rclone version + remotes + registry
py .github/skills/rclone-sync/rclone_sync.py --status

# install rclone and create the gdrive / onedrive remotes (browser login)
py .github/skills/rclone-sync/rclone_sync.py --setup
py .github/skills/rclone-sync/rclone_sync.py --setup gdrive

# see registered folders
py .github/skills/rclone-sync/rclone_sync.py --list

# preview, then copy
py .github/skills/rclone-sync/rclone_sync.py wiki-gdrive --dry-run
py .github/skills/rclone-sync/rclone_sync.py wiki-gdrive

# large trees: recent files first, then the rest (additive copy skips already-copied)
py .github/skills/rclone-sync/rclone_sync.py notes-gdrive --max-age 1y --order-by modtime,descending
py .github/skills/rclone-sync/rclone_sync.py notes-gdrive --order-by modtime,descending

# other direction / exact mirror / every enabled folder
py .github/skills/rclone-sync/rclone_sync.py wiki-gdrive --pull
py .github/skills/rclone-sync/rclone_sync.py wiki-gdrive --delete
py .github/skills/rclone-sync/rclone_sync.py --all --dry-run
```

One-shot (no registry edit): `--local PATH --remote gdrive:Some/Path --push`.
After it works, offer to add it to `folders.json`.

Linux / WSL / Mac: same commands with `python3` instead of `py`.

---

## First-time setup

1. `--status`. If rclone is missing, `--setup` installs it (`winget` on
   Windows).
2. `--setup gdrive` and/or `--setup onedrive`. A **browser login** must
   complete on this machine. If the agent cannot finish OAuth, give the
   human this command and wait:

   ```text
   rclone config create gdrive drive
   rclone config create onedrive onedrive
   ```

   Remote names must stay **`gdrive`** and **`onedrive`**.
3. Re-run `--status`. `rclone listremotes` should show those names. Then
   dry-run one folder.

Reconnect later: `rclone config reconnect gdrive:` or `onedrive:`.

Optional note (no tokens): after the first successful auth, you may record
only the remote names in `notes/account/rclone.md`. Never copy
`rclone.conf` into `_wiki/` or git.

---

## `folders.json`

```json
{
  "wiki-gdrive": {
    "local": "_wiki",
    "remote": "gdrive:__BRAIN_NAME__/_wiki",
    "direction": "push"
  }
}
```

| Field | Meaning |
|-------|---------|
| `local` | Repo-relative path, or an absolute path stable on this machine |
| `remote` | `gdrive:path` or `onedrive:path` (forward slashes) |
| `direction` | `push` (default), `pull`, or `bisync` |
| `exclude` | Extra rclone `--exclude` patterns (optional) |
| `enabled` | `false` skips the entry during `--all` |

Default seeded entries push `notes/` and `_wiki/` to
`gdrive:__BRAIN_NAME__/…`. OneDrive twins are registered but `enabled: false` until the user authorizes
that remote. Additional folder mappings are in `folders.example.json`.

Always excluded: `.git/**`, `account/**`, `notes/account/**`, Office lock
files, `desktop.ini`, `Thumbs.db`, `.DS_Store`.

---

## Agent workflow

1. Read this file. Run `--status`.
2. If rclone or the named remote is missing → `--setup`, or hand the
   `rclone config create` line to the human and stop until they finish.
3. If the folder is not in `folders.json` → ask, then add it (look at
   `folders.example.json` for shape). Do not guess a Drive path.
4. Dry-run the named folder (or `--all` if they asked for everything).
5. Show the dry-run summary. Run for real only if they asked to actually
   copy / they confirmed the dry-run.
6. Report rclone's exit code and what moved. Do not commit `rclone.conf`.

---

## Rules

1. **Never invent remotes or paths.** Register first.
2. **Default stays additive.** No `--delete` / `rclone sync` unless asked.
3. **No `notes/account`.** The script refuses that local path.
4. **Host-native rclone.** Windows: `py` + `rclone.exe`. Not WSL wrappers.
5. **OAuth is the human's.** Do not paste tokens into chat, `_wiki/`, or git.
6. **Local links, WPS backup, and git stay on their own skills.**
