# Scripts

`init_brain.py` copies this template into a new folder, fills in the brain
name / owner, writes the owner entity page, and runs `git init`.

```bash
python scripts/init_brain.py --name ZhangSanDocs --owner "张三" --kind personal --dest ../ZhangSanDocs
python scripts/init_brain.py --help
```

Agents should follow the repo-root `SKILL.md` rather than calling this script
with guessed names.

## Link cloud folders (`link-cloud-drive`)

Keep the git checkout **outside** the synced tree so WPS / OneDrive / Google
Drive cannot corrupt `.git`. Then pull git-ignored raw folders back in as
OS links.

**Windows** (default: WPS junctions / `mklink /J`):

```cmd
scripts\link-cloud-drive.cmd
scripts\link-cloud-drive.cmd -Unlink
```

**Mac** (default: OneDrive symlinks):

```bash
bash scripts/link-cloud-drive.sh
bash scripts/link-cloud-drive.sh --status
bash scripts/link-cloud-drive.sh --unlink
```

Override a missed auto-detect with `-CloudDrive` / `--cloud-drive` (OneDrive
on Windows, Google Drive for desktop, …) or env `WIKI_CLOUD_DRIVE`.

See `.github/skills/link-cloud-drive/SKILL.md`. The reverse direction
(wiki folders **into** WPS) is `backup-to-cloud-drive`. Offsite copies to
Google Drive / OneDrive use `rclone-sync`.

## Installer release files

Use Python 3.9+ with a clean template. `template-files.json` lists the only
files copied and staged, plus the manifest itself and generated owner page.
A null value allows edits to a tool or its documentation. Seed data and
configuration use SHA-256 of the file bytes with CRLF normalized to LF.
When maintaining the template, review new paths individually before adding
them to this list. Recompute a changed seed only after verifying it contains
generic defaults. Never build a release manifest from a personalized brain.
