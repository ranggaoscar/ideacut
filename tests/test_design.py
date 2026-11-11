"""Per-scene art direction: the knobs that keep every video from looking the same."""
import tempfile
import unittest
from pathlib import Path

from tests._pkg import load

load(Path(tempfile.mkdtemp(prefix='ideacut-design-test-')))
from ideacut import model  # noqa: E402


class DesignTests(unittest.TestCase):
    def make(self, design, kind='title', **extra):
        scene = {'type': kind, 'headline': 'A *strong* headline', 'design': design, **extra}
        project, warnings = model.normalize({'title': 'Design', 'scenes': [scene]})
        return project['scenes'][0], warnings

    def test_every_value_is_kept_and_rounded(self):
        scene, warnings = self.make({'x': -0.12, 'y': 0.08, 'scale': 1.12, 'rotate': -2.5,
                                     'motion': 'rise', 'easing': 'snappy', 'accent': '#2F5BFF'})
        self.assertEqual(scene['design'], {'x': -0.12, 'y': 0.08, 'scale': 1.12, 'rotate': -2.5,
                                           'motion': 'rise', 'easing': 'snappy', 'accent': '#2f5bff'})
        self.assertEqual(warnings, [])

    def test_out_of_range_and_unknown_values_are_dropped_with_a_warning(self):
        scene, warnings = self.make({'x': 9, 'scale': 0.1, 'motion': 'explode', 'blur': 4})
        self.assertIsNone(scene.get('design'))
        joined = ' '.join(warnings)
        for word in ('design.x', 'design.scale', 'design.motion', 'blur'):
            self.assertIn(word, joined)

    def test_no_design_keeps_the_designed_default(self):
        scene, warnings = self.make(None)
        self.assertNotIn('design', scene)
        self.assertEqual(warnings, [])

    def test_a_screenshot_crop_becomes_the_camera_focus(self):
        scene, _ = self.make({'crop': {'x': 0.1, 'y': 0.2, 'w': 0.5, 'h': 0.4}}, kind='showcase',
                             image='/tmp/shot.png')
        self.assertEqual(scene['focus'], {'x': 0.1, 'y': 0.2, 'w': 0.5, 'h': 0.4})
        self.assertEqual(scene['design'], {})

    def test_agent_and_editor_can_change_then_clear_it(self):
        project, _ = model.normalize({'title': 'Design', 'scenes': [{'type': 'title', 'headline': 'One'}]})
        changed, _ = model.apply(project, [{'op': 'update', 'scene': 1,
                                            'fields': {'design': {'scale': 1.25, 'motion': 'drift'}}}])
        self.assertEqual(changed['scenes'][0]['design']['scale'], 1.25)
        cleared, _ = model.apply(changed, [{'op': 'update', 'scene': 1, 'fields': {'design': None}}])
        self.assertNotIn('design', cleared['scenes'][0])


if __name__ == '__main__':
    unittest.main()
