"""Phase 3 tests: authenticated demo recording isolation, idle-gap compression, and macOS chrome options."""
import json
import tempfile
import unittest
from pathlib import Path

from tests._pkg import load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-rec-v2-'))
ideacut = load(DATA)
from ideacut import model, recorder  # noqa: E402


class _FakeDirector:
    def __init__(self, trace):
        self.trace = trace
        self.events = []
        self.cursor = []
        self.idle = []
        self.navigated = False

    def wait(self, sec):
        self.trace.append(('wait', sec))

    def act(self, step):
        self.trace.append(('act', dict(step)))
        if step.get('fail'):
            raise recorder.RecordError('boom')
        ev = {'type': 'type' if 'type' in step else 'click', 't': 10.0}
        if 'type' in step and not step.get('secret'):
            ev['text'] = step['type']
        self.events.append(ev)
        self.cursor.append([10.0, 100.0, 100.0])
        self.idle.append((10.0, 11.5))


class _FakeFilm:
    def __init__(self, trace):
        self.trace = trace
        self.started = False

    def start(self):
        self.started = True
        self.trace.append(('film.start',))


class PreRecordingIsolationTests(unittest.TestCase):
    def test_default_include_auth_false_runs_pre_steps_before_filming_and_clears_telemetry(self):
        trace = []
        director = _FakeDirector(trace)
        film = _FakeFilm(trace)
        pre = [
            {'click': 'Sign in'},
            {'type': 'user@example.com', 'into': 'Email'},
            {'type': 'TopSecretPassword123!', 'into': 'Password', 'submit': True},
            {'click': 'Cookie banner', 'fail': True, 'optional': True},
        ]
        problems = recorder._run_pre_steps(director, pre, film, include_auth=False)

        self.assertTrue(film.started)
        start_idx = trace.index(('film.start',))
        act_indices = [i for i, item in enumerate(trace) if item[0] == 'act']
        # Every pre_step occurred strictly BEFORE film.start()
        self.assertTrue(all(i < start_idx for i in act_indices))
        # Password/email steps had secret=True enforced
        typed_steps = [item[1] for item in trace if item[0] == 'act' and 'type' in item[1]]
        self.assertTrue(all(s.get('secret') is True for s in typed_steps))
        # Setup telemetry is completely wiped before recording begins
        self.assertEqual(director.events, [])
        self.assertEqual(director.cursor, [])
        self.assertEqual(director.idle, [])
        # Optional skip recorded cleanly without credential leakage
        self.assertEqual(len(problems), 1)
        self.assertNotIn('TopSecretPassword123!', ' '.join(problems))

    def test_include_auth_true_starts_filming_before_pre_steps(self):
        trace = []
        director = _FakeDirector(trace)
        film = _FakeFilm(trace)
        recorder._run_pre_steps(director, [{'click': 'Login'}, {'type': 'pw', 'into': 'Pass', 'secret': True}], film, include_auth=True)
        start_idx = trace.index(('film.start',))
        act_indices = [i for i, item in enumerate(trace) if item[0] == 'act']
        self.assertTrue(all(i > start_idx for i in act_indices))
        # Explicitly secret step still omits text from event log
        self.assertEqual(len(director.events), 2)
        self.assertNotIn('text', director.events[1])

    def test_storage_state_validation_and_ssrf_preserved(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-state-') as tmp:
            good = Path(tmp) / 'auth.json'
            good.write_text(json.dumps({'cookies': [{'name': 'sid', 'value': 'x', 'domain': 'example.com', 'path': '/'}], 'origins': []}), encoding='utf-8')
            loaded = recorder._validate_storage_state(good)
            self.assertEqual(len(loaded['cookies']), 1)

            bad_ext = Path(tmp) / 'auth.txt'
            bad_ext.write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, r'\.json'):
                recorder._validate_storage_state(bad_ext)

            bad_shape = Path(tmp) / 'empty.json'
            bad_shape.write_text(json.dumps({'foo': 'bar'}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'cookies'):
                recorder._validate_storage_state(bad_shape)

            with self.assertRaisesRegex(ValueError, 'not found'):
                recorder._validate_storage_state(Path(tmp) / 'missing.json')

            # SSRF guard still blocks private/metadata URLs even when storage_state_path is valid
            with self.assertRaisesRegex(ValueError, 'blocked'):
                recorder.record('http://127.0.0.1:8080/admin', [{'wait': 1}], tmp, storage_state_path=str(good))
            with self.assertRaisesRegex(ValueError, 'blocked'):
                recorder.record('http://169.254.169.254/latest/meta-data/', [{'wait': 1}], tmp, pre_steps=[{'wait': 0.5}])


class IdleGapCompressionTests(unittest.TestCase):
    def test_compresses_dead_air_over_2s_while_preserving_short_pauses_and_dom_activity(self):
        # 12s recording: click at 100.5, dead air until 106.5 (6s gap), click at 106.6,
        # short pause until 108.0 (1.4s < 2s), click at 108.2, DOM activity at 110.0, end 112.0.
        start, end = 100.0, 112.0
        events = [
            {'type': 'click', 't': 100.5},
            {'type': 'click', 't': 106.6},
            {'type': 'click', 't': 108.2},
        ]
        dom_changes = [110.0]
        gaps = recorder.find_idle_gaps(start, end, events=events, cursor=[], dom_changes=dom_changes, threshold=2.0)
        # Exactly one long dead-air gap (between ~100.85 and ~106.45)
        self.assertEqual(len(gaps), 1)
        ga, gb = gaps[0]
        self.assertGreater(ga, 100.8)
        self.assertLess(gb, 106.5)

        to_film, film_len = recorder._timeline(start, end, gaps)
        # Raw 12.0s compressed cleanly down by > 4.0s
        self.assertLess(film_len, 8.2)
        self.assertGreater(film_len, 5.5)
        # Events stay strictly ordered in film time
        self.assertLess(to_film(100.5), to_film(106.6))
        self.assertLess(to_film(106.6), to_film(108.2))

    def test_pointer_movement_prevents_false_idle_trimming(self):
        # Pointer smoothly gliding every 0.5s across a 6s window means ZERO dead air!
        start, end = 0.0, 6.0
        cursor = [[i * 0.5, i * 60.0, 200.0] for i in range(13)]
        gaps = recorder.find_idle_gaps(start, end, events=[], cursor=cursor, dom_changes=[], threshold=2.0)
        self.assertEqual(gaps, [])


class ChromeAndBackdropModelTests(unittest.TestCase):
    def test_macos_frame_and_backdrop_options_validate(self):
        p, w = model.normalize({
            'title': 'Polish',
            'scenes': [
                {'type': 'screen', 'clip': 'a.mp4', 'frame': 'macos', 'backdrop': 'ocean'},
                {'type': 'showcase', 'image': 'b.png', 'frame': 'macos', 'backdrop': 'sunset'},
            ],
        })
        self.assertEqual(w, [])
        self.assertEqual((p['scenes'][0]['frame'], p['scenes'][0]['backdrop']), ('macos', 'ocean'))
        self.assertEqual((p['scenes'][1]['frame'], p['scenes'][1]['backdrop']), ('macos', 'sunset'))


if __name__ == '__main__':
    unittest.main()
