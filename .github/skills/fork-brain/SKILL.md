---
name: fork-brain
description: >-
  Recommend two git repos: a company brain (rarely opened) plus a
  personal fork used daily that periodically Brain-Syncs the company git and
  stays a superset. After fork, ask whether to mount WPS / OneDrive /
  Google Drive personal folders. Use when the user says 从公司大脑派生我的第二大脑,
  fork-brain, Fork-brain, Fork-Brain.md, 分叉大脑, 从公司大脑 fork,
  对齐上游, or 从公司大脑 pull.
---

# Fork-Brain

建议大家和我一样，有 **2 个 GIT 仓库**，一个是 **公司大脑（从来不用）**，再 Fork 一个公司大脑（改为自己的大脑，经常用，会定期 Brain-Sync 同步公司大脑的 Git 仓库，自己的大脑是公司大脑的超集）。

不想 DIY 的，也可以和 AI 说：**从公司大脑派生我的第二大脑。**

给人看的短说明：[Fork-brain.md](Fork-brain.md)。空仓库用 `llmwikitemplate` 的 init-second-brain，不要和本 Skill 混用。

> **何时启用：** 从公司大脑派生我的第二大脑 / fork-brain / Fork-brain / 分叉大脑 / 从公司大脑 fork / 对齐上游 / 从公司大脑 pull。

---

## 两个仓库怎么用

| 仓库 | 日常 | 是什么 |
|------|------|--------|
| 公司大脑（如 `ExampleTeamDocs`） | **从来不用** 写私人内容 | 团队共享源。clone 下来即可，需要时 pull。 |
| 自己的大脑（Fork） | **经常用** | 公司 wiki 的超集：公司页全收 + 私人页。定期 Brain-Sync 对齐公司 Git。 |

日常打开 Cursor / 对话，工作区应是 **自己的大脑**，不是公司仓。

回推公司必须走 [brain-sync](../brain-sync/SKILL.md) 的 `share:` + 去敏。禁止 `git push` 到公司 remote。

---

## 派生 — "从公司大脑派生我的第二大脑"

**未问清是谁的大脑、未说明会携带什么、未得到同意之前，禁止 clone。**

### 1. 问清身份

| 字段 | 说明 | 例 |
|------|------|----|
| **是谁的** | 姓名 + 英文仓名（`PascalCase` + `Docs`） | 张三 / `ZhangSanDocs` |
| **本地路径** | 默认 `../<BrainName>` | `../ZhangSanDocs` |
| **上游** | 默认 = 当前仓（应为公司脑） | `ExampleTeamDocs` |
| **个人兴趣** | 公司知识之外还要什么 | 日记、个人项目、学习笔记 |
| **私人 git remote** | 可选；**绝不能**是公司 remote | 空 / 私人 git 地址 |

若当前仓是私人脑，停下来：应从 **公司大脑** 派生。

### 2. 说明这个大脑会携带什么

用 `plan` 打底，讲白话，等「做」/ yes：

**会带上（仍是公司内部资料，不是公开站）**

- `_wiki/` 全部知识页
- `AGENTS.md` / `CLAUDE.md`（随后改成这个人的身份）
- 可移植 Skill（brain-sync、fork-brain、钉钉/飞书路由等）
- 上游登记：`role: upstream`，`pull: auto`，`push: manual`

**不会带上**

- `notes/account/`、密钥、token
- 日记原文、薪酬、人事评价
- 向公司仓 push 的权限
- 他人 AgentTeams 花名册

**之后**

- 日常只用派生仓；公司仓不必打开
- 定期在派生仓对齐上游（Brain-Sync 公司 Git）
- 私人页默认不回推；`share: [upstream]` 才去敏推回公司

### 3. 同意后 clone

在 **公司仓根目录**：

```bash
python .github/skills/fork-brain/fork_brain.py plan --name ZhangSanDocs --owner "张三" --dest ../ZhangSanDocs
python .github/skills/fork-brain/fork_brain.py create --name ZhangSanDocs --owner "张三" --dest ../ZhangSanDocs --yes
```

脚本：clone 公司仓 → `origin` 改名为 `upstream` 且禁止 push → 写 `peers.json` → 清空 sync state → 给无 `synced_from:` 的页打来源 → 将已有 Agent 花名册重置为仅含通用主角色 `main` 的默认名单。

改派生仓 `AGENTS.md` / `README`：这是此人的私人脑、公司 wiki 的超集、日常用这个仓。`CLAUDE.md` 保持 `@AGENTS.md`。

首次提交：`wiki: fork from <UpstreamName> for <Owner>`。不要 push 到公司 remote。告诉用户：以后打开 **派生仓**。

---

## Fork 之后：问要不要挂云盘

clone 和改身份做完后 **继续问**，不要默认挂载：

1. 有没有 **WPS 云盘 / OneDrive / Google Drive** 上的个人文件夹（`我的文档`、`我的PPT`、Books 等）？
2. 要不要 **mount 到这个第二大脑**（git-ignored 的 OS 链接，checkout 仍在云盘树外面，以免客户端弄坏 `.git`）？

| 用户说 | 做什么 |
|--------|--------|
| 没有 / 先不挂 | 记下，结束派生。以后可再跑 `link-cloud-drive`。 |
| Windows + WPS | 跟 [link-cloud-drive](../link-cloud-drive/SKILL.md)（`mklink /J`） |
| Mac + OneDrive | 同样跟 link-cloud-drive（symlink） |
| 只要异地拷贝 Google Drive / OneDrive | [rclone-sync](../rclone-sync/SKILL.md)，**不是**本地链接 |
| 只要把 wiki 备份进 WPS | [backup-to-cloud-drive](../backup-to-cloud-drive/SKILL.md)（Windows，仓 → 云盘，单向） |

派生仓若还没有这些 Skill（从公司仓 fork 时常没有），从 **`../llmwikitemplate`** 拷泛化版，避免复制其他人的本地设置：

- `.github/skills/link-cloud-drive/`
- `.github/skills/backup-to-cloud-drive/`
- `.github/skills/rclone-sync/`
- `scripts/link-cloud-drive.cmd` / `.ps1` / `.sh`

拷完再 **Read** 对应 `SKILL.md` 执行。未同意不要建 junction / symlink。

---

## 定期对齐 — "对齐上游" / "从公司大脑 pull"

在 **自己的大脑** 根目录。不要 `git merge upstream`（会盖掉私人 `AGENTS.md`）。

```bash
python .github/skills/fork-brain/fork_brain.py align
python .github/skills/brain-sync/brain_sync.py status --peer upstream
```

1. 上游本地仓若有 remote：`git -C <公司仓路径> pull --rebase`。
2. `align` 镜像公司 `_wiki/**/*.md`：新页拷入；已有 `synced_from:` 的覆盖正文，保留 `## Team comments` / `## Personal comments`；无 `synced_from:` 的私人页不覆盖（同路径则 Contradiction）。`log.md` 不覆盖；`index.md` 合并目录行。
3. brain-sync **Pull** 处理矛盾；然后 `mark-pulled --peer upstream`。
4. 追加 `_wiki/log.md`：`## [YYYY-MM-DD] align from <UpstreamName>`。

回推：只推 `share: [upstream]`，走 brain-sync **Push**。Auto 不推 NEW 页。

定时提示：`"run fork-brain align"` 或 brain-sync auto（上游已 `pull: auto`）。
