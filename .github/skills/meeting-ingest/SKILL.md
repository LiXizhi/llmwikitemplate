---
name: meeting-ingest
description: >-
  Pull a meeting transcript from 腾讯会议 / 飞书妙记 / 钉钉听记 (or a paste), archive it
  as a structured docs/meetings/ note that keeps every detail, then ingest
  durable facts into _wiki/ and related docs/. Use when the user says 会议纪要 /
  录入会议 / ingest meeting, pastes a meeting link or transcript, or asks to fold
  a meeting into the second brain.
---

# Meeting ingest

两段：**归档**（逐字稿 → 结构化会议文档）→ **ingest**（耐久事实 → `_wiki/` 与相关 `docs/`）。
不为会议建 wiki 页；`docs/meetings/` 是源。

---

## 流程

1. 取得完整逐字稿（缺段如实说，不编）。发言人标签常因共享麦全标成用户自己，不确定就问。
2. 写成 `docs/meetings/YYYY-MM-DD-<kebab-slug>.md`（同日多场换 slug）。
3. 短列 takeaways；用户纠正后再 ingest。只说「录入」则停在这一步。
4. 按 `AGENTS.md` Ingest 折进已有 wiki / 相关 docs；更新 `_wiki/index.md`、`_wiki/log.md`；frontmatter 写 `ingested: YYYY-MM-DD`。

---

## 拉逐字稿

| 平台 | 识别 | 做法 |
| --- | --- | --- |
| 腾讯会议 | `meeting.tencent.com`（分享链 `/crm/<code>` 或 `/cw/<code>`） | **优先官方 `tmeet` CLI**，见下节；账号无权限或 CLI 确实不可用时才考虑用户导出 / 浏览器 |
| 飞书 | 妙记 / `feishu.cn` | `.github/skills/lark-cli` → `lark-minutes` / `lark-vc` |
| 钉钉 | 听记 / `shanji.dingtalk.com` | `.github/skills/dingtalk-cli` → `dingtalk-minutes` |
| 本地/粘贴 | 路径或全文 | 直接读 |

多场同名时消歧。手工凭据只在 `notes/account/`；`tmeet` 的 OAuth 凭证由 CLI 自行加密保管，不复制、不回显、不写进会议稿或 wiki。

### 腾讯会议：tmeet 优先（2026-10-10 实测 v1.0.18）

官方资料：[CLI](https://github.com/TencentCloud/tencentmeeting-cli)、[命令参考](https://github.com/TencentCloud/tencentmeeting-cli/blob/main/docs/command.md)。先用本机 `--help` 核对版本参数，不再按「腾讯会议无 CLI」处理。

1. 检查 `tmeet --version`、`tmeet auth status`。未安装时使用官方 npm 包 `npm install -g @tencentcloud/tmeet`；不需要批量安装它的全部 skills。
2. 未授权时执行 `tmeet auth login --no-browser`，把当次授权 URL 交给用户完成 OAuth，保持进程等待；过期才重新生成。网页登录不等于 CLI 授权。已有有效授权直接复用。
3. 分享短链不等于 `record_file_id`。按用户给定日期和会议所属时区（示例为 **Asia/Shanghai**）查询录制：

   ```powershell
   tmeet record list --start '2026-10-09T00:00:00+08:00' --end '2026-10-10T00:00:00+08:00'
   ```

   核对主题、`media_start_time`、文件起止时间；取得 `meeting_id` 和 `record_files[].record_file_id`。同名多场不可只按标题取第一场。列表按 `next_page_token` / `has_more` 翻页，必要时用 `record search --help` 查看搜索入口。
   同一录制的 `sharing_url` 可能与用户短链不同；需通过录制 ID、精确起始时间及必要的正文核对为同一文件，不要只比较短链字符串。
4. 读取完整转写，**先落盘到 git-ignored 临时目录**，不要直接打印巨大的原始 JSON：

   ```powershell
   tmeet record transcript-get --meeting-id <meeting-id> --record-file-id <record-file-id> |
     Set-Content -Encoding utf8 <temporary-path>/transcript.json
   ```

   检查业务成功状态后解析 `data.minutes.paragraphs[]`：`pid`、`start_time`、`end_time`、`speaker.user_name`、`sentences[].words[].text`。v1.0.18 时间为 `mm:ss` / `hh:mm:ss` 字符串，不能沿用旧 CDP 脚本按毫秒换算。实测不传 `--limit` 可返回全量；仍须检查 `more` 和段号。
5. 完整性：按数值 `pid` 去重排序；检查从首段开始、段号无缺口、`data.more === false`，并比较最后文字时间与录制时长。若 `more` 为真，用 `--pid` / `--limit` 继续，起始段可能重复，应去重并检查进度；不要用通用 `--page-token` 给转写翻页。若游标不前进或出现缺段，报告不完整，不能默认为全文。
6. 提取正文后依本技能结构化归档；不把原始 API 响应、用户标识、下载签名 URL、无关私密闲谈复制到教材或 `_wiki/`。自动说话人编号不等于真人身份。

遇到权限或套餐限制，先报告接口的实际错误，不自动申请扩大权限，不把网页可读当作 API 必然可读。可用用户导出的全文；浏览器仅作后备，遵守当前环境的浏览器工具限制。

### 腾讯会议分享页（CLI 不可用时的后备）

仅当 CLI 确实不可用时，使用用户导出的逐字稿或当前环境已有的浏览器工具读取已授权分享页。
页面能打开不代表逐字稿已完整加载；检查分页、首尾时间与录制时长。
只拿到 AI 摘要或片段时明确标注，不当作完整逐字稿。
需要登录时由用户完成登录；不要为读取会议新建系统计划任务或绕过运行环境限制。


---

## 归档（不是总结，也不存逐字稿）

**不要**把时间码/发言人流水贴进文件。**也不要**写成一页摘要。

用逐字稿**重排成结构化正文**：按议题/争论/产品线分节，把会上实际说清的内容写全——数字、人名、期限、报价、反对意见、未决分歧、原话里的硬条件都保留。读完应能还原会上谈过的实质，不能只剩结论。

**发言人：** 很多会是共享麦克风，平台可能把所有人标成录制账号本人。标签不可靠。能从内容（自称、点名、职责、口吻）确定的才写人名；对决议、待办、关键主张的归属吃不准时，**先问用户再落盘**，不要猜。问时列出不确定的几段原意，给出你的猜测供他改。

**材料校正：** 会上的 deck / 方案（HTML、PPT、文档）如果拿到了，URL 记进 frontmatter 的
`deck_url`。逐字稿是 ASR，**数字以材料为准**——口述与材料不一致处按材料写并在纪要里注明差异
（如数量或范围存在 ASR 误识别）；
材料里有而口述没提的项（如价格档位、周次细节）一并补上。

```markdown
---
title: <主题>
date: YYYY-MM-DD
platform: tencent | feishu | dingtalk | other
source_url: <可空>
deck_url: <可空>
participants: []
ingested: false
updated: YYYY-MM-DD
---

# <主题>

- 日期 / 平台 / 来源 / 参与人

## 决议与待办
- **<决议>** — 负责人 / 期限
- 待办：事项 / 负责人 / 期限

## <议题 1>
会上就此说清楚的全部要点（含分歧与依据）

## <议题 2>
…
```

语言跟会议走。密码、token、薪资、完整手机号不写入。

---

## Ingest

1. 先读 `_wiki/index.md`，写入已有 entity / concept / project / note。
2. 只折耐久事实；跳过寒暄与无关人事。不为会议本身建 wiki 页。
3. `sources:` 与正文引用 `docs/meetings/<file>.md`（及平台 URL）。
4. 相关 `docs/` 增量改，不复制一份纪要。
5. 与 wiki 冲突时 `> [!warning] Contradiction`，不覆盖。
6. 默认不 brain-sync；有 `share:` 或用户要求再同步。
