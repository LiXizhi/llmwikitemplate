---
name: agent-teams
description: >-
  Set up or recover a team of agents sharing a second brain. Manage role
  prompts, memory, handoffs, reply policies, native schedules and named bot
  messages across Codex, Grok, AIChat and other file-capable agents.
---

# Agent Teams

## One brain, independent roles

Read [PORTABLE.md](PORTABLE.md) for setup, recovery, memory writes, reply
rules and schedule reconciliation. Any client can use the Markdown and JSON
directly. The optional `team.py` works offline. Provider tools are adapters.
They are needed only for live features such as native jobs or delivery.

- “Set up a team” / “建立团队” → maintain `agents.json` and
  `team/<id>/role.md`. Use one stable ID across models.
- “Resume as …” / “恢复角色” → `python3 team.py recover <id>`, then read
  relevant wiki sources. Save a concise handoff before switching roles.
- “Schedule …” / “设置定时任务” → draft a job, compare native schedules,
  install only the requested job and verify it. Setup alone starts nothing.
- “Auto-reply rules” / “自动回复规则” → prepare a scoped policy and preview
  synthetic cases. Live replies require explicit authorization and supported
  native controls. Never schedule a chat poller.
- “Send as …” → use the named identity instructions below. One-off sends
  do not activate a persona.

维护使用者自己的 AI 助手名单、职责，以及可选的对外通道。默认仅有通用主角色 `main`，由当前助手担任。
不带原作者的机器人、组织、账号、联系人或记忆，也不自动创建或启动机器人。

> **When to activate:** "我有哪些 Agent"、"AgentTeams"、"用某个 Agent 发钉钉"、
> "dws connect"、"给别人一份可复制的 Agent 团队模板"。

## 文件

| 文件 | 用途 |
|---|---|
| `agents.json` | 使用者填写的助手名单；默认 `owner` 为空，`agents` 仅含未绑定账号的 `main` |
| `agents.schema.json` | 名单结构；保留跨平台扩展字段 |
| `agents.local.json.example` | 空的本机配置起点 |
| `agents.local.json` | 本机路径与覆盖项，git-ignored |
| `memory/` | 可选的本地记忆副本，git-ignored，不随模板分发 |

名单为空就说明尚未配置，不虚构团队，不猜测真人、账号 ID 或负责人。

## 管理名单

1. 先读 `agents.json`。
2. 根据用户提供的信息记录唯一 `id`、`displayName`、职责、`status`
   （`active` / `paused` / `retired`）。
3. 只有确需连接时，才把已核实的平台标识写入该助手的可选配置
   （例如 `dingtalk.orgProfile`、`robotCode`、默认群 `openConversationId`）。
   凭据放在 `notes/account/` 或平台自己的凭据存储，不写进名单。
4. 退役时标记 `retired`，保留身份历史。改角色前先读当前配置，保留无关字段。
5. 本机路径放 `agents.local.json`。模板不附带会自动加载它的启动脚本；
   需要 IM 分身时，使用所选平台支持的受管控工具，不生成监听脚本。

## 用指定 Agent 发送消息

“使用某个 Agent 汇报”选择的是**发送身份**。不必为此启动一段新的助手对话，
也不必打开 STREAM 监听。发送用现有 CLI 认证。

1. 从 `agents.json` 以 id 或 displayName 唯一匹配（忽略大小写），要求 `status: active`。
   读取该项上已登记的组织 profile、机器人标识和默认会话。无绑定、未启用或名称多义时
   说明缺项和候选，不替换成别的 Agent 或真人账号。
2. 用户未指定会话时，用该 Agent 登记的默认目标；指定其他目标时，在同一组织内解析唯一 ID，
   并确认该机器人在其中。不能把另一组织的会话 ID 和当前机器人组合。
3. 钉钉按 [dingtalk-cli](../dingtalk-cli/SKILL.md) 加载当前官方 chat skill 的机器人发送契约；
   飞书按 [lark-cli](../lark-cli/SKILL.md)。用户明确要求发送且目标、内容已确定时可直接执行；
   只说“完善发送能力”时只做预览（钉钉加 `--dry-run`）。参数来自登记信息与实际正文。
   多行内容用 argv 数组传递。凭据不写入登记表、项目或日志。
4. 检查结构化回执。退出码为零本身不代表成功。失败、部分成功或投递未知如实说明，
   未知结果不自动重发。缺认证时保留指定身份并报告原因。

同一份内容只发一次。若另有测试运行器已经按该 Agent 投递过报告，不要再用 CLI 手发一遍。

## Optional integration for personal IM under this brain’s policy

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

## 可选记忆归档

只有用户要求时，读取其有权限访问的助手资料，保存到本地 `memory/<agent-id>/`。
建议分开：`role.md`（职责）、`profile.md`（该助手的记忆）、`routines.md`（日程）、
`log/YYYY-MM.md`（近期日志）。记录来源和日期。禁止从别的大脑自动复制记忆，
也不默认建立每日同步。耐久且适合共享的知识经用户授权后按本脑 `AGENTS.md` 入库。
不要提交 `clientSecret`、PAT、API key。

## 分享此技能

从干净模板分享协议、示例、离线工具、schema 和仅含 `main` 的默认名单。排除整个工作中的 `team/`。
不要打包已经用过的整个目录。真实 `owner`、`agents`、平台 ID、人员/群组 ID、
组织名、私人文档链接、本机路径、启动脚本、记忆、日志和凭据都应排除。
即使某个平台 ID 不是密钥，也不应作为模板示例传播。

别人要建自己的团队：从干净模板安装，改写 `agents.json`，本机路径放 git-ignored 的
`agents.local.json`。每个机器人在其组织里单独建应用后再填写标识。
