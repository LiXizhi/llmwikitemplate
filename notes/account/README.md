# Account notes (git-ignored)

Put logins, API keys, tokens, and other secrets in markdown files in this
folder. This directory is **git-ignored** except for this README.

Typical files (create as needed; never commit them):

- `dingtalk.md` — DingTalk `dws` AppKey / AppSecret
- `lark-cli.md` — Feishu / Lark app + secret
- `gitee.md` / `github.md` — git host tokens
- `keepwork.md` — KeepWork login if you publish pages
- `rclone.md` — optional note of rclone remote *names* only (never `rclone.conf`)

Never copy secrets into `_wiki/` pages. Wiki pages are shared with AI
clients and, if you use brain-sync, with peer brains.
