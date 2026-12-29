---
name: dingtalk-cli
description: >-
  Router for DingTalk / 钉钉 DWS CLI (`dws`). Use when the user mentions 钉钉 /
  DingTalk / dws / AliDocs, DingTalk docs/drive/wiki/aitable/calendar/mail/IM/
  todos/minutes/approvals, or wants this wiki brain to act in DingTalk. Do not
  use for 飞书 / Lark (that is lark-cli). Never copy official dingtalk-* skill
  bodies into this repo.
---

# DingTalk / 钉钉 CLI — wiki-brain router

This repo does **not** vendor the official `dingtalk-*` skills. They ship inside
the `dws` npm package. This file only routes.

> **When to activate:** 钉钉 / DingTalk / `dws` / alidocs.dingtalk.com; DingTalk
> docs, drive, wiki, AI 表格, calendar, mail, IM, todos, minutes, OA. **Not**
> 飞书 / Lark.

Live `dws` actions use this router. Folding a DingTalk dump into `_wiki/` is a
separate **ingest** (see `AGENTS.md`) — do not treat them as the same operation.

---

## IM personas: managed desktop tool only

Personal IM auto-reply bridges are retired. For DingTalk, Feishu/Lark or other
channel personas, use the owner’s supported managed desktop controls.
AIChat with Keepwork MCP is one optional adapter. Check the installed
version's actual capabilities first; if a channel or control is unavailable,
report that instead of starting a background script or inventing a tool name.

The managed tool must expose account, channel, running machine, enabled state,
status/errors, and explicit start/stop controls. Enable only on an explicit user
request. Opening this brain, logging in, “上班了” or “online” never starts a listener.
Do not generate, copy, launch or schedule a replacement personal IM bridge, or
silently take over another computer's subscriptions. Legacy stop/check commands
remain available for cleanup only; they must not restart the service.

One-off CLI reads and explicitly requested sends remain available. Named bot
reporting is separate from persistent persona auto-reply. Use the selected host’s
verified capabilities for that channel.

## Load official skills (required)

Do **not** install official `dingtalk-*` into Cursor/Claude skill dirs
(`dws skill setup`, `npx skills add`). That injects ~14 skills into every chat
header. `dws upgrade` will restore them if they were setup-managed — remove them
again. This router is the only skill that should be listed.

Do **not** improvise `dws` flags. Before acting, **Read** the matching official
`SKILL.md` from the installed CLI package (always in sync with this `dws`):

```text
$(npm root -g)/dingtalk-workspace-cli/share/skills/multi/<skill-name>/SKILL.md
```

Windows example:

`%APPDATA%\npm\node_modules\dingtalk-workspace-cli\share\skills\multi\dingtalk-doc\SKILL.md`

Always Read **`dingtalk-shared`** first, then the domain skill. Then `dws <service> --help` or `dws schema` if flags are still unclear.

CLI itself: `dws upgrade`. Install: `npm i -g dingtalk-workspace-cli`.

---

## This machine

| Item | Where |
| --- | --- |
| Binary | `dws` (`dingtalk-workspace-cli`) |
| AppKey / AppSecret | `notes/account/dingtalk.md` (git-ignored). Never put secrets in `_wiki/`. |
| Auth | `dws auth` / `dws profile`. Follow `dingtalk-shared`. |

Use `--format json`. Same profile for resolve + execute. Do not guess IDs.

### Agent shell gotchas

- **`dws` not found, or the shell is broken**: `dws` is a **Node CLI**, and every AI
  platform installs it somewhere different — so **never hard-code its install path**.
  Resolve at runtime: `command -v dws`; if that misses, ask the platform for its
  Node global bin dir (`npm prefix -g` / `npm root -g`) and prepend that dir to `PATH`
  for the call.
  Separately, if plain coreutils are missing (`dirname` / `head` / `ls` not found),
  prepend the shell's standard bin dirs (e.g. `/usr/bin:/bin`) and re-test — that is a
  broken shell environment, not a `dws` problem. Two independent failures; fix the one
  you actually observe.
- **`--user <userId>` is unreliable** — `chat message send` can fail with
  `cannot resolve userId ... to openDingTalkId`. Resolve the person first
  (`dws contact +search-user --keyword <姓名>`) and pass **`--open-dingtalk-id`**.
- **`dws` cannot upload a local file to a mediaId** (no local → mediaId command). A
  local `.png`/`.jpg` sent with `--msg-type file --file` arrives as a **downloadable
  file attachment, not an inline image**. Inline rendering needs a public URL in
  Markdown `![](url)` (user identity) or `--msg-type image --image-url` (bot).
- Send file attachments with a **human-readable filename** — recipients see it verbatim.
  Copy to a temp path with that name first, send, then delete the copy.
- `sendStatus` is async: call `dws chat message query-send-status --open-task-id <id>`
  and require `"sendStatus": "SUCCESS"` before reporting success.

---

## Domain → official skill

| User intent | Skill | `dws` prefix |
| --- | --- | --- |
| Auth, URL types, product disambiguation | `dingtalk-shared` | (contract) |
| Name / 工号 / 职责 search | `dingtalk-aisearch` | `dws aisearch` |
| AI 表格 / 多维表 | `dingtalk-aitable` | `dws aitable` |
| Calendar / rooms | `dingtalk-calendar` | `dws calendar` |
| IM / groups / bots | `dingtalk-chat` | `dws chat` |
| userId → profile / 完整手机号 | `dingtalk-contact` | `dws contact` |
| 在线文档 adoc body | `dingtalk-doc` | `dws doc` |
| 钉盘 files / folders | `dingtalk-drive` | `dws drive` |
| IM/OA event stream | `dingtalk-event` | `dws event` |
| Mail | `dingtalk-mail` | `dws mail` |
| 听记 | `dingtalk-minutes` | `dws minutes` |
| Todos | `dingtalk-todo` | `dws todo` |
| Wiki spaces / nodes | `dingtalk-wiki` | `dws wiki` |
| OA / 考勤 / sheet / DING / 日志 / 招聘 / `.md` / profile | `dingtalk-misc` | see that skill's index |

---

## Wiki-brain rules

- Writes: confirm intent; `--yes` only after the user agrees when the runtime asks.
- Do not dump DingTalk message/mail/doc bodies into `_wiki/` unless the user asked
  to ingest. Credentials stay in `notes/account/`.
- 飞书 stays on **`.github/skills/lark-cli/SKILL.md`**.
