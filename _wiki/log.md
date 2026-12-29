---
title: Wiki Log
type: log
updated: 2026-09-22
---

## [2026-09-22] skill | online-offline, agent-teams, git review

Shipped sanitized copies of the recent second-brain skills. No personal
rosters, org IDs, memory, or repo lists:

- `online-offline` — fast status, then pull (上班) or review/commit/push (下班)
- `second-brain-git-review` — publish gate for this brain
- `git-sync-projects` — empty `projects.json` plus the runner; macOS maps
  `/mnt/<drive>/...` onto `~/...` when that top folder exists
- `agent-teams` — named-agent send, optional Stream / personal inbox, still
  an empty roster and no startup scripts
- `dingtalk-cli` — shell and send gotchas
- `brain-sync` — LF-normalized page hashes; skills stay out of wiki sync

`fork-brain` was already current. Left out salary, billing, activation codes,
and product-specific KeepWork/Paracraft runners.

## [2026-09-21] skill | fork-brain

Shipped `fork-brain`: fork a private personal superset from a *live* company
wiki (ask whose brain first; explain what knowledge it will carry; after
fork, ask whether to mount WPS / OneDrive / Google Drive; align upstream
via pull + brain-sync). Empty brains still use init-second-brain.

## [2026-08-24] skill | link-cloud-drive + backup-to-cloud-drive + rclone-sync

Shipped the cloud-drive trio from the LiXizhiDocs pattern (generic
`__BRAIN_NAME__` / `WIKI_CLOUD_DRIVE`, not founder-specific paths):

- `link-cloud-drive` — Windows WPS junctions (`mklink /J`); Mac OneDrive
  symlinks; `-CloudDrive` override for Google Drive for desktop
- `backup-to-cloud-drive` — one-way wiki → WPS copy (Windows)
- `rclone-sync` — registered-folder copy to Google Drive / OneDrive

Scripts: `scripts/link-cloud-drive.{cmd,ps1,sh}`.

## [2026-08-24] skill | rclone-sync

Shipped `rclone-sync` from the LiXizhiDocs pattern: copy registered local
folders to Google Drive / OneDrive via rclone. Default map pushes `_wiki/`
and `notes/` to `gdrive:<BrainName>/…` (OneDrive twins start disabled).
Tokens stay in rclone's own config, not `_wiki/`.

## [2026-08-22] skill | venture-stress-test + dingtalk-cli + lark-cli

Shipped three more skills from the LiXizhiDocs pattern:

- `venture-stress-test` — six-round startup stress-test (v6.5 body)
- `dingtalk-cli` — DingTalk `dws` router (official `dingtalk-*` bodies stay in the npm package)
- `lark-cli` — Feishu `lark-cli` router (official `lark-*` bodies stay in the CLI)

Credentials for the two CLIs: `notes/account/dingtalk.md` and
`notes/account/lark-cli.md` (git-ignored).

## [2026-08-21] init | LLMWikiTemplate

Published the public LLM wiki template at
https://gitee.com/paracraft/llmwikitemplate
Installer skill: https://gitee.com/paracraft/llmwikitemplate/raw/master/SKILL.md
Shipped skills: init-second-brain, brain-sync, wiki-graph, docs-to-md, diary,
venture-stress-test, dingtalk-cli, lark-cli.
