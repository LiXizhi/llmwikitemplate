"""Run in a template checkout with Python 3.9+ and Git."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SYNC = Path('.github/skills/brain-sync')


class TemplateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dest = self.root / 'example'
        self.team = self.root / 'team'
        self.source = self.root / 'release'
        manifest = 'scripts/template-files.json'
        for name in [manifest, *json.loads((ROOT / manifest).read_text())]:
            target = self.source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)

    def command(self, cwd, *args, expected=0):
        env = dict(os.environ)
        for role in ('AUTHOR', 'COMMITTER'):
            env['GIT_' + role + '_NAME'] = 'Example'
            env['GIT_' + role + '_EMAIL'] = 'test@example.invalid'
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        return result.stdout

    def install(self, *args, expected=0):
        self.command(self.source, sys.executable, '-B', 'scripts/init_brain.py',
                     '--name', 'Example', '--dest', self.dest, '--peer-name', 'team',
                     '--peer-path', self.team, *args, expected=expected)

    def test_main_only_defaults(self):
        roster = Path(".github/skills/agent-teams/agents.json")
        expected = json.loads((self.source / roster).read_text(encoding="utf-8"))
        self.assertEqual(expected["owner"], {})
        self.assertEqual([a["id"] for a in expected["agents"]], ["main"])
        self.assertEqual(set(expected["agents"][0]), {"id", "displayName", "role", "status"})
        for kind in ("personal", "company"):
            self.dest = self.root / kind
            self.install("--kind", kind, "--no-git")
            self.assertEqual(json.loads((self.dest / roster).read_text(encoding="utf-8")), expected)
        fork = runpy.run_path(str(self.source / ".github/skills/fork-brain/fork_brain.py"))
        copied = self.dest / roster
        copied.write_text('{"owner":{"name":"Example"},"agents":[{"id":"other"}]}')
        fork["reset_agents_json"](copied)
        self.assertEqual(json.loads(copied.read_text(encoding="utf-8")), expected)

    def test_install_isolated(self):
        extras = ['notes/account/hidden.md', 'notes/Diary/entry.md', '_draft/test.md',
                  'docs/untracked.md', '_wiki/notes/local.md', 'unknown/file.md',
                  '.github/skills/agent-teams/memory/test.md']
        for rel in extras:
            path = self.source / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('local only')
        (self.source / SYNC / 'peers.local.json').write_text('local only')
        self.install()
        for rel in extras:
            self.assertFalse((self.dest / rel).exists())
        self.assertTrue((self.dest / '_draft').is_dir())
        self.assertEqual(self.command(self.dest, 'git', 'status', '--porcelain'), '')
        self.command(self.dest, 'git', 'grep', '-F', str(self.team), 'HEAD', expected=1)
        for rel in [*extras[:3], extras[5], extras[6], str(SYNC / 'peers.local.json'),
                    str(SYNC / 'project-docs.local.json')]:
            self.command(self.dest, 'git', 'check-ignore', rel)
        for rel in ['_wiki/notes/new.md', 'docs/topic.md', '_project_docs/sample/docs/page.md']:
            self.command(self.dest, 'git', 'check-ignore', rel, expected=1)

    def test_customized_config_rejected(self):
        (self.source / SYNC / 'peers.json').write_text('{}')
        self.install(expected=1)
        self.assertFalse(self.dest.exists())

    def test_gate(self):
        self.install()
        gate = [sys.executable, '.github/skills/online-offline/sync_gate.py', 'HEAD']
        self.assertEqual(json.loads(self.command(self.dest, *gate))['decision'], 'proceed')
        (self.dest / 'docs').mkdir()
        (self.dest / 'docs/new.html').write_text('x' * 102401)
        (self.dest / 'docs/data.bin').write_bytes(b'\x00')
        self.command(self.dest, 'git', 'add', 'docs/new.html')
        report = json.loads(self.command(self.dest, *gate, expected=2))
        self.assertEqual({item['reason'] for item in report['review_files']},
                         {'large_html', 'non_text'})

    def test_mirror_and_bookkeeping(self):
        self.install('--kind', 'company')
        self.command(self.root, 'git', 'init', '-q', self.team)
        mirror = [sys.executable, '-B', SYNC / 'project_docs.py', '--peer', 'team']
        self.command(self.dest, *mirror, '--apply', expected=1)
        project = self.root / 'sample'
        self.command(self.root, 'git', 'init', '-q', project)
        (project / 'docs/public').mkdir(parents=True)
        (project / 'docs/public/page.md').write_text('Shared')
        self.command(project, 'git', 'add', 'docs/public/page.md')
        self.command(project, 'git', 'commit', '-qm', 'sample')
        folder = self.dest / SYNC
        shutil.copyfile(folder / 'project-docs.example.json', folder / 'project-docs.json')
        (folder / 'project-docs.local.json').write_text(json.dumps({'source_base': str(self.root)}))
        mark = [sys.executable, '-B', SYNC / 'brain_sync.py', 'mark-synced',
                '--peer', 'team', '--pages', 'notes/getting-started.md']
        self.command(self.dest, *mark, expected=1)
        self.command(self.dest, *mirror)
        self.assertFalse((self.team / '_project_docs').exists())
        self.command(self.dest, *mirror, '--apply')
        self.assertEqual((self.team / '_project_docs/sample/docs/public/page.md').read_text(), 'Shared')
        self.command(self.dest, *mark)


if __name__ == '__main__':
    unittest.main()
