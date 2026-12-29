---
name: link-cloud-drive
description: >-
  Create the local OS links that pull git-ignored raw folders (我的文档,
  Documents, Books, …) into this checkout on a new computer. Windows
  defaults to WPS directory junctions (mklink /J); Mac defaults to
  OneDrive symlinks. Override the cloud root for Google Drive for
  desktop or OneDrive-on-Windows. Use when the user asks to set up a
  new machine, link 我的文档, recreate WPS junctions / OneDrive links,
  or a raw folder is missing after clone. Not rclone copy and not the
  WPS wiki backup.
---

# link-cloud-drive — new-computer folder links

Pull **git-ignored raw folders** (`我的文档/`, `Documents/`, `Books/`, …)
into the git checkout as OS links so the same repo-relative paths work
on every machine. The checkout itself stays **outside** the synced tree
so the client cannot corrupt `.git`.

> **When to activate:** new computer / new Mac / new Windows, "link
> 我的文档", "recreate junctions", "OneDrive links", "WPS mklink", or a
> raw folder is missing after clone. **Not** rclone (`rclone-sync`) and
> **not** the wiki→WPS copy (`backup-to-cloud-drive`).

---

## Which cloud, by OS

| OS | Default live raw tree | Link type | Script |
|----|----------------------|-----------|--------|
| **Windows** | **WPS** (`WPS云盘`) | directory junction (`mklink /J`) | `scripts/link-cloud-drive.cmd` |
| **Mac** | **OneDrive** | symlink (`ln -s`) | `scripts/link-cloud-drive.sh` |

These are **defaults**, not the only pairing. Point `-CloudDrive` /
`--cloud-drive` at any local synced root: OneDrive on Windows, Google
Drive for desktop (`G:\My Drive` / `我的云端硬盘`), a WPS folder on Mac,
etc. Do not invent a Drive letter if detection fails — **ask**.

Typical cloud roots (auto-detected; override if needed):

- **Windows WPS:** `%USERPROFILE%\WPSDrive\<id>\WPS云盘` or
  `%USERPROFILE%\Documents\WPSDrive\<id>\WPS云盘` — folders sit at the
  **cloud root** (`WPS云盘/我的文档`).
- **Mac OneDrive:** `~/Library/CloudStorage/OneDrive-*` or `~/OneDrive`
  — folders usually sit under **`__BRAIN_NAME__/`**
  (`…/OneDrive-Personal/__BRAIN_NAME__/我的文档`). A flat root that
  already contains `我的文档` / `Documents` is also accepted.

Override: `-CloudDrive "<path>"` / `--cloud-drive PATH`, or env
`WIKI_CLOUD_DRIVE` (Mac also accepts `WIKI_ONEDRIVE`).

---

## Quick start

**Windows** — WPS (or another client) signed in, then:

```cmd
scripts\link-cloud-drive.cmd
scripts\link-cloud-drive.cmd -Unlink
```

**Mac** — OneDrive signed in and `__BRAIN_NAME__/` (or the raw folders)
already visible locally, then:

```bash
bash scripts/link-cloud-drive.sh
bash scripts/link-cloud-drive.sh --status
bash scripts/link-cloud-drive.sh --unlink
```

Both scripts are idempotent. They only link **git-ignored** top-level
cloud folders. Git-tracked trees (`notes/`, `_wiki/`, …) are skipped.
`.claude`, `.obsidian`, `.venv` are **copied**, not linked.
`notes/account` is the one sub-folder link (credentials, git-ignored).

Add new raw folder names to `.gitignore` **before** linking, or `git
status` will pick them up.

---

## Agent workflow

1. Detect OS. If unclear, ask — do not run the Windows script on Mac or
   the other way around.
2. Confirm the cloud client is signed in and the raw folders exist on
   disk. If the first download is still running, wait — do not create
   links to an empty placeholder and call it done.
3. Inspect first:
   - Windows: `(Get-Item -LiteralPath '我的文档').LinkType` / `.Target`
   - Mac: `scripts/link-cloud-drive.sh --status` (or `readlink 我的文档`)
4. Run the matching script from the repo root. If detection is
   ambiguous or finds nothing, **ask** for the cloud-root path — do not
   guess a Drive letter or a `OneDrive-*` tenant folder.
5. Report what was linked, copied, already present, and skipped. A
   skipped git-tracked folder is expected.
6. Do not commit the links (they are git-ignored). Do not `rm -rf` a
   real folder to "fix" a clash — only remove a junction/symlink.

---

## Safety

- Removing a junction or symlink deletes **the link only**, never the
  cloud contents.
- Never overwrite a real folder that already exists in the checkout.
- If a raw folder is already a live OneDrive / Google Drive symlink,
  do **not** rclone `--push` / `--pull` that same folder to the same
  remote path — it is the same tree. rclone offsite copies of those
  raw folders are for a **different** remote (e.g. WPS local →
  OneDrive / Google Drive). See `rclone-sync`.
- `notes/account` stays cloud-backed and git-ignored. Never copy it
  into `_wiki/` or git.

---

## Related

- Wiki backup **into** WPS (Windows): `backup-to-cloud-drive`
- Offsite **copy** to Google Drive / OneDrive: `rclone-sync`
- Setup notes: `scripts/README.md`
