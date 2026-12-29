---
name: brain-sync
description: Sync knowledge between distributed LLM-brain git repos (second brains following the CLAUDE.md + _wiki/ schema). Push pages marked with `share:` frontmatter (sanitized for the peer's audience), pull peers' additions back in. Peer registry in peers.json; works on user request or in unattended auto mode.
---

# Brain Sync Skill

Every second brain (this repo, a person's personal wiki, a team/company docs
repo…) is a git repo following the same LLM-wiki schema: a `CLAUDE.md` that
declares **whose brain it is and what it is interested in**, and a `_wiki/`
tree of knowledge pages. This skill moves knowledge **between peer brains** —
each brain keeps its own voice and scope; knowledge flows both ways.

This same skill (script + SKILL.md) is installed in **every** brain repo at
`.github/skills/brain-sync/`. Only `peers.json` differs per brain.

> **When to activate:** "sync with <peer>", "push to <peer>", "pull from
> <peer>", "brain sync", "share this page with <peer>", "同步知识",
> "同步到团队", or an unattended/periodic sync run.

---

## Model

- **Identity** — this brain's name/owner/interests live in the `self` section
  of `peers.json` and in this repo's `CLAUDE.md`. The name is the stable
  identifier used in `synced_from:` frontmatter across all brains.
- **Peer registry** — `.github/skills/brain-sync/peers.json` (tracked): one
  entry per peer brain with its `name`, `interests` (what knowledge it wants),
  `audience` (who reads it — calibrates sanitization), `remote` (git URL, if
  any), and `sync` policy (`push`/`pull`: `manual` | `auto`).
  Machine-specific bits — above all the peer repo's local `path` — go in
  `peers.local.json` (gitignored, deep-merged over `peers.json`), because
  different maintainers keep peer repos at different paths.
- **Opt-in sharing** — a page is shared with a peer by frontmatter:
  ```yaml
  share: [team]        # peer key(s) from peers.json, or [all]
  ```
  Only wiki pages with this marker are eligible for page sync.
- **Provenance** — every pushed page gets, in the peer's copy:
  ```yaml
  synced_from: <SelfBrainName>/_wiki/<rel path>
  synced: YYYY-MM-DD
  ```
  Pages carrying `synced_from:` are owned by the origin brain and overwritten
  on re-sync; peers comment via a `## Team comments` section (preserved by
  sync) or separate linked pages, never by editing in place.
- **State** — `state/<peer>.json` (tracked): content hash of each page at
  last push + peer repo commit at last pull. The helper diffs against it.
  Hashes are **line-ending-normalised (LF)**, so a Windows checkout with
  `core.autocrlf=true` does not report the whole `_wiki/` as changed. If
  `status` suddenly lists every shared page, suspect the hash form first —
  compare `git show <sync-commit>:<page>` against the working file before
  re-pushing anything.
- **Helper** (mechanical bookkeeping only — you do all judgment):
  ```bash
  python3 .github/skills/brain-sync/brain_sync.py status [--peer NAME]
  python3 .github/skills/brain-sync/brain_sync.py mark-synced --peer NAME --pages <rel paths>
  python3 .github/skills/brain-sync/brain_sync.py mark-pulled --peer NAME
  ```

## Operation: Push — "sync/push to <peer>"

1. Follow second-brain-git-review to integrate the peer upstream if present, then
   run `status --peer <name>` for the pages needing push.
2. If the user asked to share a specific page/topic not yet marked: add
   `share: [<peer>]` to its frontmatter first. You may also **suggest**
   unshared pages that match the peer's declared `interests` — but only the
   user (or an explicit `share:` marker) authorizes a push.
3. **For each page, produce a sanitized copy for the peer's audience** (the
   core judgment step — see *Sanitization rules*). Write it to the same
   relative path under `<peer path>/_wiki/`, frontmatter adjusted:
   - add `synced_from: <SelfName>/_wiki/<rel path>` and `synced: <YYYY-MM-DD>`
   - keep `title`, `type`, `tags`, `updated`; drop `share:` itself
   - rewrite `sources:` per sanitization rules
   - preserve any existing `## Team comments` section in the peer copy verbatim.
4. Pages flagged `!` by status (previously pushed, no longer shared): confirm
   with the user, delete from the peer repo, `mark-synced` them to forget.
5. For team-wide sync, process the two document sources below before committing.
   Respect narrower requests. Update the peer's `_wiki/index.md` (one line per page) and append to its
   `_wiki/log.md`: `## [YYYY-MM-DD] sync from <SelfName> | <n> pages` + bullets.
6. Commit in the peer repo — `wiki: sync from <SelfName> (<n> pages)` — and
   push if it has a remote.
7. `mark-synced --peer <name> --pages <pushed pages>`; commit the updated
   state file (and any new `share:` markers) in this repo too.

### Two document sources for team sync

- Review new and changed personal `docs/` files in all subdirectories, including
  local edits. Compare with the last reviewed revision for this peer, or review
  all on first use. Read relevant documents, extract durable facts, cite locally,
  flag contradictions and sanitize for the audience. Reuse existing pages and
  respect `share:`. Never copy the personal directory to the peer. Keep draft
  experiments in ignored `_draft/`.
- Optional project mirror (off by default). Obtain approval for the peer and
  specific external Git directories, including their uncommitted content.
  Use `project-docs.example.json` as a pattern for `project-docs.json`. Set the
  checkout parent in ignored `project-docs.local.json` using its example, and
  configure the same peer’s absolute path in `peers.local.json`. Choose
  shareable labels and scopes. Never include a personal brain or secrets.
  Only UTF-8 Markdown and HTML within those scopes are eligible. Git ignores,
  excludes, private markers and credential checks apply. These filters cannot
  identify every sensitive document. Only authorize directories maintained
  for sharing. Treat mirrored HTML as untrusted source material.

Run from the sending brain, replacing NAME with the configured peer:

```sh
python3 .github/skills/brain-sync/project_docs.py --peer NAME
python3 .github/skills/brain-sync/project_docs.py --peer NAME --apply
```

Review the preview, skips, conflicts and deletions before applying. Run preview
again and check the peer diff before publishing. Missing or disabled scopes
retain old copies. Deleted or newly excluded files in available scopes are
pruned if unchanged at the destination. Resolve destination edits explicitly.
The helper writes a read-only snapshot under `_project_docs/` and can update
links in an existing wiki page via the optional `wiki` slug. It never commits,
clones or pulls. Keep detailed reports local. When enabled for this peer,
`mark-synced` checks for pending mirror changes and conflicts. For a page-only
request, report pending work separately without expanding its scope.

### Sanitization rules (push)

The peer's `audience` field defines who will read the copy. Rewrite — never
blind-copy:

- **Never push**: credentials/secrets of any kind, diary or personal-journal
  pages, account notes, salaries/billing, personnel evaluations, pages tagged
  `private`, or any category this brain's `CLAUDE.md` marks as sensitive. If
  such a page carries `share:`, stop and ask.
- **Strip private blocks**: remove content between `<!-- private -->` and
  `<!-- /private -->` (owners use these inside otherwise-shared pages).
- **Redact within pages** anything beyond the peer audience: financial
  figures not already public to them, negative assessments of named people,
  unannounced strategy. Leave `<!-- redacted: <reason> -->` where the cut is
  load-bearing.
- **Sources**: keep URLs the peer's readers can open; local-path sources stay
  only as provenance strings (note that they aren't peer-accessible).
- **Wikilinks**: `[[links]]` to pages also shared with this peer stay live;
  links to unshared pages may remain as unwritten-page markers unless the
  link text itself leaks something — then inline a neutral phrase.
- Summarize per page what was redacted before committing, when nontrivial.

## Operation: Pull — "pull from <peer>"

1. `git -C <peer path> pull --rebase` (if remote), then `status --peer <name>`
   for files changed **by others** since last pull (this brain's own pushed
   pages are auto-excluded via their `synced_from`).
2. Read each changed file. Fold **knowledge relevant to this brain's declared
   interests** into this repo's `_wiki/` per its normal Ingest rules: update
   thematic/entity/project pages, cite the peer page (its repo-path or URL)
   in `sources:`. Skip content outside this brain's interests — pulling is
   selective, not mirroring.
   - Peer edits inside a page this brain pushed (e.g. `## Team comments`) are
     feedback — surface them to the user rather than silently merging.
   - Conflicts with existing content → `> [!warning] Contradiction` callout.
3. Update `_wiki/index.md` if pages were added; append to `_wiki/log.md`:
   `## [YYYY-MM-DD] pull from <peer> | <summary>`.
4. `mark-pulled --peer <name>`.

## Operation: Full sync — "sync with <peer>" / "brain sync"

Pull first (so pushes see the latest peer state), then push. With no peer
named, do it for every configured peer.

## Operation: Auto sync (unattended / periodic)

For scheduled or background runs ("auto sync", cron, `claude -p`). Same as
full sync but **conservative — no new judgment calls without a human**:

- **Pull**: proceed normally for peers whose policy has `pull: auto`
  (ingesting with contradiction flags is always safe for this repo).
- **Push**: only for peers with `push: auto`, and only pages status marks as
  `[update]` (previously pushed and human-reviewed). Re-apply the same
  sanitization; if an update introduces anything questionable (new financial
  figures, names, strategy), **skip that page** and list it in the log entry
  as "held for review". Pages marked `NEW` are never auto-pushed.
- Commit and report a summary; anything skipped or held must be visible in
  the log entry and the final report.

To make it periodic, schedule the prompt `"run brain-sync auto for all peers"`
(e.g. Claude Code `/schedule` for a daily routine, or cron:
`claude -p "run brain-sync auto for all peers" --dangerously-skip-permissions`
from the repo root).

## Operation: Add a peer — "connect this brain to <repo>" / "add a new brain"

1. If the peer repo doesn't exist yet, scaffold it: `git init`, a `CLAUDE.md`
   declaring its identity/owner/interests/audience (adapt from an existing
   brain), `_wiki/` skeleton (`index.md`, `log.md`, `notes/ entities/
   concepts/ projects/`), and **install this skill** — copy
   `.github/skills/brain-sync/` (SKILL.md + brain_sync.py), write its own
   `peers.json` (`self` = the new brain; add this brain as its first peer),
   and gitignore `peers.local.json`.
2. Add the peer to this repo's `peers.json` (identity, interests, audience,
   remote, sync policy) and its local path to `peers.local.json`.
3. Ask the user which topics/pages to `share:` with it — don't guess broadly.

To **fork a personal superset from a live company brain** (not an empty scaffold),
use **`.github/skills/fork-brain/SKILL.md`** instead of this section. That skill
asks whose brain it is, explains what knowledge the copy will carry, then wires
this skill as `role: upstream` (`pull: auto`, `push: manual`).

---

## Safety invariants

- Push only pages explicitly marked `share:`. No bulk auto-sharing; auto mode
  never pushes never-before-reviewed pages.
- This repo's `_wiki/` is never modified by push; pull modifies it only via
  normal ingest edits (flag contradictions, don't overwrite).
- Raw-source layers (`_docs/`, cloud-drive files, `notes/`) never leave this
  repo. The project mirror exception applies only to approved external scopes.
- When unsure whether something fits the peer's audience, **ask, don't push**.

---

## Scope boundary — this skill does NOT sync `.github/skills/`

`brain-sync` moves **`_wiki/` pages only** (those marked `share:`). The
**`.github/skills/` tree is out of scope**. When another brain needs the same
skills, copy that directory by hand, or start from this template.
`brain_sync.py` will not copy skills.

Keep the two channels separate: `share:`-marked wiki pages → `brain-sync`;
`.github/skills/**` → manual copy or the template.
