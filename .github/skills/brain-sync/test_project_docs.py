import copy
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('project_docs', Path(__file__).with_name('project_docs.py'))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class MirrorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.src = self.base / 'source'
        self.dst = self.base / 'brain'
        self.src.mkdir(); self.dst.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.write('docs/one.md', '# Original')
        self.write('.gitignore', 'docs/ignored.md\n')
        self.git('add', 'docs/one.md', '.gitignore')
        self.git('commit', '-qm', 'initial')
        self.cfg = {'source_base': str(self.base), 'repositories': [
            {'id': 'sample', 'directory': 'source', 'label': 'Sample', 'tags': ['edu'],
             'scopes': [{'directory': 'docs'}]}]}

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.src), *args], check=True, capture_output=True)

    def write(self, name, content):
        p = self.src / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')

    def run_sync(self, apply=True):
        return sync.synchronize(self.cfg, self.dst, apply)

    def test_worktree_preview_and_idempotence(self):
        self.write('docs/one.md', '# Modified')
        self.write('docs/new.html', '<h1>New</h1>')
        self.write('docs/ignored.md', 'not shared')
        self.write('docs/picture.png', 'image')
        preview = self.run_sync(False)
        self.assertEqual(len(preview['actions']), 2)
        self.assertFalse((self.dst / '_project_docs').exists())
        self.run_sync()
        self.assertEqual((self.dst / '_project_docs/sample/docs/one.md').read_text(), '# Modified')
        again = self.run_sync()
        self.assertEqual(again['actions'], [])
        self.assertEqual(again['generated_changed'], [])

    def test_update_delete_and_missing_directory(self):
        self.run_sync()
        self.write('docs/one.md', '# Second')
        self.assertEqual(self.run_sync()['actions'][0]['action'], 'update')
        (self.src / 'docs/one.md').unlink()
        self.assertEqual(self.run_sync()['actions'][0]['action'], 'delete')
        self.write('docs/one.md', '# Back')
        self.run_sync()
        (self.src / 'docs').rename(self.src / 'docs-away')
        result = self.run_sync()
        self.assertEqual(result['actions'], [])
        self.assertTrue((self.dst / '_project_docs/sample/docs/one.md').exists())

    def test_target_conflict_and_deletion_conflict(self):
        self.run_sync()
        dst = self.dst / '_project_docs/sample/docs/one.md'
        dst.write_text('team edit')
        self.write('docs/one.md', '# Source edit')
        self.assertTrue(any('conflict' in x['reason'] for x in self.run_sync()['issues']))
        (self.src / 'docs/one.md').unlink()
        self.assertTrue(any('conflict on deletion' in x['reason'] for x in self.run_sync()['issues']))
        self.assertEqual(dst.read_text(), 'team edit')

    def test_sensitive_and_excluded_content(self):
        self.write('docs/private.md', '<!-- private -->hidden<!-- /private -->')
        self.write('docs/key.html', 'api_key="sk-' + 'x' * 32 + '"')
        self.write('docs/excluded.md', '# excluded')
        self.cfg['repositories'][0]['exclude'] = ['docs/excluded.md']
        result = self.run_sync()
        self.assertEqual(result['mirrored_files'], 1)
        self.assertEqual(len(result['issues']), 3)
        self.write('docs/one.md', '<!-- private -->now private')
        self.assertEqual(self.run_sync()['actions'][0]['action'], 'delete')

    def test_disabled_missing_and_removed_scopes_retain(self):
        self.run_sync()
        cfg = copy.deepcopy(self.cfg)
        for mutate in [lambda r: r.update(enabled=False), lambda r: r.update(directory='absent'), lambda r: r.update(scopes=[])]:
            self.cfg = copy.deepcopy(cfg)
            mutate(self.cfg['repositories'][0])
            self.assertEqual(self.run_sync()['actions'], [])
        self.assertTrue((self.dst / '_project_docs/sample/docs/one.md').exists())

    def test_path_escape_and_collision(self):
        with self.assertRaises(ValueError):
            sync.safe_path(self.dst, '../outside')
        with self.assertRaises(ValueError):
            sync.safe_path(self.dst, 'C:/outside')
        p = self.dst / '_project_docs/sample/docs/one.md'
        p.parent.mkdir(parents=True)
        p.write_text('unmanaged content')
        self.assertTrue(any('conflict' in x['reason'] for x in self.run_sync()['issues']))
        self.assertEqual(p.read_text(), 'unmanaged content')

    def test_wiki_links_preserve_comments_and_source_git(self):
        p = self.dst / '_wiki/projects/example.md'
        p.parent.mkdir(parents=True)
        p.write_text('# Example\n\n## Team comments\nA teammate comment.\n', encoding='utf-8')
        self.cfg['repositories'][0]['scopes'][0]['wiki'] = 'example'
        before = sync.git(self.src, 'status', '--porcelain=v1')
        result = self.run_sync()
        self.assertEqual(len(result['wiki_changed']), 1)
        text = p.read_text(encoding='utf-8')
        self.assertIn('../../_project_docs/sample/docs/', text)
        self.assertTrue(text.endswith('## Team comments\nA teammate comment.\n'))
        self.assertEqual(self.run_sync()['wiki_changed'], [])
        self.assertEqual(before, sync.git(self.src, 'status', '--porcelain=v1'))

    def test_metadata_does_not_disclose_source_or_excluded_names(self):
        self.write('docs/withheld.md', 'private: true')
        self.write('docs/hidden.html', 'password=' + 'dummy')
        self.run_sync()
        mirror = self.dst / '_project_docs'
        self.assertFalse((mirror / 'config.json').exists())
        for path in mirror.rglob('*'):
            if path.is_file():
                text = path.read_text(encoding='utf-8')
                for value in (self.base.name, 'withheld.md', 'hidden.html', 'dummy'):
                    self.assertNotIn(value, text)

    def test_tracked_ignored_file_is_excluded(self):
        self.write('docs/ignored.md', 'ignored even when tracked')
        self.git('add', '-f', 'docs/ignored.md')
        result = self.run_sync()
        self.assertEqual(result['mirrored_files'], 1)
        self.assertTrue(any('ignored' in x['reason'] for x in result['issues']))


if __name__ == '__main__':
    unittest.main()
