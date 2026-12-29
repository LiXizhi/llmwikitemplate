---
name: init-second-brain
description: >-
  Initialize a personal or company LLM-wiki second brain from the
  paracraft/llmwikitemplate repo. Asks for a brain name (person or company),
  scaffolds AGENTS.md / CLAUDE.md / _wiki / .github/skills (brain-sync,
  wiki-graph, docs-to-md, diary, venture-stress-test, dingtalk-cli, lark-cli,
  link-cloud-drive, backup-to-cloud-drive, rclone-sync, fork-brain,
  agent-teams, online-offline, git-sync-projects),
  and can install this skill into any AI client. Use when the user says
  初始化第二大脑, init second brain, create LLM wiki, 新建知识大脑, install
  llm wiki template, or pastes this skill URL.
---

# Init Second Brain

Turn any empty folder into a git-backed **LLM wiki / second brain**: a
three-layer knowledge repo (`raw sources` → `_wiki/` → `AGENTS.md` schema)
plus portable Skills. Pattern:
[Karpathy LLM wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).

**Template sources** — [Gitee](https://gitee.com/paracraft/llmwikitemplate)
or [GitHub](https://github.com/LiXizhi/llmwikitemplate).
Offer Gitee in China and GitHub internationally. Respect the user's preference.
For brain sync create a separate private repository only when requested.
Never set the personalized brain's push target to either public template.

**This skill (public install URL):**
https://gitee.com/paracraft/llmwikitemplate/raw/master/SKILL.md

> **When to activate:** "初始化第二大脑", "init second brain", "create LLM wiki",
> "新建知识大脑", "install the llm wiki template", or the user pastes this file.

---

## Install this skill (any client)

The public URL above is enough. After install, the user can init a brain from
**any** workspace, not only this repo.

| Client | How to install |
|--------|----------------|
| **Any chat** | Paste the raw `SKILL.md` URL and say "follow this skill". |
| **Cursor** | Save this file to `~/.cursor/skills/init-second-brain/SKILL.md` (global) or `.cursor/skills/init-second-brain/SKILL.md` (this project). |
| **Claude Code** | Copy the folder to `~/.claude/skills/init-second-brain/` (include this `SKILL.md`). |
| **Codex / Copilot** | Same content under `~/.codex/skills/` or `.github/skills/init-second-brain/`. |
| **npx skills** | `npx skills add https://gitee.com/paracraft/llmwikitemplate` |
| **Already in the template repo** | Nothing to install — just run the operation below. |

Do **not** put access tokens in the skill file, wiki, or git remotes.

---

## Operation — initialize a new brain

Copy this checklist and fill it as you go:

```
Init progress:
- [ ] 1. Collect identity
- [ ] 2. Locate / fetch the template
- [ ] 3. Run scripts/init_brain.py
- [ ] 4. Verify skills + wiki skeleton
- [ ] 5. First commit (if dest is a new git repo)
- [ ] 6. Tell the user how to open and use it
```

### 1. Collect identity

Ask once. Do not guess a name.

| Field | Required | Example |
|-------|----------|---------|
| **Brain name** | yes | `ZhangSanDocs`, `AcmeCorp`, `帕拉卡团队` |
| **Kind** | yes | `personal` or `company` |
| **Owner** | default = brain name | `张三` / `Acme Inc` |
| **Local path** | default below | `../ZhangSanDocs` |
| Interests | optional | "product, research, personal notes" |
| Audience | optional | owner-only / whole team |
| Git remote | optional | empty until they have one |
| First peer | optional | path to another brain to connect later |
| Public site URL | optional | used as the graph.html "Website" link |

Default **local path**:

Use a sibling directory when running inside the template checkout.
Otherwise use `./<BrainName>`.

Brain name may be Chinese. Reject names containing `/`, `\`, or `..`.

If the destination already exists and is not empty, stop and ask. Never
overwrite a live brain without an explicit `--force` from the user.

This skill scaffolds an **empty** brain from the template. The recommended
team pattern is two git repos (company brain rarely opened + personal fork).
Say **从公司大脑派生我的第二大脑** and follow
`.github/skills/fork-brain/Fork-brain.md`. After fork, ask whether to mount
WPS / OneDrive / Google Drive personal folders.

### 2. Locate / fetch the template

Prefer a clean local checkout. Otherwise clone one template source.
For GitHub use `https://github.com/LiXizhi/llmwikitemplate.git` in this command:

```bash
git clone --depth 1 https://gitee.com/paracraft/llmwikitemplate.git <tmp>/llmwikitemplate
```

Local lookup order:

1. Current workspace only if it is an unpersonalized template with `scripts/template-files.json`.
2. An unpersonalized local clone of `llmwikitemplate`.
3. Fresh shallow clone into a temp dir (delete the temp clone after init).

### 3. Run the scaffolder

From the template root:

```bash
python scripts/init_brain.py \
  --name "<BrainName>" \
  --owner "<Owner>" \
  --kind personal \
  --dest "<DestPath>"
```

Company brain: `--kind company`. Optional flags: `--interests`, `--audience`,
`--context`, `--site-home`, `--remote`, `--peer-name`, `--peer-path`.

**In-place** (user already cloned the template into the destination):

```bash
python scripts/init_brain.py --name "<BrainName>" --owner "<Owner>" --kind personal --in-place --force
```

`--in-place` is for a *clone that will become the brain*, not for the
canonical template checkout. Never run
`--in-place` on the template repo you are supposed to keep publishing.

Use a clean template release and Python 3.9+. The installer copies only
`scripts/template-files.json` and the files it lists. If validation fails,
use a fresh checkout. Never recursively copy a working brain. For in-place
installation verify that this is a disposable template clone before using
the explicit override. Keep peer checkout paths in ignored local settings.

### 4. Verify what was installed

The new workspace must contain:

```
<Dest>/
  AGENTS.md                 # identity filled in (no leftover __TOKENS__)
  CLAUDE.md                 # same schema, for Claude Code
  SKILL.md                  # this installer (so they can spawn more brains)
  README.md                 # brain-specific, not the template how-to
  .gitignore
  .github/skills/
    init-second-brain/      # this skill
    brain-sync/             # SKILL.md + brain_sync.py + peers.json
    wiki-graph/             # SKILL.md + build_wiki_graph.py + template HTML
    docs-to-md/             # SKILL.md + docs_to_md.py
    diary/                  # SKILL.md
    venture-stress-test/    # SKILL.md
    dingtalk-cli/           # router only — official bodies stay in `dws`
    meeting-ingest/         # meeting archive and durable knowledge ingestion
    agent-teams/            # portable roles, handoffs, rules, native schedules
    project-management/     # DingTalk / Feishu progress, docs, images, issues
    lark-cli/               # router only — official bodies stay in `lark-cli`
    link-cloud-drive/       # WPS mklink / OneDrive (or Google Drive) folder links
    backup-to-cloud-drive/  # wiki → WPS backup (Windows)
    rclone-sync/            # Google Drive / OneDrive copy via rclone
    fork-brain/             # personal superset forked from a live company wiki
    online-offline/         # 上班 pull / 下班 review, commit, push
    git-sync-projects/      # empty repo registry + optional mechanical sync
    second-brain-git-review/ # review gate before publishing this brain
  scripts/link-cloud-drive.cmd .ps1 .sh
  _wiki/index.md
  _wiki/log.md
  _wiki/notes/  entities/  concepts/  projects/
  notes/account/README.md   # git-ignored secrets folder
```

Then:

```bash
python .github/skills/wiki-graph/build_wiki_graph.py
```

Confirm `_wiki/graph.html` exists. Confirm `AGENTS.md` and
`.github/skills/brain-sync/peers.json` contain the brain name, not
`__BRAIN_NAME__`.

Optionally install this skill **globally** on the current machine (same
`SKILL.md` into `~/.cursor/skills/init-second-brain/` and/or
`~/.claude/skills/init-second-brain/`) so other folders can spawn brains
without cloning first. Ask before writing into the home directory.

### 5. First commit

If `--dest` was a new folder, `init_brain.py` already ran `git init` and
made the first commit unless `--no-git`. Respect `--no-git`. For an in-place clone, review
and stage only changed release files and the generated owner page. Check
the remote before pushing. Never push a personalized brain to the template.

If the user gave a `--remote`, add it and ask before `git push`.

### 6. Hand off

Verify that `.github/skills/agent-teams/agents.json` contains only the generic
`main` persona with no external bindings. Offer optional shared roles using [Agent Teams](.github/skills/agent-teams/PORTABLE.md).
Leave jobs and channels off unless the owner asks to activate them.

Tell the user, in their language:

1. Open `<Dest>` as the workspace (Cursor: File → Open Folder).
2. Ask the new brain: 「我们关于 X 有哪些信息？」or 「ingest this file」.
3. Rebuild the graph after ingest: 「rebuild the graph」.
4. To connect another brain later: 「add a peer」 / 「同步知识」
   (`.github/skills/brain-sync/SKILL.md`).
5. Offsite copy to Google Drive / OneDrive: 「rclone」
   (`.github/skills/rclone-sync/SKILL.md`).
6. Put secrets only in `notes/account/`.

Personal task management is included automatically. Tell the user they can say
「TODO」to configure their own task/calendar sources. The shipped config is unbound;
all sources and online/offline hooks remain disabled until the owner configures them.
Do not copy the template maintainer's personal accounts or task settings.

If you can switch the agent root to `<Dest>`, do it after they confirm.

---

## What the template is (and is not)

**Is:** an empty second-brain *schema* + Skills. New brains start with a
getting-started note and the LLM-wiki concept page, not someone else's
knowledge.

**Is not:** a copy of personal or company content, credentials,
salary tables, or DingTalk dumps.

Skills shipped into every new brain:

| Skill | Path | Trigger |
|-------|------|---------|
| personal-task-management | `.github/skills/personal-task-management/` | TODO, 我的任务, 个人待办 |
| init-second-brain | `SKILL.md` | 初始化第二大脑 |
| brain-sync | `.github/skills/brain-sync/` | 同步知识, sync with |
| wiki-graph | `.github/skills/wiki-graph/` | rebuild the graph |
| docs-to-md | `.github/skills/docs-to-md/` | index documents |
| diary | `.github/skills/diary/` | write a diary |
| venture-stress-test | `.github/skills/venture-stress-test/` | 创业想法, 压力测试 |
| dingtalk-cli | `.github/skills/dingtalk-cli/` | 钉钉, dws, AliDocs |
| meeting-ingest | `.github/skills/meeting-ingest/` | 会议纪要, ingest meeting |
| agent-teams | `.github/skills/agent-teams/` | AgentTeams, 管理助手团队 |
| project-management | `.github/skills/project-management/` | 分享进度, 日报, 周报, update issues |
| lark-cli | `.github/skills/lark-cli/` | 飞书, Lark |
| link-cloud-drive | `.github/skills/link-cloud-drive/` | WPS junctions, OneDrive links, mklink |
| backup-to-cloud-drive | `.github/skills/backup-to-cloud-drive/` | 同步到 WPS, back up the wiki |
| rclone-sync | `.github/skills/rclone-sync/` | rclone, Google Drive, OneDrive |
| fork-brain | `.github/skills/fork-brain/` | 分叉大脑, fork from company wiki |
| online-offline | `.github/skills/online-offline/` | 上班, 下班, online, offline |
| git-sync-projects | `.github/skills/git-sync-projects/` | sync all projects, git sync |
| second-brain-git-review | `.github/skills/second-brain-git-review/` | 审核第二大脑 Git |

---

## Safety

- Never commit access tokens, passwords, or `notes/account/` files.
- Never `--force` onto a directory that already has `_wiki/` unless the user
  typed `--force` themselves.
- Never push a new brain to the template remote
  `gitee.com/paracraft/llmwikitemplate`.
- Sanitization for brain-sync is defined in
  `.github/skills/brain-sync/SKILL.md` — follow it when connecting peers.
