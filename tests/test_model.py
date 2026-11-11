import tempfile
import unittest

from tests._pkg import load

ideacut = load(tempfile.mkdtemp())
from ideacut import model  # noqa: E402

BOARD = {'title': 'Demo', 'scenes': [
    {'type': 'title', 'headline': 'Hello *world*'},
    {'type': 'features', 'items': [{'title': 'Fast'}, {'title': 'Simple', 'icon': 'bolt'}]},
    {'type': 'outro', 'headline': 'Bye', 'cta': 'Start'}]}


class ModelTests(unittest.TestCase):
    def test_defaults_and_ids(self):
        p, warnings = model.normalize(BOARD)
        self.assertEqual(warnings, [])
        self.assertEqual((p['ratio'], p['theme'], p['music']['style']), ('16:9', 'midnight', 'ambient'))
        self.assertEqual([s['id'] for s in p['scenes']], ['s1', 's2', 's3'])
        self.assertEqual(p['scenes'][0]['transition'], 'none')
        self.assertTrue(all(s['duration'] >= 2.5 and s['duration_auto'] for s in p['scenes']))

    def test_near_misses_are_repaired_with_warnings(self):
        p, warnings = model.normalize({'title': 'X', 'ratio': 'vertical', 'theme': 'neon', 'scenes': [
            {'type': 'hero', 'title': 'Aliased headline', 'subtitle': 'Sub', 'bogus': 1},
            {'type': 'stats', 'items': [{'number': '98%', 'label': 'Happy'}]},
            {'type': 'features', 'bullets': ['One', 'Two'], 'transition': 'spin'}]})
        self.assertEqual(p['ratio'], '9:16')
        self.assertEqual(p['theme'], 'midnight')
        self.assertEqual(p['scenes'][0]['type'], 'title')
        self.assertEqual(p['scenes'][0]['headline'], 'Aliased headline')
        self.assertEqual(p['scenes'][0]['text'], 'Sub')
        self.assertEqual(p['scenes'][1]['items'][0]['value'], '98%')
        self.assertEqual([i['title'] for i in p['scenes'][2]['items']], ['One', 'Two'])
        self.assertTrue(any('bogus' in w for w in warnings))
        self.assertTrue(any('theme' in w for w in warnings))

    def test_unrepairable_storyboards_say_why(self):
        for bad, needle in (({'scenes': []}, 'scenes'), ({'scenes': [{'type': 'nope'}]}, 'unknown type'),
                            ({'scenes': [{'type': 'title'}]}, 'headline'), ({'scenes': [{'type': 'showcase'}]}, 'image')):
            with self.assertRaises(model.StoryboardError) as caught:
                model.normalize(bad)
            self.assertIn(needle, str(caught.exception))

    def test_focus_and_cursor_validation(self):
        scene = {'type': 'showcase', 'image': 'a.png', 'focus': {'x': .9, 'y': .1, 'width': .5, 'height': .2}, 'cursor': {'x': 2, 'y': 0}}
        p, warnings = model.normalize({'scenes': [scene]})
        self.assertAlmostEqual(p['scenes'][0]['focus']['w'], 0.1)
        self.assertNotIn('cursor', p['scenes'][0])
        self.assertTrue(any('cursor' in w for w in warnings))

    def test_edit_operations(self):
        p, _ = model.normalize(BOARD)
        p, _ = model.apply(p, [{'op': 'update', 'scene': 1, 'fields': {'headline': 'New', 'duration': 7}},
                               {'op': 'add', 'scene': {'type': 'quote', 'quote': 'Nice'}, 'at': 2},
                               {'op': 'move', 'scene': 4, 'to': 1},
                               {'op': 'set', 'fields': {'theme': 'paper'}}])
        self.assertEqual([s['type'] for s in p['scenes']], ['outro', 'title', 'quote', 'features'])
        self.assertEqual(p['scenes'][1]['headline'], 'New')
        self.assertEqual(p['scenes'][1]['duration'], 7)
        self.assertNotIn('duration_auto', p['scenes'][1])
        self.assertEqual(p['theme'], 'paper')
        self.assertEqual(p['scenes'][0]['transition'], 'none')
        self.assertEqual(len({s['id'] for s in p['scenes']}), 4)
        p, _ = model.apply(p, [{'op': 'remove', 'scene': 's1'}])
        self.assertEqual(len(p['scenes']), 3)
        with self.assertRaises(model.StoryboardError):
            model.apply(p, [{'op': 'update', 'scene': 9, 'fields': {'headline': 'x'}}])

    def test_language(self):
        self.assertEqual(model.normalize(dict(BOARD, language='English'))[0]['language'], 'en')
        self.assertEqual(model.normalize(dict(BOARD, language='id'))[0]['language'], 'id')
        p, warnings = model.normalize(dict(BOARD, language='klingon'))
        self.assertNotIn('language', p)
        self.assertTrue(any('language' in w for w in warnings))
        p, _ = model.apply(model.normalize(BOARD)[0], [{'op': 'set', 'fields': {'language': 'en'}}])
        self.assertEqual(p['language'], 'en')

    def test_narration_stretches_auto_duration(self):
        long = ' '.join(['word'] * 40)
        p, _ = model.normalize({'scenes': [{'type': 'title', 'headline': 'Hi', 'narration': long}]})
        self.assertGreaterEqual(p['scenes'][0]['duration'], 15)


if __name__ == '__main__':
    unittest.main()
