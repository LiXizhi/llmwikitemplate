#!/usr/bin/env python3
"""Allowlisted local Git documentation snapshots; no source checkout mutations."""
import argparse
import copy
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from datetime import datetime
import tempfile

HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    p = subprocess.run(['git', '--no-optional-locks', '-C', str(root), *args], capture_output=True)
    if p.returncode:
        raise ValueError('Git inspection failed: ' + str(root) + ' / ' + args[0])
    return p.stdout.decode('utf-8', errors='replace').strip('\n')


def safe_path(base, relative):
    parts = PurePosixPath(relative)
    if parts.is_absolute() or '..' in parts.parts or '\\' in relative or ':' in relative:
        raise ValueError('Unsafe relative path: ' + relative)
    p = base.joinpath(*parts.parts)
    if not p.resolve().is_relative_to(base.resolve()):
        raise ValueError('Path escapes root: ' + relative)
    cursor = p
    while cursor != base:
        if cursor.is_symlink() or (hasattr(cursor, 'is_junction') and cursor.is_junction()):
            raise ValueError('Linked path is not mirrored: ' + relative)
        cursor = cursor.parent
    return p


def sensitive(path, data):
    if re.search(r'(^|/)(accounts?|credentials?|secrets?|private)(/|\.)|工资|薪酬|股权|服务协议|劳动合同', path, re.I):
        return 'sensitive path'
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return 'non-UTF-8 file'
    if '\x00' in text:
        return 'binary file'
    if re.search(r'<!--\s*private\s*-->|^\s*(?:private:\s*true|tags:.*\bprivate\b)', text, re.I | re.M):
        return 'private marker'
    patterns = [
        r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
        r'\b(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{25,}|AKIA[A-Z0-9]{16})\b',
        r'(?i)\b(?:api[_-]?key|access[_-]?token|app[_-]?secret|password|passwd|client[_-]?secret|token)\b["\x27]?\s*[=:]\s*\S+',
        r'https?://[^/\s:@]+:[^/\s@]+@',
    ]
    if any(re.search(p, text) for p in patterns):
        return 'possible credential (value withheld)'
    return None


def load_config(path):
    cfg = json.loads(path.read_text(encoding='utf-8-sig'))
    local = path.with_name('project-docs.local.json')
    if local.exists():
        cfg['source_base'] = json.loads(local.read_text(encoding='utf-8-sig'))['source_base']
    if cfg['repositories']:
        if not cfg.get('peer') or not Path(cfg.get('source_base', '')).is_absolute():
            raise ValueError('Set the authorized peer and an absolute local source_base')
        for repo in cfg['repositories']:
            if 'path' in repo:
                raise ValueError('Use a relative repository directory under source_base')
            for scope in repo['scopes']:
                if not scope['directory'].strip('/') or scope['directory'].startswith('/'):
                    raise ValueError('Expected a relative documentation directory')
                if scope.get('wiki') and not re.fullmatch(r'[a-z0-9-]+', scope['wiki']):
                    raise ValueError('Expected a wiki slug')
    ids = [r['id'] for r in cfg['repositories']]
    if len(ids) != len(set(ids)) or any(not re.fullmatch(r'[a-z0-9-]+', x) for x in ids):
        raise ValueError('Repository IDs must be unique lowercase slugs')
    return cfg


def synchronize(cfg, target, apply=False):
    base = safe_path(target, '_project_docs')
    manifest_path = safe_path(base, '.manifest.json')
    old = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    manifest = copy.deepcopy(old) or {'version': 1, 'files': {}, 'repositories': {}}
    actions, issues, payloads = [], [], {}
    timestamp = datetime.now().astimezone().isoformat(timespec='seconds')
    for repo in cfg['repositories']:
        rid = repo['id']
        if not repo.get('enabled', True):
            issues.append({'repository': rid, 'reason': repo.get('reason', 'disabled')})
            continue
        root = safe_path(Path(cfg['source_base']), repo['directory'])
        if root.resolve().is_relative_to(target.resolve()) or target.resolve().is_relative_to(root.resolve()):
            raise ValueError('Source and target must be separate checkouts')
        if not root.is_dir():
            issues.append({'repository': rid, 'reason': 'source repository missing; mirror retained'})
            continue
        try:
            actual = Path(git(root, 'rev-parse', '--show-toplevel'))
            if actual.resolve() != root.resolve():
                raise ValueError('Configured source must be the Git root: ' + str(root))
            head = git(root, 'rev-parse', 'HEAD')
            files = set(git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard').split('\0')) - {''}
            ignored = set(git(root, 'ls-files', '-z', '--cached', '--ignored', '--exclude-standard').split('\0')) - {''}
            dirty_raw = git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
            tracked_changes = set(git(root, 'diff', '--name-only', '-z', 'HEAD').split('\0')) - {''}
            untracked = set(git(root, 'ls-files', '-z', '--others', '--exclude-standard').split('\0')) - {''}
            dirty_files = tracked_changes | untracked
        except ValueError as e:
            issues.append({'repository': rid, 'reason': str(e)})
            continue
        roots = []
        for scope in repo['scopes']:
            directory = scope['directory'].rstrip('/')
            candidate = safe_path(root, directory)
            if not candidate.is_dir():
                issues.append({'repository': rid, 'path': directory, 'reason': 'source directory missing; mirror retained'})
                continue
            roots.append(directory)
        selected = set()
        for f in sorted(files):
            if PurePosixPath(f).suffix.lower() not in ('.md', '.html'):
                continue
            if not any(f.startswith(d + '/') for d in roots):
                continue
            key = rid + '/' + f
            if f in ignored or any(fnmatch.fnmatchcase(f, pat) for pat in repo.get('exclude', [])):
                issues.append({'repository': rid, 'path': f, 'reason': 'ignored or excluded'})
                continue
            try:
                src = safe_path(root, f)
                if not src.is_file():
                    continue
                data = src.read_bytes()
            except (OSError, ValueError) as e:
                # Unsafe/unreadable source is not interpreted as deletion.
                selected.add(key)
                issues.append({'repository': rid, 'path': f, 'reason': type(e).__name__ + ': source unreadable or linked'})
                continue
            reason = sensitive(f, data)
            if reason:
                issues.append({'repository': rid, 'path': f, 'reason': reason})
                continue
            selected.add(key)
            dst = safe_path(base, key)
            sha = digest(data)
            prior = old.get('files', {}).get(key)
            current = digest(dst.read_bytes()) if dst.exists() else None
            if current is not None and current != sha and (not prior or current != prior['sha256']):
                issues.append({'repository': rid, 'path': f, 'reason': 'destination conflict; retained'})
                continue
            if current != sha:
                actions.append({'action': 'add' if current is None else 'update', 'path': key})
                payloads[key] = data
            metadata = {'sha256': sha, 'source_commit': head, 'working_tree_modified': f in dirty_files}
            if prior and all(prior.get(k) == v for k, v in metadata.items()):
                metadata['synced_at'] = prior['synced_at']
            else:
                metadata['synced_at'] = timestamp
            manifest['files'][key] = metadata
        for key, prior in list(old.get('files', {}).items()):
            if not key.startswith(rid + '/') or key in selected:
                continue
            f = key[len(rid) + 1:]
            # No pruning for disabled, removed, or missing scopes.
            if not any(f.startswith(d + '/') for d in roots):
                continue
            dst = safe_path(base, key)
            if dst.exists() and digest(dst.read_bytes()) != prior['sha256']:
                issues.append({'repository': rid, 'path': f, 'reason': 'destination conflict on deletion; retained'})
                continue
            if dst.exists():
                actions.append({'action': 'delete', 'path': key})
            manifest['files'].pop(key, None)
        manifest['repositories'][rid] = {'source_commit': head,
                                        'working_tree_dirty': bool(dirty_raw)}
    issues.sort(key=lambda x: (x['repository'], x.get('path', ''), x['reason']))
    manifest['issue_count'] = len(issues)
    if manifest != old:
        manifest['updated_at'] = timestamp
    rows = ['# 项目文档镜像', '', '同步方式：项目 Git 文档按 JSON 配置机械复制，无需 AI 内容审查；个人脑 docs/（不限年份）另由大模型按 brain-sync 规则提炼、去敏后进入 wiki。', '', '源项目的只读 MD / HTML 工作区快照，包含获准目录中的未提交文档。不要在这里编辑；请回源项目修改。',
            '图片、CSS、JS 未复制，HTML 展示可能不完整。同步时间不代表发布或验收时间。',
            '配置由来源端的 `.github/skills/brain-sync/project-docs.json` 维护。',
            '文件级来源提交、未提交标记、哈希与时间见 [.manifest.json](.manifest.json)。', '',
            '| 项目 / 标签 | 文档目录 | MD/HTML 数 | 来源提交 / 工作区 | 最近镜像时间 |', '|---|---|---:|---|---|']
    for repo in cfg['repositories']:
        rid = repo['id']
        meta = manifest['repositories'].get(rid, {})
        for scope in repo['scopes']:
            prefix = rid + '/' + scope['directory'].rstrip('/') + '/'
            entries = [v for k, v in manifest['files'].items() if k.startswith(prefix)]
            label = scope.get('label', scope['directory'])
            link = f'[{label}]({prefix})' if entries else label + '（未镜像）'
            rev = meta.get('source_commit', '—')[:12] + (' / 有本地修改' if meta.get('working_tree_dirty') else '')
            when = max((v['synced_at'] for v in entries), default='—')
            rows.append(f"| {repo['label']} / {', '.join(scope.get('tags', repo.get('tags', [])))} | {link} | {len(entries)} | {rev} | {when} |")
    rows += ['', f'跳过、缺失或冲突共 {len(issues)} 项。详情仅在来源端查看。']
    generated = {'.gitattributes': b'# Preserve source bytes and manifest hashes across platforms.\n* -text\n',
                 '.manifest.json': (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'),
                 'README.md': ('\n'.join(rows) + '\n').encode('utf-8')}
    generated_changed = [k for k, v in generated.items() if not safe_path(base, k).exists() or safe_path(base, k).read_bytes() != v]
    wiki_changes = {}
    by_wiki = {}
    for repo in cfg['repositories']:
        for scope in repo['scopes']:
            slug = scope.get('wiki')
            prefix = repo['id'] + '/' + scope['directory'].rstrip('/') + '/'
            if slug and any(k.startswith(prefix) for k in manifest['files']):
                by_wiki.setdefault(slug, []).append(f"- [{scope.get('label', scope['directory'])}](../../_project_docs/{prefix}) — `{repo['id']}/{scope['directory']}`")
    for slug, links in by_wiki.items():
        candidates = list((target / '_wiki').glob('*/' + slug + '.md'))
        if len(candidates) != 1:
            continue
        p = safe_path(target, candidates[0].relative_to(target).as_posix())
        text = p.read_text(encoding='utf-8')
        block = '<!-- project-docs:start -->\n## 本地文档镜像\n\n' + '\n'.join(links)
        block += '\n\n源项目只读工作区快照；含未提交文档，版本与跳过数量见 [镜像总目录](../../_project_docs/README.md)。图片、CSS、JS 未复制。\n<!-- project-docs:end -->'
        if '<!-- project-docs:start -->' in text:
            revised = re.sub(r'<!-- project-docs:start -->.*?<!-- project-docs:end -->', lambda _: block, text, flags=re.S)
        elif '## Team comments' in text:
            revised = text.replace('## Team comments', block + '\n\n## Team comments', 1)
        else:
            revised = text.rstrip() + '\n\n' + block + '\n'
        if revised != text:
            wiki_changes[p] = revised
    if apply:
        for action in actions:
            dst = safe_path(base, action['path'])
            if action['action'] == 'delete':
                dst.unlink()
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as temp:
                    temp.write(payloads[action['path']])
                os.replace(temp.name, dst)
        base.mkdir(parents=True, exist_ok=True)
        for k in generated_changed:
            safe_path(base, k).write_bytes(generated[k])
        for p, text in wiki_changes.items():
            p.write_text(text, encoding='utf-8')
    return {'mode': 'apply' if apply else 'dry-run', 'actions': actions, 'issues': issues,
            'metadata_changed': [k for k, v in manifest['files'].items() if old.get('files', {}).get(k) != v],
            'repositories_changed': [k for k, v in manifest['repositories'].items() if old.get('repositories', {}).get(k) != v],
            'generated_changed': generated_changed, 'wiki_changed': [str(p.relative_to(target)) for p in wiki_changes],
            'mirrored_files': len(manifest['files'])}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--peer', required=True)
    ap.add_argument('--config', type=Path, default=HERE / 'project-docs.json')
    ap.add_argument('--apply', action='store_true', help='Write mirror; default is read-only preview')
    ap.add_argument('--report', type=Path, help='Optional JSON report (no source contents)')
    args = ap.parse_args()
    import brain_sync
    cfg = load_config(args.config)
    if not cfg['repositories'] or args.peer != cfg['peer']:
        raise SystemExit('Configuration does not authorize this peer')
    path = brain_sync.load_config()['peers'].get(args.peer, {}).get('path')
    if not path or not Path(path).is_absolute():
        raise SystemExit('Configure an absolute peer checkout path in peers.local.json')
    target = Path(path).resolve()
    if not (target / '.git').exists():
        raise SystemExit('Target must be an existing brain Git checkout')
    result = synchronize(cfg, target, args.apply)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    counts = {a: sum(x['action'] == a for x in result['actions']) for a in ['add', 'update', 'delete']}
    print(json.dumps({**counts, 'mode': result['mode'], 'mirrored_files': result['mirrored_files'],
                      'issues': len(result['issues']), 'generated_changed': result['generated_changed']}, ensure_ascii=False))
    if any('conflict' in i['reason'] for i in result['issues']):
        raise SystemExit(2)


if __name__ == '__main__':
    main()
