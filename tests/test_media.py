"""Phase 4 tests: ideacut_fetch_media, ideacut_clip_highlights, and ideacut_trend_capture."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from tests._pkg import Context, load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-media-test-'))
ideacut = load(DATA)
from ideacut import media, model, render, sound  # noqa: E402


def make_test_video_with_bursts(path, duration=12.0, bursts=((2.0, 5.5), (8.0, 11.0))):
    """Synthesize a real MP4 with loud audio bursts separated by silence."""
    wav_path = path.with_suffix('.wav')
    n = int(round(duration * sound.RATE))
    buf = np.zeros((n, 2), dtype=np.float64)
    for a, b in bursts:
        i0, i1 = int(a * sound.RATE), int(b * sound.RATE)
        t = np.arange(max(0, i1 - i0)) / sound.RATE
        tone = (np.sin(2 * np.pi * 440 * t) + 0.4 * np.sin(2 * np.pi * 880 * t)) * 0.65
        buf[i0:i1, 0] = tone
        buf[i0:i1, 1] = tone
    sound._write_wav(wav_path, buf)
    subprocess.run([
        render.ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-y',
        '-f', 'lavfi', '-i', f'color=c=navy:s=320x240:r=30:d={duration}',
        '-i', str(wav_path),
        '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-shortest', str(path),
    ], check=True, timeout=120)
    wav_path.unlink(missing_ok=True)
    return path


class FetchMediaTests(unittest.TestCase):
    def test_wikimedia_search_and_download_saves_license_metadata(self):
        fake_api = {
            'query': {
                'pages': {
                    '1': {
                        'title': 'File:Mountain_Sunrise.jpg',
                        'imageinfo': [{
                            'url': 'https://upload.wikimedia.org/mountain.jpg',
                            'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Mountain_Sunrise.jpg',
                            'mime': 'image/jpeg',
                            'size': 120000,
                            'extmetadata': {
                                'LicenseShortName': {'value': 'CC0'},
                                'Artist': {'value': '<a href="#">Jane Doe</a>'},
                                'LicenseUrl': {'value': 'https://creativecommons.org/publicdomain/zero/1.0/'},
                            },
                        }],
                    }
                }
            }
        }

        def fake_download(url, dest_path, allowed_mimes=(), max_bytes=0, **_):
            Image.new('RGB', (64, 64), '#3366aa').save(dest_path, 'JPEG')
            return {'path': str(dest_path), 'bytes': Path(dest_path).stat().st_size, 'content_type': 'image/jpeg', 'url': url}

        with tempfile.TemporaryDirectory(prefix='ideacut-fetch-') as tmp:
            with patch.object(render, 'safe_fetch_json', return_value=fake_api), \
                 patch.object(render, 'safe_download', side_effect=fake_download):
                res = media.fetch_media('mountain sunrise', tmp, kind='photo', count=2, source='wikimedia')

            self.assertEqual(res['count'], 1)
            item = res['items'][0]
            self.assertEqual(item['source'], 'wikimedia')
            self.assertEqual(item['license'], 'CC0')
            self.assertEqual(item['attribution'], 'Jane Doe')
            self.assertTrue(Path(item['path']).is_file())
            self.assertTrue(Path(item['license_file']).is_file())
            self.assertTrue(Path(res['licenses_file']).is_file())
            saved_lic = json.loads(Path(item['license_file']).read_text(encoding='utf-8'))
            self.assertEqual(saved_lic['license'], 'CC0')

    def test_rejects_mismatched_magic_bytes(self):
        fake_cand = [{
            'kind': 'photo', 'title': 'fake.jpg', 'url': 'https://example.com/fake.jpg',
            'mime': 'image/jpeg', 'source': 'wikimedia', 'source_url': 'https://example.com',
            'license': 'CC0', 'attribution': 'Tester', 'license_url': '',
        }]

        def fake_html_download(url, dest_path, **_):
            Path(dest_path).write_bytes(b'<html>not an image</html>')
            return {'path': str(dest_path), 'bytes': 25, 'content_type': 'image/jpeg', 'url': url}

        with tempfile.TemporaryDirectory(prefix='ideacut-magic-') as tmp:
            with patch.object(media, 'search_wikimedia', return_value=fake_cand), \
                 patch.object(render, 'safe_download', side_effect=fake_html_download):
                res = media.fetch_media('test', tmp, kind='photo', count=1, source='wikimedia')
            self.assertEqual(res['count'], 0)
            self.assertTrue(any('signature' in w for w in res.get('warnings', [])))

    def test_pexels_and_pixabay_parsing_with_env_keys(self):
        pexels_resp = {
            'videos': [{
                'id': 42, 'url': 'https://www.pexels.com/video/42',
                'user': {'name': 'Alex'},
                'video_files': [{'width': 1280, 'file_type': 'video/mp4', 'link': 'https://videos.pexels.com/42.mp4'}],
            }]
        }
        pixabay_resp = {
            'hits': [{
                'id': 99, 'tags': 'coding, laptop', 'user': 'Sam',
                'pageURL': 'https://pixabay.com/photos/99',
                'largeImageURL': 'https://cdn.pixabay.com/99.jpg',
            }]
        }
        with patch.dict(os.environ, {'PEXELS_API_KEY': 'px-key', 'PIXABAY_API_KEY': 'pb-key'}):
            with patch.object(render, 'safe_fetch_json', return_value=pexels_resp):
                vids = media.search_pexels('coding', kind='video', count=1)
                self.assertEqual((vids[0]['source'], vids[0]['kind'], vids[0]['attribution']), ('pexels', 'video', 'Alex'))
            with patch.object(render, 'safe_fetch_json', return_value=pixabay_resp):
                pics = media.search_pixabay('coding', kind='photo', count=1)
                self.assertEqual((pics[0]['source'], pics[0]['kind'], pics[0]['attribution']), ('pixabay', 'photo', 'Sam'))

    def test_safe_download_blocks_private_and_metadata_ssrf(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-ssrf-') as tmp:
            for bad_url in ('http://127.0.0.1/a.jpg', 'http://169.254.169.254/latest/meta-data/', 'file:///etc/passwd'):
                with self.assertRaises(ValueError):
                    render.safe_download(bad_url, Path(tmp) / 'x.jpg', allowed_mimes=media.PHOTO_MIMES)

    def test_pinned_request_drops_caller_headers_on_cross_host_redirect(self):
        sent_headers = []

        class _FakeResp:
            def __init__(self, status, location=None):
                self.status = status
                self._loc = location

            def getheader(self, name):
                return self._loc if name.lower() == 'location' else None

        class _FakeConn:
            def __init__(self, host, port, timeout=None):
                self.host = host
                self.sock = None

            def request(self, method, path, headers=None):
                sent_headers.append((self.host, dict(headers or {})))

            def getresponse(self):
                if self.host == 'api.pexels.com':
                    return _FakeResp(302, 'https://cdn.other.example/video.mp4')
                return _FakeResp(200)

            def close(self):
                pass

        class _FakeSock:
            def close(self):
                pass

        import http.client
        import socket
        import ssl

        with patch.object(render, '_reachable', return_value=True), \
             patch.object(render, '_public_address', return_value='93.184.216.34'), \
             patch.object(socket, 'create_connection', return_value=_FakeSock()), \
             patch.object(ssl, 'create_default_context') as mock_ssl, \
             patch.object(http.client, 'HTTPConnection', _FakeConn):
            mock_ssl.return_value.wrap_socket.return_value = _FakeSock()
            conn, resp, final_url = render._pinned_request(
                'https://api.pexels.com/videos/search', headers={'Authorization': 'secret-key'}
            )
            conn.close()

        self.assertEqual(final_url, 'https://cdn.other.example/video.mp4')
        self.assertEqual(sent_headers[0][1].get('Authorization'), 'secret-key')
        self.assertNotIn('Authorization', sent_headers[1][1])


class ClipHighlightsTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs ffmpeg and ffprobe')
    def test_ranks_energetic_audio_bursts_and_transcript_hooks(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-hl-') as tmp:
            clip = make_test_video_with_bursts(Path(tmp) / 'demo.mp4', duration=12.0, bursts=((2.0, 5.5), (8.0, 11.0)))
            transcript = [
                {'start': 2.0, 'end': 5.5, 'text': 'Watch how this new workflow runs 10x faster!'},
                {'start': 8.0, 'end': 11.0, 'text': 'Here is another general background note.'},
            ]
            res = media.clip_highlights(clip, count=3, min_duration=2.5, max_duration=6.0, transcript=transcript)
            self.assertTrue(res['has_audio'])
            self.assertGreaterEqual(len(res['highlights']), 2)
            top = res['highlights'][0]
            # The energetic burst with the strong 10x hook should rank #1
            self.assertAlmostEqual(top['start'], 2.0, delta=0.6)
            self.assertAlmostEqual(top['end'], 5.5, delta=0.6)
            self.assertEqual(top['trim'], [top['start'], top['end']])
            # Returned trim drop-in validates cleanly inside a broll scene!
            p, w = model.normalize({'title': 'Cut', 'scenes': [{'type': 'broll', 'clip': str(clip), 'trim': top['trim']}]})
            self.assertEqual(w, [])
            self.assertEqual(p['scenes'][0]['trim'], {'start': top['start'], 'end': top['end']})


class TrendCaptureTests(unittest.TestCase):
    def test_trend_capture_blocks_internal_urls_and_builds_valid_news_card(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-trend-') as tmp:
            with self.assertRaisesRegex(ValueError, 'blocked'):
                media.trend_capture(['http://127.0.0.1/internal'], tmp)
            with self.assertRaisesRegex(ValueError, 'blocked'):
                media.trend_capture('http://169.254.169.254/latest/meta-data/', tmp)
            with self.assertRaisesRegex(ValueError, 'http'):
                media.trend_capture('file:///etc/passwd', tmp)

        self.assertEqual(media.infer_badge('https://github.com/nous/hermes/releases/tag/v2'), 'RELEASE')
        self.assertEqual(media.infer_badge('https://github.com/nous/hermes'), 'GITHUB')
        self.assertEqual(media.infer_badge('https://x.com/user/status/123'), 'THREAD')
        self.assertEqual(media.format_date_short('2026-12-06T10:00:00Z'), 'Dec 6, 2026')
        hl = media.extract_highlight_phrase('New benchmark shows 4.2x faster rendering on local GPUs, with zero cloud uploads.')
        self.assertIn('4.2x', hl)

        scene = media.build_news_card_scene({
            'url': 'https://github.com/rock/ideacut', 'source': 'github.com', 'badge': 'GITHUB',
            'date': 'Dec 6, 2026', 'headline': 'IDEA CUT v2.0',
            'excerpt': 'Full agentic video production engine inside Hermes.',
            'highlight': 'agentic video production engine', 'image': '/tmp/trend.png',
        })
        p, w = model.normalize({'title': 'Trend', 'scenes': [scene]})
        self.assertEqual(w, [])
        self.assertEqual(p['scenes'][0]['type'], 'news_card')
        self.assertEqual(p['scenes'][0]['highlight'], 'agentic video production engine')

    def test_plugin_tool_handlers_wired_for_all_three_phase4_tools(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-p4-tools-') as tmp:
            import plugins.plugin_storage as storage
            storage.plugin_data_dir = lambda name: Path(tmp)
            ctx = Context()
            ideacut.register(ctx)
            # Fetch media tool routes errors cleanly as JSON
            err = json.loads(ctx.tools['ideacut_trend_capture']['handler']({'urls': 'http://127.0.0.1/'}))
            self.assertIn('blocked', err['error'])
            err2 = json.loads(ctx.tools['ideacut_clip_highlights']['handler']({'video_path': str(Path(tmp) / 'nope.mp4')}))
            self.assertIn('not found', err2['error'])


if __name__ == '__main__':
    unittest.main()
