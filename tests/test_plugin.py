import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tests._pkg import Context, load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-test-'))
ideacut = load(DATA)
from ideacut import render  # noqa: E402


def can_render():
    try:
        render.browser_path()
        render.ffmpeg_path()
        import playwright  # noqa: F401
        return True
    except Exception:
        return False


class PluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import plugins.plugin_storage as storage
        storage.plugin_data_dir = lambda name: DATA
        cls.ctx = Context()
        ideacut.register(cls.ctx)
        cls.shot = DATA / 'shot.png'
        Image.new('RGB', (1600, 2600), '#2a4bd8').save(cls.shot)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(DATA, ignore_errors=True)

    def call(self, name, **args):
        return json.loads(self.ctx.tools[name]['handler'](args))

    def board(self):
        return {'title': 'Test Product', 'music': 'pulse', 'scenes': [
            {'type': 'title', 'headline': 'Ship *faster*', 'duration': 1.5},
            {'type': 'showcase', 'image': str(self.shot), 'headline': 'The dashboard', 'focus': {'x': .1, 'y': .1, 'w': .3, 'h': .1},
             'cursor': {'x': .2, 'y': .15}, 'duration': 2},
            {'type': 'outro', 'headline': 'Try it', 'cta': 'Start', 'duration': 1.5}]}

    def test_registration(self):
        self.assertEqual(set(self.ctx.tools), {
            'ideacut_create', 'ideacut_edit', 'ideacut_get', 'ideacut_capture', 'ideacut_record',
            'ideacut_fetch_media', 'ideacut_clip_highlights', 'ideacut_trend_capture',
            'ideacut_preview', 'ideacut_export',
        })
        self.assertEqual(set(self.ctx.rpcs), {'projects', 'project', 'edit', 'create', 'delete', 'asset', 'export', 'job', 'info'})
        for tool in self.ctx.tools.values():
            self.assertEqual(tool['schema']['parameters']['type'], 'object')
            self.assertEqual(tool['toolset'], 'ideacut')

    def test_create_edit_undo_share_one_project(self):
        made = self.call('ideacut_create', **self.board())
        pid = made['project_id']
        self.assertIn('3 scenes', made['summary'])
        project = self.ctx.rpcs['project']({'project_id': pid})['project']
        image = project['scenes'][1]['image']
        self.assertIn(image, project['assets'])
        self.assertEqual(project['assets'][image]['height'], 2600)
        self.assertTrue(self.ctx.rpcs['asset']({'project_id': pid, 'name': image})['url'].startswith('data:image/jpeg;base64,'))
        # the agent edits, then the human edits the same project from the page
        self.call('ideacut_edit', project_id=pid, ops=[{'op': 'update', 'scene': 1, 'fields': {'headline': 'Agent words'}}])
        human = self.ctx.rpcs['edit']({'project_id': pid, 'ops': [{'op': 'set', 'fields': {'theme': 'paper'}}]})
        self.assertEqual(human['project']['scenes'][0]['headline'], 'Agent words')
        self.assertEqual(human['project']['theme'], 'paper')
        seen = self.call('ideacut_get', project_id=pid)['project']
        self.assertEqual(seen['theme'], 'paper')
        undone = self.ctx.rpcs['edit']({'project_id': pid, 'action': 'undo'})
        self.assertEqual(undone['project']['theme'], 'midnight')
        self.assertTrue(undone['history']['redo'])
        redone = self.ctx.rpcs['edit']({'project_id': pid, 'action': 'redo'})
        self.assertEqual(redone['project']['theme'], 'paper')

    def test_errors_are_plain_sentences(self):
        self.assertIn('unknown type', self.call('ideacut_create', title='x', scenes=[{'type': 'laser'}])['error'])
        self.assertIn('image not found', self.call('ideacut_create', title='x', scenes=[{'type': 'photo', 'image': 'C:/nope/missing.png'}])['error'])
        self.assertIn('http', self.call('ideacut_capture', url='file:///etc/passwd')['error'])
        self.assertIn('blocked', self.call('ideacut_capture', url='http://169.254.169.254/latest/meta-data/')['error'])
        self.assertFalse(render._reachable('http://localhost:3000/'))
        # DNS preflight is not a transport pinning guarantee; see security regressions.
        self.assertIn('Unknown job', self.call('ideacut_export', job='invented')['error'])
        self.assertEqual([p for p in DATA.joinpath('projects').iterdir() if p.name.startswith('x-')], [])

    @unittest.skipUnless(can_render(), 'needs Chrome/Edge, FFmpeg and playwright')
    def test_preview_and_export_real_video(self):
        pid = self.call('ideacut_create', **self.board())['project_id']
        sheet = self.call('ideacut_preview', project_id=pid)
        self.assertEqual((sheet['frames'], sheet['errors']), (3, []))
        with Image.open(sheet['path']) as image:
            self.assertGreater(len(image.convert('RGB').resize((200, 100)).getcolors(20000)), 500)
        result = self.call('ideacut_export', project_id=pid, quality='720p')
        while not result.get('done'):
            self.assertNotIn('error', result)
            result = self.call('ideacut_export', job=result['job'])
        self.assertEqual((result['width'], result['height'], result['frames'], result['errors']), (1280, 720, 150, []))
        self.assertTrue(result['media'].startswith('MEDIA:'))
        probe = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', result['path']],
                                          capture_output=True, text=True, check=True).stdout)
        kinds = {s['codec_type']: s for s in probe['streams']}
        self.assertEqual(kinds['video']['codec_name'], 'h264')
        self.assertEqual(kinds['audio']['codec_name'], 'aac')
        self.assertAlmostEqual(float(kinds['video']['duration']), 5.0, delta=0.1)


if __name__ == '__main__':
    unittest.main()
