# LLM Wiki Template — 个人 / 企业第二大脑

Git 上的 **LLM wiki（第二大脑）** 模板：三层知识仓库 + 可安装 Skills。
给个人或企业一个名字，就能在本地初始化一份新的工作空间。

- 中国用户可选 [Gitee](https://gitee.com/paracraft/llmwikitemplate)，国际用户可选 [GitHub](https://github.com/LiXizhi/llmwikitemplate)。
- [GitHub 安装入口](https://raw.githubusercontent.com/LiXizhi/llmwikitemplate/master/SKILL.md)
- **安装技能（公开链接）：**
  https://gitee.com/paracraft/llmwikitemplate/raw/master/SKILL.md
- 模式来源：[Karpathy LLM wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)

任何 AI 客户端（Cursor、Claude Code、Codex、Copilot、对话里贴 URL）只要装了
这份 `SKILL.md`，就可以初始化本地第二大脑，并带上 Brain sync、知识图谱等技能。

从 **已有公司大脑** 派生私人超集：建议 2 个 GIT 仓库（公司脑日常不用，自己的脑经常用）。
不想 DIY 就对 AI 说 **「从公司大脑派生我的第二大脑」**。Fork 后再问 WPS / OneDrive 要不要 mount。见
`.github/skills/fork-brain/Fork-brain.md`。

---

## 多个角色共用一个第二大脑

新建个人或团队大脑时，默认只有一个通用主角色 `main`，由当前助手担任。它没有绑定账号、机器人、定时任务或自动回复。可按需添加其他角色。

[Agent Teams](.github/skills/agent-teams/PORTABLE.md) 用 Markdown 和 JSON 保存角色、共享记忆、交接、回复规则与定时任务。Codex、Grok、AIChat 或其他有文件访问权限的助手均可读写。无需特定服务或常驻进程。可直接对助手说：

- “创建调研员和编辑两个角色，共用知识库，分别保存工作进度。”
- “恢复编辑角色，读取上次交接，列出下一步。”
- “每个工作日北京时间上午九点，让编辑整理一份内部摘要。”
- “为项目群拟定机器人回复规则，先预览，不发送。”

定时执行需要当前客户端提供调度能力。自动回复需要受支持的通道和明确授权。默认全部关闭。
同步工作大脑请另建**私有仓库**。公开模板仅用于安装，切勿向其推送个人资料。

## 一分钟初始化

在任意已能跑 agent 的对话里：

1. 把上面的 **SKILL.md 公开链接** 发给 AI（或把本仓库放到工作区）。
2. 说：**「初始化第二大脑」**。
3. 输入大脑名字（人名或企业名，例如 `张三` / `AcmeCorp` / `帕拉卡团队`）。
4. 选 `personal` 或 `company`，确认本地目录。

机械步骤也可以自己跑（在本仓库根目录）：

```bash
python scripts/init_brain.py --name ZhangSanDocs --owner "张三" --kind personal --dest ../ZhangSanDocs
python scripts/init_brain.py --name AcmeDocs --owner "Acme" --kind company --dest ./AcmeDocs
```

在模板根目录运行时，默认在同级创建新大脑。

**不要**对本模板的正式 checkout 执行 `--in-place`。那会把模板本身改成某个人的大脑。

---

## 数据与同步边界

安装器按[文件清单](scripts/template-files.json)复制，检查初始配置，跳过个人文件。
Git 默认忽略未列出的根目录。整理知识时优先补充已有主题，并保留来源。
[团队同步](.github/skills/brain-sync/SKILL.md)对个人 docs/ 提炼去敏，
对单独授权的项目目录提供可预览的增量镜像，默认关闭。
[Git 检查](.github/skills/online-offline/SKILL.md)会提示大批量变更、资产及大型 HTML。

## 新大脑里有什么

```
<YourBrain>/
  AGENTS.md / CLAUDE.md     # 身份 + ingest/query/lint/sync 规则
  SKILL.md                  # 同一份安装器，可再开下一个大脑
  _wiki/                    # 知识层（index / log / notes / entities / …）
  _draft/                   # 本地草稿、原型及实验，默认不入 Git
  _project_docs/            # 可选的外部项目文档镜像，获授权后生成
  _docs/                    # 原始文档的 markdown 镜像
  .github/skills/
    brain-sync/             # 和第二大脑网络互相同步
    wiki-graph/             # 生成本地 _wiki/graph.html
    docs-to-md/             # docx/pptx/xlsx → _docs
    diary/                  # 个人日记共写循环
    venture-stress-test/    # 创业想法六轮压力测试
    dingtalk-cli/           # 钉钉 `dws` 路由（不内置官方 skill 正文）
    meeting-ingest/         # meeting archive and durable knowledge ingestion
    agent-teams/            # 角色、记忆、交接、回复规则与定时任务
    project-management/     # DingTalk / Feishu progress, docs, images, issues
    personal-task-management/ # TODO、个人任务 / 项目事项 / 日历，JSON 配置
    lark-cli/               # 飞书 `lark-cli` 路由
    link-cloud-drive/       # WPS mklink / OneDrive（或 Google Drive）本地链接
    backup-to-cloud-drive/  # wiki → WPS 备份（Windows）
    rclone-sync/            # rclone 复制到 Google Drive / OneDrive
    fork-brain/             # 从已有公司大脑派生私人超集
    online-offline/         # 上班拉取 / 下班审核后提交推送
    git-sync-projects/      # 空的仓库清单 + 可选的机械 sync
    second-brain-git-review/ # 发布本大脑前的审核关卡
    init-second-brain/      # 本安装器
```

打开新目录作为工作区之后即可问：「我们关于 X 有哪些信息？」或
「ingest 这份材料」。也可以说「TODO」配置个人任务管理：选择平台、组织和默认
目标后使用；来源和上下班联动默认关闭，不带入模板作者的个人配置。
此技能随新大脑自动复制；已有大脑需另行更新技能和入口，并保留自己的配置。

---

## 装到客户端

| 客户端 | 做法 |
|--------|------|
| 任意对话 | 粘贴 raw `SKILL.md` URL，说 follow this skill |
| Cursor | 存到 `~/.cursor/skills/init-second-brain/SKILL.md` |
| Claude Code | 存到 `~/.claude/skills/init-second-brain/` |
| npx skills | `npx skills add https://gitee.com/paracraft/llmwikitemplate` |

细节见 [`SKILL.md`](SKILL.md)。

---

## 本仓库不是知识库成品

这里只有 **schema + skills**。不要把别人的日记、财务、钉钉全量、账号密码拷进来。
初始化之后，知识写进新大脑的 `_wiki/`。

许可证：Mulan PSL v2（见 `LICENSE`）。
