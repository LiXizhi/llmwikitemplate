---
name: lark-cli
description: >-
  Router for Feishu / Lark CLI. Use when the user mentions 飞书 / Lark / lark-cli,
  Feishu docs/drive/wiki/base/sheets/calendar/mail/IM/tasks/minutes/approvals,
  or wants this wiki brain to act in Feishu. Do not use for 钉钉 / DingTalk
  (that is the dingtalk-cli router). Never copy official lark-* skill bodies
  into this repo.
---

# Lark / 飞书 CLI — wiki-brain router

This repo does **not** vendor the official `lark-*` skills. They ship with
`lark-cli` and stay in sync via `lark-cli skills`. This file only routes.

> **When to activate:** 飞书 / Lark / `lark-cli`; Feishu docs, drive, wiki, Base,
> sheets, calendar, mail, IM, tasks, minutes, approvals, OKR; or "send this in
> Feishu". **Not** 钉钉 / DingTalk (use the `dingtalk-cli` router).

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

Do **not** install official `lark-*` into Cursor/Claude skill dirs (`npx skills add
larksuite/cli`). That injects ~28 skills into every chat header. This router is
the only skill that should be listed.

Do **not** improvise `lark-cli` flags. Before acting, pull the matching official
skill from the binary (always in sync with this `lark-cli` version):

```bash
lark-cli skills read lark-shared
lark-cli skills read <skill-name>
```

List names: `lark-cli skills list`. CLI itself: `lark-cli update`.
Install: `npm i -g @larksuite/cli`.

---

## This machine

| Item | Where |
| --- | --- |
| Binary | `lark-cli` (npm `@larksuite/cli`) |
| App + secret | `notes/account/lark-cli.md` (git-ignored). Never put secrets in `_wiki/`. |
| Auth | `lark-cli auth status` / `lark-cli whoami`. Login: follow `lark-shared`. |

`--as user` is the owner's Feishu account; `--as bot` is the app. Prefer
`--as user` for personal calendar / mail / drive / IM.

---

## Domain → official skill

| User intent | Skill |
| --- | --- |
| Auth, scopes, `--as`, config init | `lark-shared` |
| Calendar / rooms / free-busy | `lark-calendar` |
| IM / groups / cards | `lark-im` |
| Docx / wiki page body | `lark-doc` |
| Drive files / import / comments | `lark-drive` |
| Native `.md` in Drive | `lark-markdown` |
| Spreadsheets | `lark-sheets` |
| Base / 多维表格 | `lark-base` |
| Slides | `lark-slides` |
| Whiteboard | `lark-whiteboard` |
| Wiki spaces / nodes | `lark-wiki` |
| Tasks | `lark-task` |
| Mail | `lark-mail` |
| Contacts / name → open_id | `lark-contact` |
| Meetings / recordings | `lark-vc` |
| Minutes / 妙记 | `lark-minutes` |
| Approval | `lark-approval` |
| Attendance | `lark-attendance` |
| OKR | `lark-okr` |
| Spark / 妙搭 apps | `lark-apps` |
| Unknown OpenAPI | `lark-openapi-explorer` |

Full list: `lark-cli skills list`.

---

## Wiki-brain rules

- 飞书分享消息开头标注 `【AI 代发】`，包括以 `--as user` 发送的消息；
  分享文档开头注明“本文由 AI 整理”。图片或附件与带标记的摘要一起分享。
  标记只说明 AI 参与，不改变已核实的发送身份和接收范围。

- Prefer `+` shortcuts; run `--help` or `lark-cli schema …` if unsure.
- Writes/deletes: confirm intent; use `--dry-run` when available; never silently
  pass high-risk confirm flags (`lark-shared`).
- Do not dump Feishu message/mail/doc bodies into `_wiki/` unless the user asked
  to ingest. Credentials stay in `notes/account/`.
- Auth URLs: show the URL unchanged, then a QR from `lark-cli auth qrcode`.
- 钉钉 stays on **`.github/skills/dingtalk-cli/SKILL.md`**.

For personal sharing tests, resolve the current user with `whoami`, create the
document as that user in their personal library, then send to their verified
open ID. Read back both the document and message before reporting success.
