---
title: Getting started with this second brain
type: note
tags: [onboarding, schema]
sources: [AGENTS.md, SKILL.md]
updated: 2026-09-22
---

# Getting started

This repo is an LLM-wiki **second brain**. The human curates sources; the AI
maintains `_wiki/`. Schema: [[llm-wiki]] and `AGENTS.md`.

## First hour

1. Open `_wiki/index.md` — it is the catalog.
2. Drop raw files somewhere local (or into a folder next to this repo).
3. Ask: 「ingest <path or URL>」. The AI writes thematic pages, updates the
   index, and appends `_wiki/log.md`.
4. Ask: 「rebuild the graph」. Open `_wiki/graph.html`.
5. Put secrets only in `notes/account/` (git-ignored).

## Everyday prompts

| You say | What happens |
|---------|----------------|
| 我们关于 X 有哪些信息？ | Query: read index, then pages, cite sources |
| ingest \<source\> | Fold a source into notes/entities/concepts/projects |
| lint the wiki | Orphans, broken `[[links]]`, missing sources |
| rebuild the graph | Regenerate `_wiki/graph.html` |
| 同步知识 / sync with \<peer\> | [[llm-wiki]] brain-sync with another brain |
| write a diary | Draft in `notes/Diary/` |
| 创业想法 / 压力测试 | Six-round venture stress-test |
| 钉钉 / dws | Live DingTalk via `dws` (router skill) |
| 飞书 / lark-cli | Live Feishu via `lark-cli` (router skill) |
| link 我的文档 / WPS junctions | OS links to WPS / OneDrive / Google Drive |
| 同步到 WPS | Copy `notes/` `_wiki/` `_draft/` into WPS |
| rclone / 同步到 Google Drive | Offsite copy via rclone |
| 上班 / online、下班 / offline | Pull, or review then commit and push |
| 从公司大脑派生我的第二大脑 | Fork a personal superset |
| 用某 Agent 发消息 | Named-agent send; roster starts empty |

## Skills installed here

- `.github/skills/brain-sync/` — push/pull sanitized wiki pages between brains
- `.github/skills/wiki-graph/` — local knowledge graph
- `.github/skills/docs-to-md/` — office files → `_docs/`
- `.github/skills/diary/` — personal diary loop
- `.github/skills/venture-stress-test/` — 创业项目六轮压力测试
- `.github/skills/dingtalk-cli/` — 钉钉 `dws` router (official bodies stay in the CLI package)
- `.github/skills/lark-cli/` — 飞书 `lark-cli` router
- `.github/skills/link-cloud-drive/` — WPS `mklink /J` / OneDrive (or Google Drive) folder links
- `.github/skills/backup-to-cloud-drive/` — wiki → WPS backup (Windows)
- `.github/skills/rclone-sync/` — Google Drive / OneDrive copy via rclone
- `.github/skills/fork-brain/` — fork a personal superset from a live company wiki
- `.github/skills/agent-teams/` — one default persona, `main`. Add roles or connect a bot only when requested
- `.github/skills/online-offline/` — 上班 pull / 下班 review, commit, push
- `.github/skills/git-sync-projects/` — repo registry (empty) and optional mechanical sync
- `.github/skills/second-brain-git-review/` — review gate before publishing this brain
- `SKILL.md` — spawn **another** brain from the public template

Template: https://gitee.com/paracraft/llmwikitemplate
