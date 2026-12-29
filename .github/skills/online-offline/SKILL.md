---
name: online-offline
description: 上班、开工、online 时快速检查并拉取相关 Git 项目；下班、睡觉、offline 时先快速分流，再审核、提交并推送。首次实际状态优先返回，不等待慢仓库或完整内容审核。
---

# Online / Offline

这是交接工作状态的技能：**第一轮必须快，pull 快速推进，commit 谨慎审核。**
上班 / 开工 / online → 拉取；下班 / 睡觉 / offline → 审核后 commit + push。
用户明确要求仅检查、仅 commit 或指定项目时，以该范围为准。只有“online-offline”而没有方向时，先给快速状态，再询问方向；不猜测并执行写操作。

## 第一轮：先返回实际状态

立即告诉用户正在快速检查。从开始检查计时，首份有实际状态的输出目标为 **5 秒内**，最迟约 **10 秒**返回已取得的部分结果，不等待最慢仓库。这是执行目标，不是硬实时保证；尚无结果也如实列出检查中的项目，不能用一句“正在处理”冒充实际状态。

1. 读取 [项目清单](../git-sync-projects/projects.json)，加上本次会话实际操作过的 Git 仓库；显式项目范围优先。不要递归扫描整个磁盘或代码根目录。
2. 优先使用已知实际路径；注册路径不存在时，将 `c:/` 或 `/mnt/<drive>/` 形式后的相对部分映射到本机代码根（通常是当前第二大脑的父目录，或家目录下的同名树）。保留子目录结构。用 Git 核验根路径并按实际工作树去重，不因共享 remote 而合并不同 worktree。缺失项目报告跳过，不创建目录。
3. 并行只读探测，最多 4 个仓库同时进行；每个探测设约 3 秒超时。使用可短时返回的工具或子进程超时，不在首次工具调用中串行等所有项目；读取已完成结果即可输出，未完成项标“检查中”。
4. 只查分支、改动数量、缓存 upstream 的 ahead/behind、冲突和未完成 Git 操作。可用 `git --no-optional-locks status --porcelain=v2 --branch -z --untracked-files=normal`；按 NUL 解析，未跟踪目录计为目录项而非精确文件数。操作状态通过 `git rev-parse --git-path` 定位 merge/rebase/cherry-pick/revert 状态，兼容 worktree 的 `.git` 文件。

**此时不读完整 diff、不扫描 wiki、不跑测试、不等 fetch、不加载全部项目的长篇文档。**适用仓库规则在首次输出后、写操作前读取。

输出紧凑表格：

| 项目 | 改动 | 同步状态（本地缓存） | 建议动作 |
|---|---|---|---|
| 实际项目名 | 修改项数 / 检查中 | 领先、落后、分叉、未知 | fetch 后 pull / 待审核提交 / 需要处理 |

紧接一句明确建议，例如“3 个可先拉取，2 个需要审核后提交，1 个已有冲突”。缓存同步状态可能过期；“待审核提交”不表示内容已安全。

## 第一轮之后：共同规则

- 读取各仓库适用的 `AGENTS.md`，核验分支、upstream、实际 fetch/push 目标。清单或 `AGENTS.md` 写明必须使用的分支时（例如某仓库固定 `origin/dev`），分支不符就报告，不擅自切换。detached HEAD、缺 upstream、目标不明确或已有 Git 操作时暂停该仓库。
- fetch 最多并发 4 个；**每个网络命令超时 15 秒**，不自动反复重试。不依赖系统一定有 `timeout` 命令，可用可用执行工具或 Python 子进程实现真正的超时终止；工具仅提前返回不等于命令已停止。不能终止的后台命令须标为仍在运行，同仓库不启动重叠写操作。
- fetch 失败或超时，不用旧的远端引用继续整合。push 超时可能已被远端接受，标为“结果待核实”，不当作确定失败重推。
- 各仓库独立推进，某个仓库阻塞不拖住其它仓库。同一工作树的 Git 写操作必须串行。
- 不自动 stash、临时提交以绕过关卡、丢弃文件、取消用户暂存、强推或改写历史。不调用旧 `git_sync_projects.py sync/continue` 一键 rebase/stage 流程；这里只复用清单。
- 第二大脑在整合、提交、推送前读取并遵循 [second-brain-git-review](../second-brain-git-review/SKILL.md)。快速状态不代替审核，其本地新增知识词条及最终提交审批仍适用；已明确批准且内容未变化的不重复询问。

## 拉取远端引用后的只读检查

在每个项目根目录运行 `python3 <brain>/.github/skills/online-offline/sync_gate.py <fetched-tip>`。
使用本轮 fetch 核实的提交号。整合前及提交推送前检查 JSON，覆盖未跟踪、暂存、
工作区、冲突及分支历史。双向合计至少 100 个提交、至少 100 个路径、资产、
非文本或新增超过 100 KiB 的 HTML 会触发审核。退出码 2 且返回
`decision=agent_review` 时逐项审核原因及文件，保留私密资料在本地。
退出码 0 仍须按仓库规则审核内容。其他错误或没有有效 JSON 时先排查。
脚本不执行提交或推送，也不检测所有秘密。

## 个人任务：上班汇总、下班核对

按 [personal-task-management](../personal-task-management/SKILL.md) 的 `config.json`
中 `hooks.online` / `hooks.offline` 开关调用一次；模板默认关闭，配置缺失时跳过。

- 上班首轮实际 Git 状态返回后，汇总今日到期、逾期、无截止任务摘要和已启用日历的
  今日安排、冲突；任务接口不拖延首轮 5–10 秒状态反馈。
- 下班核对今日及当前会话涉及的事项，列待收尾项和建议，只对用户明确交代的变更
  写回。不凭 Git 提交、测试通过或日程结束标记完成，不自动延期或发送群报告。
- 单个来源失败不阻塞 Git 流程；仅检查 Git、仅 commit、仅启动/监听消息服务等
  限定请求不触发任务管理。不创建定时任务。
- 本技能是调用方，个人任务技能不反向启动本技能；同次上下班只汇总一次。

## 上班：直接 pull，异常再处理

1. fetch 已确认的远端，核验 upstream tip；每个项目准备好就推进，不等所有 fetch 完成。
2. 工作区干净且无进行中的操作时，能快进用 `git merge --ff-only <upstream-tip>`；已包含远端无需合并。分叉时用 `git merge --no-commit <upstream-tip>`，检查结果后创建必要 merge commit，不默认 rebase，也不依赖用户的 `pull.rebase` 配置。
3. 脏工作区先保留现场，报告跳过整合及建议，不自动提交工作内容。未跟踪文件可能被覆盖也不能忽略。
4. 无语义歧义的机械冲突可以解决，检查未合并路径与实际 diff。语义取舍不明时，给具体文件、双方差异及建议，等待决定；不整文件盲选 ours/theirs，不自动 abort。
5. 不顺带 push，不提交其它本地工作内容。第二大脑必要合并提交同样经过其审核流程。

## 下班：先分流，再 commit + push

1. 根据快速状态确定审核顺序，先处理改动小且明确的仓库。检查 staged、unstaged、未跟踪候选内容及每个 outgoing commit；不能只看最终净 diff，历史新增后删除的秘密仍会被推送。干净工作区也检查未推送提交。
2. 仅审核实际变化及必要上下文，不全盘审计仓库、不遍历 git-ignored 原始资料、不默认跑完整测试套件；仓库强制检查及冲突修改必要的针对性验证仍执行。大 diff 必须分段读，截断不等于审核完成。
3. 排查临时文件、编辑器 swap、凭据/私人资料、异常大文件、意外删除与明显无关内容。秘密只报告位置和类型，不输出值。
4. 对 LLM wiki 检查错误归类、重复知识条目、来源缺失、一源一页或会议原文堆砌、原始资料误入 wiki、未标记的事实矛盾；需要查重时按 `_wiki/index.md` 定位相关页，不扫描整个知识库。发现问题先指出，不为了提交而自动重写知识内容。
5. 给出具体建议：全部可审核提交、仅部分可提交、需要先整合远端，或某文件需人工判断。大改动或存疑内容单列为待审核，不让其拖住其它项目，也不能宣称整批已检查。可安全拆分时提交其余部分；若原有暂存会夹带未批准内容，暂停，不擅自取消暂存。
6. 对审核通过且已满足必要审批的内容，显式暂存路径/块，复查 staged diff、`git diff --cached --check` 和未合并路径，使用反映实际改动的 message 提交；空暂存不建空提交。普通仓库的明确合理改动在本次 offline 授权内继续，无需机械重复确认。
7. fetch 后整合远端：快进优先，分叉 merge，遵循上班流程的冲突处理。若排除的本地改动使工作区仍脏，暂停整合，保留已完成提交并报告；不自动 stash。第二大脑还要审核入站内容及最终合并结果。
8. 检查全部待推送提交与已审核内容一致后，用明确远端及 `HEAD:refs/heads/<已确认分支>` 推送，不靠可能推多个分支的默认配置。远端移动或拒绝推送时报告，不能强推或无限重试。

## 汇报与验收

最终列各项目已完成动作、commit SHA（如有）、整合/推送结果及遗留事项；启用个人任务联动时附简短清单及写回结果。失败、跳过、待审批、仍在运行与结果未知分开标注。
给明确下一步建议；需要用户的是具体判断，不把“人工处理”泛化为要求用户手动敲命令。若技能规则导致确认，链接对应规则并简述原因。

维护本技能时走查以下场景；文档流程不等同于自动强制执行器，不虚称已实测时间保证：

- 单个 status 很慢：先输出其它实际结果，慢项标检查中，不等待整体完成。
- fetch 超时：首轮已返回，受影响项目标远端未知，其它项目继续。
- 干净且远端领先 / 已有未推送提交：分别快进 / 审核历史后推送。
- 分叉、语义冲突、脏工作区或已有 merge：保留现场，给具体建议，不丢弃改动。
- 敏感内容、临时文件、不合理 wiki 新词条或大 diff：速度要求不绕过审核与审批。
- 多仓库部分完成：不以“全部同步成功”掩盖遗留内容。

创建或修改本技能本身不代表用户要求立即执行所有项目的同步。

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
