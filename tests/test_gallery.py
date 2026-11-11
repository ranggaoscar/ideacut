"""Gallery metadata is real project/export state, never optimistic UI labels."""
import shutil
import tempfile
import unittest
from pathlib import Path

from tests._pkg import Context, load


class GalleryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='ideacut-gallery-'))
        self.plugin = load(self.root)
        import plugins.plugin_storage as storage
        storage.plugin_data_dir = lambda name: self.root
        self.ctx = Context()
        self.plugin.register(self.ctx)
        self.project = self.ctx.rpcs['create']({'storyboard': {
            'title': 'Gallery test', 'ratio': '9:16', 'music': 'none',
            'scenes': [{'type': 'title', 'headline': 'Actual frame', 'duration': 3}]
        }})['project']

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def item(self):
        return next(p for p in self.ctx.rpcs['projects']({}) if p['id'] == self.project['id'])

    def test_draft_metadata_and_current_revision_export(self):
        item = self.item()
        self.assertEqual((item['status'], item['seconds'], item['ratio']), ('draft', 3, '9:16'))
        exports = self.root / 'projects' / self.project['id'] / 'exports'
        exports.mkdir()
        # An incomplete/empty output must not look exported.
        (exports / f"{self.project['id']}-r1-1080p-010101.mp4").touch()
        self.assertEqual(self.item()['status'], 'draft')
        (exports / f"{self.project['id']}-r1-1080p-010101.mp4").write_bytes(b'fixture-completed-export')
        self.assertEqual(self.item()['status'], 'exported')
        changed = self.ctx.rpcs['edit']({'project_id': self.project['id'], 'ops': [
            {'op': 'update', 'scene': 1, 'fields': {'headline': 'Edited frame'}}
        ]})['project']
        self.assertEqual(changed['revision'], 2)
        self.assertEqual(self.item()['status'], 'modified')

    def test_unknown_mp4_does_not_claim_current_export(self):
        exports = self.root / 'projects' / self.project['id'] / 'exports'
        exports.mkdir()
        (exports / 'unrelated.mp4').write_bytes(b'fixture')
        self.assertEqual(self.item()['status'], 'draft')


if __name__ == '__main__':
    unittest.main()
