"""Phase 2 tests: kinetic caption configs and broll, news_card, split scenes."""
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tests._pkg import load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-v2-scenes-'))
ideacut = load(DATA)
from ideacut import model, render  # noqa: E402
from ideacut.store import Store  # noqa: E402


def can_render():
    try:
        render.browser_path()
        render.ffmpeg_path()
        import playwright  # noqa: F401
        return True
    except Exception:
        return False


class CaptionConfigTests(unittest.TestCase):
    def test_caption_styles_and_backward_compat(self):
        base = {'title': 'Cap', 'scenes': [{'type': 'title', 'headline': 'Hi'}]}
        self.assertEqual(model.normalize(base)[0]['captions'], 'off')
        self.assertEqual(model.normalize({**base, 'captions': False})[0]['captions'], 'off')
        self.assertEqual(model.normalize({**base, 'captions': True})[0]['captions'], 'clean')
        self.assertEqual(model.normalize({**base, 'captions': 'bold-pop'})[0]['captions'], 'bold-pop')
        self.assertEqual(model.normalize({**base, 'captions': 'karaoke'})[0]['captions'], 'karaoke')
        self.assertEqual(model.normalize({**base, 'captions': 'pop'})[0]['captions'], 'bold-pop')
        self.assertEqual(model.normalize({**base, 'captions': {'style': 'karaoke'}})[0]['captions'], 'karaoke')
        p, warnings = model.normalize({**base, 'captions': 'neon-glow'})
        self.assertEqual(p['captions'], 'off')
        self.assertTrue(any('captions' in w for w in warnings))


class NewSceneModelTests(unittest.TestCase):
    def test_broll_validation_and_aliases(self):
        p, w = model.normalize({'title': 'Broll', 'scenes': [
            {'type': 'b-roll', 'media': 'clip.mp4', 'motion': 'kenburns', 'scrim': 'subtle', 'headline': 'Look'},
            {'type': 'footage', 'media': 'bg.jpg', 'motion': 'drift', 'kicker': 'Live'},
        ]})
        self.assertEqual(w, [])
        self.assertEqual(p['scenes'][0]['type'], 'broll')
        self.assertEqual(p['scenes'][0]['clip'], 'clip.mp4')
        self.assertEqual(p['scenes'][0]['motion'], 'ken-burns')
        self.assertEqual(p['scenes'][1]['image'], 'bg.jpg')
        self.assertEqual(p['scenes'][1]['motion'], 'drift-right')
        with self.assertRaisesRegex(model.StoryboardError, 'clip.*image'):
            model.normalize({'title': 'Bad', 'scenes': [{'type': 'broll', 'headline': 'Missing media'}]})

    def test_news_card_validation_and_highlight_preserved(self):
        p, w = model.normalize({'title': 'Trend', 'scenes': [
            {'type': 'article', 'headline': 'AI Agents Hit New Milestone', 'quote': 'Local video creation now runs in seconds.',
             'highlight': 'runs in seconds', 'publisher': 'techcrunch.com', 'badge': 'TREND', 'date': 'Dec 2026'},
        ]})
        self.assertEqual(w, [])
        sc = p['scenes'][0]
        self.assertEqual(sc['type'], 'news_card')
        self.assertEqual(sc['source'], 'techcrunch.com')
        self.assertEqual(sc['excerpt'], 'Local video creation now runs in seconds.')
        self.assertEqual(sc['highlight'], 'runs in seconds')
        self.assertNotIn('focus', sc)
        with self.assertRaisesRegex(model.StoryboardError, 'headline|excerpt|image'):
            model.normalize({'title': 'Empty', 'scenes': [{'type': 'news_card', 'source': 'x.com'}]})

    def test_split_validation_and_aliases(self):
        p, w = model.normalize({'title': 'Compare', 'scenes': [
            {'type': 'before-after', 'headline': 'Speed Upgrade', 'divider': 'VS', 'ratio': 0.55,
             'before': {'title': 'Old', 'image': 'old.png'},
             'after': {'title': 'New', 'metrics': [{'value': '10x', 'label': 'Faster'}]}},
            {'type': 'compare', 'panels': ['a.png', 'b.mp4']},
        ]})
        self.assertEqual(w, [])
        s1 = p['scenes'][0]
        self.assertEqual(s1['type'], 'split')
        self.assertEqual(s1['left']['label'], 'Before')
        self.assertEqual(s1['left']['image'], 'old.png')
        self.assertEqual(s1['right']['label'], 'After')
        self.assertEqual(s1['right']['items'][0]['value'], '10x')
        s2 = p['scenes'][1]
        self.assertEqual(s2['left'], {'image': 'a.png'})
        self.assertEqual(s2['right'], {'clip': 'b.mp4'})
        self.assertEqual(model.images(p), ['old.png', 'a.png'])


@unittest.skipUnless(can_render(), 'needs Chrome/Edge, FFmpeg and playwright')
class NewSceneRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix='ideacut-v2-render-'))
        cls.img1 = cls.dir / 'hero.png'
        cls.img2 = cls.dir / 'card.png'
        Image.new('RGB', (1200, 800), '#1f3b8a').save(cls.img1)
        Image.new('RGB', (1200, 800), '#2d6a4f').save(cls.img2)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_render_broll_news_card_split_with_kinetic_captions_9_16_and_16_9(self):
        db = Store(DATA)
        for ratio, cap_style in (('9:16', 'bold-pop'), ('16:9', 'karaoke')):
            project, warnings = db.create({
                'title': f'V2 {ratio}',
                'ratio': ratio,
                'theme': 'midnight',
                'captions': cap_style,
                'music': 'none',
                'scenes': [
                    {'type': 'broll', 'image': str(self.img1), 'kicker': 'B-ROLL', 'headline': 'Full bleed *drift*',
                     'narration': 'Watch the words pop cleanly in sync.', 'duration': 3.0},
                    {'type': 'news_card', 'image': str(self.img2), 'source': 'github.com', 'badge': 'RELEASE',
                     'headline': 'Idea Cut 2.0 Launches', 'excerpt': 'Now with kinetic captions and trend cards.',
                     'highlight': 'kinetic captions', 'narration': 'Highlights sweep smoothly across the card.', 'duration': 3.0},
                    {'type': 'split', 'headline': 'Before vs *After*', 'divider': 'VS',
                     'left': {'label': 'Before', 'image': str(self.img1), 'title': 'Static slides'},
                     'right': {'label': 'After', 'title': 'Agentic Studio', 'items': [{'value': '10x', 'label': 'Faster'}, {'value': '4K', 'label': 'Crisp'}]},
                     'narration': 'Compare visuals and metrics side by side.', 'duration': 3.0},
                ],
            })
            self.assertEqual(warnings, [])
            # Inject word-level timestamps on scene 1 to exercise exact TTS timing sync
            project['narration_audio'] = {
                's1': {
                    'file': 'voice.wav', 'seconds': 2.0, 'hash': 'h',
                    'words': [
                        {'word': 'Watch', 'start': 0.0, 'end': 0.3},
                        {'word': 'the', 'start': 0.3, 'end': 0.5},
                        {'word': 'words', 'start': 0.5, 'end': 0.9},
                        {'word': 'pop', 'start': 0.9, 'end': 1.3},
                        {'word': 'cleanly', 'start': 1.3, 'end': 1.7},
                        {'word': 'in', 'start': 1.7, 'end': 1.85},
                        {'word': 'sync.', 'start': 1.85, 'end': 2.0},
                    ],
                },
            }
            folder = db.dir(project['id'])
            sheet = render.contact_sheet(project, folder / 'assets', folder / f'sheet-{ratio.replace(":", "x")}.png', [1.2, 4.4, 7.6])
            self.assertEqual(sheet['errors'], [])
            self.assertEqual(sheet['frames'], 3)
            with Image.open(sheet['path']) as img:
                self.assertGreater(len(img.convert('RGB').resize((200, 100)).getcolors(20000)), 400)


if __name__ == '__main__':
    unittest.main()
