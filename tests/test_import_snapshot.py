"""The import path must decode the copy, not the user's file that could be swapped."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tests._pkg import load

load(Path(tempfile.mkdtemp(prefix='ideacut-import-test-')))
from ideacut import model, store  # noqa: E402


class SnapshotImportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='ideacut-import-root-'))
        self.db = store.Store(self.root)
        project, _ = self.db.create({'title': 'Import', 'scenes': [{'type': 'title', 'headline': 'Hi'}]})
        self.pid = project['id']
        self.folder = self.db.dir(self.pid)
        self.image = self.root / 'shot.png'
        Image.new('RGB', (320, 200), '#2140ff').save(self.image)

    def test_asset_is_built_from_a_private_copy(self):
        assets = {}
        name = self.db._import(self.folder, self.image, assets)
        self.assertTrue((self.folder / 'assets' / name).is_file())
        self.assertEqual(assets[name]['width'], 320)
        self.assertEqual([p.name for p in (self.folder / 'assets').iterdir() if p.name.startswith('.import-')], [])

    def test_decoder_reads_the_snapshot_even_if_the_source_changes(self):
        seen = {}
        real_open = Image.open

        def spy(path, *args, **kwargs):
            seen['path'] = Path(path)
            return real_open(path, *args, **kwargs)

        with patch('PIL.Image.open', spy):
            self.db._import(self.folder, self.image, {})
        self.assertTrue(seen['path'].name.startswith('.import-'), seen['path'])
        self.assertNotEqual(seen['path'], self.image)

    def test_a_broken_file_leaves_no_staging_behind(self):
        broken = self.root / 'broken.png'
        broken.write_bytes(b'not an image at all')
        with self.assertRaises(model.StoryboardError):
            self.db._import(self.folder, broken, {})
        leftovers = [p.name for p in (self.folder / 'assets').iterdir() if p.name.startswith('.import-')]
        self.assertEqual(leftovers, [])

    def test_oversized_file_is_refused_before_decoding(self):
        big = self.root / 'big.png'
        big.write_bytes(b'0' * (store.MAX_BYTES + 1))
        with self.assertRaisesRegex(model.StoryboardError, 'under 60 MB'):
            self.db._import(self.folder, big, {})
        staging = self.folder / 'assets'
        self.assertEqual([p.name for p in staging.iterdir() if p.name.startswith('.import-')] if staging.is_dir() else [], [])


if __name__ == '__main__':
    unittest.main()
