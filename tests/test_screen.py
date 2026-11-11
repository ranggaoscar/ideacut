"""v1.2 screen scenes: video clips, recorder logs and the directed camera."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests._pkg import load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-screen-'))
ideacut = load(DATA)
from ideacut import model, recorder, render  # noqa: E402
from ideacut.store import Store, clean_events  # noqa: E402


def can_render():
    try:
        render.browser_path()
        render.ffmpeg_path()
        import playwright  # noqa: F401
        return True
    except Exception:
        return False


def make_clip(path, seconds=2, size='640x400', rate=24):
    subprocess.run([render.ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                    f'testsrc2=size={size}:rate={rate}:duration={seconds}', '-c:v', 'libvpx-vp9', '-b:v', '1M', str(path)],
                   check=True, timeout=120)
    return path


class ScreenModelTests(unittest.TestCase):
    def scene(self, **fields):
        project, warnings = model.normalize({'title': 'T', 'scenes': [{'type': 'screen', 'clip': 'a.mp4', **fields}]})
        return project['scenes'][0], warnings

    def test_fields_are_validated_and_repaired(self):
        scene, warnings = self.scene(trim={'start': 1, 'end': 6}, speed=9, zoom=1.6, cursor=False, crop={'x': .1, 'y': .1, 'w': .5, 'h': .5})
        self.assertEqual(scene['trim'], {'start': 1.0, 'end': 6.0})
        self.assertEqual(scene['speed'], 4.0)
        self.assertEqual(scene['zoom'], 1.6)
        self.assertIs(scene['cursor'], False)
        self.assertTrue(any('speed' in w for w in warnings))
        bad, warnings = self.scene(trim={'start': 5, 'end': 2}, zoom='wild')
        self.assertNotIn('trim', bad)
        self.assertNotIn('zoom', bad)
        self.assertEqual(len(warnings), 2)

    def test_clip_is_required_but_old_screen_scenes_still_work(self):
        with self.assertRaises(model.StoryboardError):
            model.normalize({'title': 'T', 'scenes': [{'type': 'screen', 'headline': 'x'}]})
        project, _ = model.normalize({'title': 'T', 'scenes': [{'type': 'screen', 'image': 'shot.png'}]})
        self.assertEqual(project['scenes'][0]['type'], 'showcase')
        project, _ = model.normalize({'title': 'T', 'scenes': [{'type': 'recording', 'video': 'take.mp4'}]})
        self.assertEqual(project['scenes'][0]['clip'], 'take.mp4')

    def test_duration_follows_the_clip_after_trim_and_speed(self):
        project, _ = model.normalize({'title': 'T', 'assets': {'a.mp4': {'kind': 'clip', 'duration': 20}},
                                      'scenes': [{'type': 'screen', 'clip': 'a.mp4', 'trim': {'start': 2, 'end': 14}, 'speed': 2}]})
        self.assertEqual(project['scenes'][0]['duration'], 6.0)
        project, _ = model.normalize({'title': 'T', 'scenes': [{'type': 'screen', 'clip': 'a.mp4', 'duration': 75}]})
        self.assertEqual(project['scenes'][0]['duration'], 75)


class RecorderLogicTests(unittest.TestCase):
    def test_waiting_for_a_page_is_squeezed_out_of_the_film(self):
        to_film, length = recorder._timeline(100.0, 110.0, [(103.0, 107.0)])
        self.assertAlmostEqual(length, 6.4)
        self.assertAlmostEqual(to_film(102.0), 2.0)
        self.assertAlmostEqual(to_film(108.0), 4.4)
        self.assertLess(to_film(105.0), 3.4)
        _, untouched = recorder._timeline(0.0, 5.0, [(1.0, 1.3)])
        self.assertAlmostEqual(untouched, 5.0)

    def test_event_logs_are_reduced_to_safe_numbers_and_short_text(self):
        log = {'source': 'ideacut-recorder', 'url': 'https://example.com', 'viewport': {'width': 1440, 'height': 900},
               'cursor': [[i / 100, 0.5, 0.5] for i in range(300)] + [['x', 1, 2]],
               'events': [{'type': 'click', 't': 1.2, 'x': .4, 'y': .2, 'box': [.1, .1, .2, .05], 'label': 'L' * 300, 'focus': False},
                          {'type': 'script', 't': 1}, {'type': 'scroll', 't': 'soon'}]}
        out = clean_events(log)
        self.assertEqual(len(out['events']), 1)
        self.assertEqual(len(out['events'][0]['label']), 80)
        self.assertIs(out['events'][0]['focus'], False)
        self.assertLess(len(out['cursor']), 90)
        self.assertIsNone(clean_events({'events': []}))


@unittest.skipUnless(can_render(), 'needs Chrome/Edge, FFmpeg and playwright')
class ScreenRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix='ideacut-clip-'))
        cls.clip = make_clip(cls.dir / 'take.webm')
        (cls.dir / 'take.events.json').write_text(json.dumps({
            'source': 'ideacut-recorder', 'url': 'https://example.com', 'viewport': {'width': 1440, 'height': 900},
            'cursor': [[0, .7, .8], [0.8, .3, .3], [2, .3, .3]],
            'events': [{'type': 'click', 't': 0.9, 'x': .3, 'y': .3, 'box': [.25, .28, .1, .04], 'label': 'Here'}]}), encoding='utf-8')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_import_render_and_export_a_screen_scene(self):
        db = Store(DATA)
        project, _ = db.create({'title': 'Clip', 'music': 'none', 'scenes': [
            {'type': 'title', 'headline': 'Hi', 'duration': 2},
            {'type': 'screen', 'clip': str(self.clip), 'headline': 'The *flow*', 'speed': 0.5}]})
        scene = project['scenes'][1]
        meta = project['assets'][scene['clip']]
        self.assertEqual(meta['kind'], 'clip')
        self.assertEqual((meta['width'], meta['height'], meta['fps']), (640, 400, 30))
        self.assertAlmostEqual(meta['duration'], 2.0, delta=0.1)
        self.assertEqual(meta['events']['events'][0]['label'], 'Here')
        self.assertAlmostEqual(scene['duration'], 4.0, delta=0.2)
        folder = db.dir(project['id'])
        sheet = render.contact_sheet(project, folder / 'assets', folder / 'sheet.png', [2.5, 4.0])
        self.assertEqual(sheet['errors'], [])
        out = render.export(project, folder / 'assets', folder / 'exports' / 'clip.mp4', '720p')
        self.assertEqual((out['width'], out['height']), (1280, 720))
        self.assertAlmostEqual(out['duration'], 6.0, delta=0.1)
        self.assertEqual(out['errors'], [])
        # the same file twice is imported once
        again, _ = db.edit(project['id'], [{'op': 'add', 'scene': {'type': 'screen', 'clip': str(self.clip)}}])
        self.assertEqual(len([a for a in again['assets'].values() if a.get('kind') == 'clip']), 1)


if __name__ == '__main__':
    unittest.main()
