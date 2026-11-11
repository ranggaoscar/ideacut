import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests._pkg import load

DATA = Path(tempfile.mkdtemp(prefix='ideacut-security-test-'))
ideacut = load(DATA)
from ideacut import render, store  # noqa: E402


def dns(*addresses):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 0)) for ip in addresses]


class CaptureBoundaryTests(unittest.TestCase):
    @patch('socket.getaddrinfo')
    def test_public_address_rejects_private_and_mixed_dns(self, lookup):
        lookup.return_value = dns('127.0.0.1')
        with self.assertRaisesRegex(RuntimeError, 'private|loopback|reserved'):
            render._public_address('localhost', 443)
        lookup.return_value = dns('93.184.216.34', '10.0.0.1')
        with self.assertRaisesRegex(RuntimeError, 'private|loopback|reserved'):
            render._public_address('public.example', 443)

    @patch('socket.getaddrinfo', side_effect=socket.gaierror('no DNS'))
    def test_public_address_fails_closed_on_dns_failure(self, _lookup):
        with self.assertRaisesRegex(RuntimeError, 'cannot be resolved'):
            render._public_address('unknown.invalid', 443)

    @patch('socket.getaddrinfo')
    def test_public_address_returns_the_address_it_validated(self, lookup):
        lookup.return_value = dns('93.184.216.34')
        self.assertEqual(render._public_address('example.com', 443), '93.184.216.34')
        lookup.return_value = dns('2606:2800:220:1:248:1893:25c8:1946')
        self.assertEqual(render._public_address('example.com', 443), '2606:2800:220:1:248:1893:25c8:1946')

    def test_reachable_blocks_internal_literals_and_defers_names_to_the_proxy(self):
        for url in ('http://127.0.0.1/', 'http://169.254.169.254/',
                    'http://[::1]/', 'http://[fd00:ec2::254]/'):
            self.assertFalse(render._reachable(url), url)
        self.assertTrue(render._reachable('https://93.184.216.34/'))
        # a hostname is not judged here: the capture proxy resolves and pins it at connect time
        self.assertTrue(render._reachable('https://example.com/'))

    def test_proxy_refuses_a_private_destination_at_connect_time(self):
        with render._PinnedProxy() as proxy:
            client = socket.create_connection(('127.0.0.1', proxy.port), timeout=5)
            try:
                client.sendall(b'CONNECT 127.0.0.1:9 HTTP/1.1\r\nHost: 127.0.0.1:9\r\n\r\n')
                reply = client.recv(256)
            finally:
                client.close()
        self.assertIn(b'502', reply)
        self.assertNotIn(b'200', reply)


class StoreConcurrencyTests(unittest.TestCase):
    def test_atomic_writes_use_unique_staging_files(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-store-test-') as root:
            target = Path(root) / 'record.json'
            store._write(target, {'first': 1})
            store._write(target, {'second': 2})
            self.assertEqual(target.read_text(encoding='utf-8'), '{\n "second": 2\n}')
            self.assertEqual(list(Path(root).iterdir()), [target])

    def test_asset_path_rejects_traversal(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-store-test-') as root:
            db = store.Store(root)
            folder = db.projects / 'valid'
            (folder / 'assets').mkdir(parents=True)
            (folder / 'project.json').write_text('{}', encoding='utf-8')
            with self.assertRaises(KeyError):
                db.asset_path('valid', '../outside')

    def test_rejects_excessive_image_dimensions_before_decode(self):
        class Image:
            width = store.MAX_PIXELS + 1
            height = 1
            mode = 'RGB'
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def load(self): raise AssertionError('must reject before decoding')
        with tempfile.TemporaryDirectory(prefix='ideacut-store-test-') as root:
            db = store.Store(root)
            source = Path(root) / 'large.png'
            source.write_bytes(b'not decoded')
            with patch('PIL.Image.open', return_value=Image()):
                with self.assertRaisesRegex(ideacut.model.StoryboardError, 'dimensions'):
                    db._import(db.projects, source, {})


class ExportSafetyTests(unittest.TestCase):
    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory(prefix='ideacut-export-test-') as root:
            target = Path(root) / 'already.mp4'
            target.write_bytes(b'preserve')
            with self.assertRaises(FileExistsError):
                render.export({}, root, target)
            self.assertEqual(target.read_bytes(), b'preserve')

    @patch.object(render, 'ffmpeg_path', return_value='ffmpeg')
    @patch.object(render.subprocess, 'Popen')
    @patch.object(render, 'chromium', side_effect=RuntimeError('browser unavailable'))
    def test_failed_render_cleans_private_staging_not_output(self, _browser, popen, _ffmpeg):
        class Encoder:
            stdin = __import__('io').BytesIO()
            def poll(self): return None
            def kill(self): pass
            def wait(self, *args, **kwargs): return 0
        popen.return_value = Encoder()
        with tempfile.TemporaryDirectory(prefix='ideacut-export-test-') as root:
            target = Path(root) / 'result.mp4'
            with self.assertRaisesRegex(RuntimeError, 'browser unavailable'):
                render.export({'ratio': '16:9', 'scenes': [{'duration': 1.5}]}, root, target)
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(root).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
