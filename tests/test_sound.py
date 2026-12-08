"""Phase 1 tests: multi-provider TTS, voice presets, word timestamps, music catalog, SFX and auto-ducking."""
import json
import os
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tests._pkg import load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-sound-test-'))
ideacut = load(DATA)
from ideacut import model, sound  # noqa: E402


def write_tone_wav(path, length, freq=440.0, amp=0.4, rate=sound.RATE):
    n = int(round(length * rate))
    t = np.arange(n) / rate
    sig = np.sin(2 * np.pi * freq * t) * amp
    stereo = np.stack([sig, sig], axis=1)
    return sound._write_wav(path, stereo, rate=rate)


class VoicePresetAndModelTests(unittest.TestCase):
    def test_preset_resolution_en_and_id(self):
        id_nat = sound.resolve_voice('id-female-natural')
        self.assertEqual(id_nat['language'], 'id')
        self.assertEqual(id_nat['voices']['edge'], 'id-ID-GadisNeural')
        self.assertEqual(id_nat['preset'], 'id-female-natural')

        id_casual = sound.resolve_voice({'enabled': True, 'preset': 'id-male-casual'})
        self.assertEqual(id_casual['language'], 'id')
        self.assertEqual(id_casual['voices']['edge'], 'id-ID-ArdiNeural')
        self.assertEqual(id_casual['rate'], '+5%')

        en_founder = sound.resolve_voice({'enabled': True, 'preset': 'en-founder', 'rate': '+10%', 'pitch': '-2Hz'})
        self.assertEqual(en_founder['language'], 'en')
        self.assertEqual(en_founder['voices']['edge'], 'en-US-AndrewMultilingualNeural')
        self.assertEqual(en_founder['rate'], '+10%')
        self.assertEqual(en_founder['pitch'], '-2Hz')

        # Language fallback keeps v1.2 default Edge voices
        self.assertEqual(sound.resolve_voice(None, language='en')['voices']['edge'], 'en-US-AriaNeural')
        self.assertEqual(sound.resolve_voice(None, language='id')['voices']['edge'], 'id-ID-GadisNeural')

    def test_model_normalizes_voice_music_moods_and_sfx(self):
        board = {
            'title': 'Audio v2',
            'music': {'mood': 'hype-trend', 'volume': 0.4},
            'sfx': True,
            'voice': {'enabled': True, 'preset': 'id-pro-narrator', 'provider': 'edge', 'rate': 1.1, 'pitch': '-2Hz'},
            'scenes': [{'type': 'title', 'headline': 'Hello'}],
        }
        p, warnings = model.normalize(board)
        self.assertEqual(warnings, [])
        self.assertEqual(p['music'], {'style': 'hype-trend', 'volume': 0.4})
        self.assertIs(p['sfx'], True)
        self.assertEqual(p['voice'], {
            'enabled': True, 'preset': 'id-pro-narrator', 'provider': 'edge', 'rate': '+10%', 'pitch': '-2Hz',
        })

        # String shorthand for voice preset
        p2, w2 = model.normalize({'title': 'Short', 'voice': 'en-energetic', 'scenes': [{'type': 'title', 'headline': 'Hi'}]})
        self.assertEqual(w2, [])
        self.assertEqual(p2['voice'], {'enabled': True, 'preset': 'en-energetic'})

        # Backward compatibility: v1.2 defaults remain untouched
        p3, w3 = model.normalize({'title': 'Legacy', 'scenes': [{'type': 'title', 'headline': 'Old'}]})
        self.assertEqual(w3, [])
        self.assertIs(p3['sfx'], False)
        self.assertEqual(p3['voice'], {'enabled': False})
        self.assertEqual(p3['music'], {'style': 'ambient', 'volume': 0.5})

    def test_provider_chain_defaults_to_edge_and_honors_preferred(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('ELEVENLABS_API_KEY', None)
            os.environ.pop('GEMINI_API_KEY', None)
            os.environ.pop('GOOGLE_TTS_API_KEY', None)
            os.environ.pop('GOOGLE_API_KEY', None)
            chain = sound.provider_chain('auto')
            self.assertEqual(chain[0], 'edge')
            self.assertIn('kokoro', chain)
            self.assertEqual(chain[-1], 'hermes')

        with patch.dict(os.environ, {'ELEVENLABS_API_KEY': 'sk-test', 'GEMINI_API_KEY': 'gm-test'}):
            chain = sound.provider_chain('elevenlabs')
            self.assertEqual(chain[0], 'elevenlabs')
            self.assertEqual(chain[1], 'edge')
            self.assertIn('gemini', chain)


class WordTimestampTests(unittest.TestCase):
    def test_edge_word_boundary_parsing(self):
        boundaries = [
            {'text': 'Halo', 'offset': 500_000, 'duration': 3_000_000},     # 0.05 -> 0.35
            {'text': 'semuanya', 'offset': 3_600_000, 'duration': 5_400_000},  # 0.36 -> 0.90
        ]
        words, src = sound.parse_edge_word_boundaries(boundaries, 'Halo semuanya', 1.2)
        self.assertEqual(src, 'word_boundary')
        self.assertEqual(words, [
            {'word': 'Halo', 'start': 0.05, 'end': 0.35},
            {'word': 'semuanya', 'start': 0.36, 'end': 0.9},
        ])

    def test_empty_boundaries_falls_back_to_proportional(self):
        words, src = sound.parse_edge_word_boundaries([], 'Ship *faster*, every day.', 2.0)
        self.assertEqual(src, 'proportional')
        self.assertEqual([w['word'] for w in words], ['Ship', 'faster,', 'every', 'day.'])
        for i, w in enumerate(words):
            self.assertGreater(w['end'], w['start'])
            self.assertLessEqual(w['end'], 2.0)
            if i > 0:
                self.assertGreaterEqual(w['start'], words[i - 1]['end'] - 0.002)

    def test_elevenlabs_char_alignment_to_words(self):
        alignment = {
            'characters': list('Go now'),
            'character_start_times_seconds': [0.0, 0.1, 0.2, 0.3, 0.4, 0.5],
            'character_end_times_seconds': [0.1, 0.2, 0.3, 0.4, 0.5, 0.7],
        }
        words = sound.words_from_char_alignment(alignment, duration=0.8)
        self.assertEqual(words, [
            {'word': 'Go', 'start': 0.0, 'end': 0.2},
            {'word': 'now', 'start': 0.3, 'end': 0.7},
        ])

    def test_narrate_saves_words_json_and_falls_back_between_providers(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-tts-') as tmp:
            tmp_dir = Path(tmp)

            def fake_edge(text, raw_path, voice_id, rate='+0%', pitch='+0Hz'):
                write_tone_wav(raw_path, 1.4, freq=320)
                return Path(raw_path), [
                    {'text': 'Build', 'offset': 500_000, 'duration': 4_000_000},
                    {'text': 'videos', 'offset': 4_800_000, 'duration': 6_000_000},
                ]

            project, _ = model.normalize({
                'title': 'Narration',
                'language': 'en',
                'voice': {'enabled': True, 'preset': 'en-founder', 'provider': 'elevenlabs'},
                'scenes': [{'type': 'title', 'headline': 'Hi', 'narration': 'Build videos'}],
            })
            # ElevenLabs fails (no key) -> cleanly falls back to Edge TTS
            with patch.object(sound, '_speak_elevenlabs', side_effect=RuntimeError('ELEVENLABS_API_KEY is not set')), \
                 patch.object(sound, '_speak_edge', fake_edge):
                clips = sound.narrate(project, tmp_dir)

            self.assertIn('s1', clips)
            self.assertEqual(clips['s1']['provider'], 'edge')
            self.assertEqual(clips['s1']['words_file'], 's1_words.json')
            words_file = tmp_dir / 's1_words.json'
            self.assertTrue(words_file.is_file())
            saved = json.loads(words_file.read_text(encoding='utf-8'))
            self.assertEqual(saved['scene_id'], 's1')
            self.assertEqual(saved['source'], 'word_boundary')
            self.assertEqual([w['word'] for w in saved['words']], ['Build', 'videos'])


class MusicCatalogAndSfxTests(unittest.TestCase):
    def test_catalog_moods_and_user_override(self):
        cat = sound.load_catalog()
        for mood in model.MUSIC_MOODS:
            self.assertIn(mood, cat['moods'])
            selected = sound.select_music_track(mood)
            self.assertEqual(selected['mood'], mood)
            self.assertIn('bpm', selected)
            self.assertIn('energy', selected)

        # User-dropped track in plugin data takes priority for that mood
        with tempfile.TemporaryDirectory(prefix='ideacut-usermusic-') as udir:
            mood_dir = Path(udir) / 'lofi-tutorial'
            mood_dir.mkdir(parents=True)
            custom = mood_dir / 'my-chill-beat.wav'
            write_tone_wav(custom, 1.0, freq=220)
            chosen = sound.select_music_track('lofi-tutorial', user_music_dir=udir)
            self.assertEqual(chosen['source'], 'user')
            self.assertEqual(Path(chosen['path']), custom)

    def test_synth_music_supports_all_new_moods(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-synth-') as tmp:
            for mood in ('ambient', 'pulse', 'tech-launch', 'lofi-tutorial', 'hype-trend', 'cinematic', 'upbeat-short', 'minimal-corp'):
                out = Path(tmp) / f'{mood}.wav'
                sound.music(mood, 1.2, out)
                self.assertTrue(out.is_file())
                self.assertGreater(out.stat().st_size, 10000)

    def test_download_music_pack_blocks_private_ssrf_urls(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-pack-') as tmp:
            with self.assertRaisesRegex(ValueError, 'blocked'):
                sound.download_music_pack(tmp, [{'url': 'http://127.0.0.1/secret.mp3', 'mood': 'tech-launch'}])
            with self.assertRaisesRegex(ValueError, 'blocked'):
                sound.download_music_pack(tmp, [{'url': 'http://169.254.169.254/latest/meta-data/', 'mood': 'hype-trend'}])

    def test_sfx_event_collection_and_rendering(self):
        project, _ = model.normalize({
            'title': 'SFX Demo',
            'music': 'none',
            'sfx': True,
            'assets': {
                'demo.mp4': {
                    'kind': 'clip', 'duration': 8.0,
                    'events': {'events': [{'type': 'click', 't': 2.0}, {'type': 'click', 't': 5.0}]},
                },
            },
            'scenes': [
                {'type': 'title', 'headline': 'Start', 'duration': 3.0},
                {'type': 'showcase', 'image': 'a.png', 'cursor': {'x': 0.5, 'y': 0.5}, 'transition': 'slide', 'duration': 4.0},
                {'type': 'screen', 'clip': 'demo.mp4', 'trim': {'start': 1.0, 'end': 7.0}, 'speed': 2.0, 'transition': 'zoom', 'duration': 3.0},
                {'type': 'stats', 'items': [{'value': '10x', 'label': 'Fast'}, {'value': '99%', 'label': 'Up'}], 'transition': 'fade', 'duration': 4.0},
            ],
        })
        events = sound.collect_sfx_events(project)
        kinds = [e['kind'] for e in events]
        self.assertIn('whoosh', kinds)   # slide transition
        self.assertIn('rise', kinds)     # zoom transition
        self.assertIn('pop', kinds)      # fade transition
        self.assertIn('ding', kinds)     # stats reveals
        self.assertGreaterEqual(kinds.count('click'), 3)  # showcase + 2 trimmed screen clicks

        with tempfile.TemporaryDirectory(prefix='ideacut-sfx-') as tmp:
            out = Path(tmp) / 'sfx.wav'
            sound.render_sfx_track(events, 14.0, out)
            self.assertTrue(out.is_file())
            with wave.open(str(out), 'rb') as wf:
                self.assertEqual((wf.getnchannels(), wf.getframerate()), (2, sound.RATE))
                self.assertAlmostEqual(wf.getnframes() / sound.RATE, 14.0, delta=0.05)


class AutoDuckingTests(unittest.TestCase):
    def test_ducking_filter_supports_sidechain_and_fallback(self):
        sc_steps, bed, vox = sound.build_ducking_filter('[bed]', ['[v0]'], 6.0, [(1.0, 3.0)], use_sidechain=True)
        self.assertTrue(any('sidechaincompress' in s for s in sc_steps))
        self.assertEqual((bed, vox), ('[bed_duck]', '[vox_mix]'))

        fb_steps, bed2, vox2 = sound.build_ducking_filter('[bed]', ['[v0]'], 6.0, [(1.0, 3.0)], use_sidechain=False)
        self.assertTrue(any('between(t,' in s for s in fb_steps))
        self.assertEqual((bed2, vox2), ('[bed_duck]', '[v0]'))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires ffmpeg and ffprobe')
    def test_real_ffmpeg_sidechain_auto_ducking_and_sfx_mix(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-duck-') as tmp:
            audio_dir = Path(tmp)
            # Constant 220 Hz music bed (6s) and loud 1000 Hz voice burst at [0.35s..2.35s] on scene 2
            bed_file = audio_dir / 'bed.wav'
            write_tone_wav(bed_file, 6.0, freq=220.0, amp=0.5)
            vox_file = audio_dir / 'voice-s2.wav'
            write_tone_wav(vox_file, 2.0, freq=1000.0, amp=0.6)

            # Verify music-only ducking via sidechaincompress directly on bed + silent-then-voiced sidechain
            sc_file = audio_dir / 'sc.wav'
            n = int(6.0 * sound.RATE)
            sc_buf = np.zeros((n, 2), dtype=np.float64)
            t_v = np.arange(int(2.0 * sound.RATE)) / sound.RATE
            sc_buf[int(2.0 * sound.RATE):int(4.0 * sound.RATE), 0] = np.sin(2 * np.pi * 1000 * t_v) * 0.7
            sc_buf[int(2.0 * sound.RATE):int(4.0 * sound.RATE), 1] = sc_buf[int(2.0 * sound.RATE):int(4.0 * sound.RATE), 0]
            sound._write_wav(sc_file, sc_buf)

            ducked = audio_dir / 'ducked-only.wav'
            sound._ffmpeg([
                '-i', str(bed_file), '-i', str(sc_file),
                '-filter_complex', '[0:a][1:a]sidechaincompress=threshold=0.015:ratio=5:attack=60:release=420:makeup=1[out]',
                '-map', '[out]', '-t', '6.0', '-ar', str(sound.RATE), '-ac', '2', str(ducked),
            ])
            with wave.open(str(ducked), 'rb') as wf:
                samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2').astype(np.float64).reshape(-1, 2) / 32767.0
            rms_before = float(np.sqrt(np.mean(samples[int(0.5 * sound.RATE):int(1.5 * sound.RATE)] ** 2)))
            rms_during = float(np.sqrt(np.mean(samples[int(2.5 * sound.RATE):int(3.5 * sound.RATE)] ** 2)))
            rms_after = float(np.sqrt(np.mean(samples[int(5.0 * sound.RATE):int(5.8 * sound.RATE)] ** 2)))
            # Music dips noticeably during speech and swells back up afterward
            self.assertLess(rms_during, rms_before * 0.65)
            self.assertGreater(rms_after, rms_during * 1.4)

            # Full track() end-to-end mix with music + voice + SFX
            project, _ = model.normalize({
                'title': 'Full Mix',
                'music': {'style': 'tech-launch', 'volume': 0.5},
                'sfx': True,
                'voice': {'enabled': True, 'preset': 'en-founder'},
                'scenes': [
                    {'type': 'title', 'headline': 'Intro', 'duration': 2.0},
                    {'type': 'stats', 'items': [{'value': '50%', 'label': 'Faster'}], 'narration': 'Half the time.', 'transition': 'slide', 'duration': 3.5},
                ],
                'narration_audio': {'s2': {'file': 'voice-s2.wav', 'seconds': 2.0, 'hash': 'h'}},
            })
            mix_out = audio_dir / 'mix.wav'
            res = sound.track(project, audio_dir, mix_out)
            self.assertEqual(res, str(mix_out))
            self.assertAlmostEqual(sound.seconds(mix_out), 5.5, delta=0.1)

            # Silent project with sfx=False returns None
            silent, _ = model.normalize({'title': 'Silent', 'music': 'none', 'sfx': False, 'scenes': [{'type': 'title', 'headline': 'Quiet', 'duration': 2.0}]})
            self.assertIsNone(sound.track(silent, audio_dir, audio_dir / 'none.wav'))


class SecretAndRedirectSecurityTests(unittest.TestCase):
    def test_google_api_key_is_never_reused_for_google_tts(self):
        with patch.dict(os.environ, {'GOOGLE_API_KEY': 'hermes-provider-key'}, clear=False):
            os.environ.pop('GOOGLE_TTS_API_KEY', None)
            self.assertNotIn('google', sound.provider_chain('auto'))
            with self.assertRaisesRegex(RuntimeError, 'GOOGLE_TTS_API_KEY'):
                sound._speak_google('hello', Path(tempfile.gettempdir()) / 'unused.mp3', 'en-US-Studio-O')

    def test_no_redirect_handler_refuses_redirects_for_keyed_tts(self):
        import urllib.error
        import urllib.request
        handler = sound._NoRedirectHandler()
        req = urllib.request.Request('https://api.elevenlabs.io/v1/text-to-speech/abc/with-timestamps')
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            handler.redirect_request(req, None, 302, 'Found', {}, 'https://evil.example/steal')
        self.assertEqual(ctx.exception.code, 302)
        ctx.exception.close()

    def test_get_secret_delegates_to_agent_secret_scope_when_present(self):
        import sys
        import types
        fake_agent = types.ModuleType('agent')
        fake_scope = types.ModuleType('agent.secret_scope')
        calls = []

        def fake_get_secret(name, default=None):
            calls.append(name)
            return 'scoped-val' if name == 'ELEVENLABS_API_KEY' else default

        fake_scope.get_secret = fake_get_secret
        fake_agent.secret_scope = fake_scope
        with patch.dict(sys.modules, {'agent': fake_agent, 'agent.secret_scope': fake_scope}):
            self.assertEqual(sound._get_secret('ELEVENLABS_API_KEY'), 'scoped-val')
            self.assertEqual(calls, ['ELEVENLABS_API_KEY'])


if __name__ == '__main__':
    unittest.main()
