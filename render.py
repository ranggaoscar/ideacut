"""Frames and video. The player runs in a headless Chromium and is asked for one
exact timestamp at a time, so the export is frame-accurate and matches the live
preview. Uses the Chrome or Edge already installed; nothing is downloaded.
"""
import base64
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

FPS = 30
SIZES = {'16:9': (1920, 1080), '9:16': (1080, 1920), '1:1': (1080, 1080), '4:5': (1080, 1350)}
QUALITY = {'720p': 2 / 3, '1080p': 1.0, '4k': 2.0}
PLAYER = Path(__file__).resolve().parent / 'desktop' / 'player.js'
BROWSERS = (
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge',
)


def browser_path():
    override = os.environ.get('IDEACUT_BROWSER')
    for candidate in ((override,) if override else ()) + BROWSERS:
        if candidate and Path(candidate).is_file():
            return candidate
    for name in ('google-chrome', 'chromium', 'chromium-browser', 'msedge', 'chrome'):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError('IDEA CUT needs Google Chrome or Microsoft Edge installed to render video.')


def ffmpeg_path():
    found = shutil.which('ffmpeg')
    if not found:
        raise RuntimeError('IDEA CUT needs FFmpeg on PATH to export video (https://ffmpeg.org/download.html).')
    return found


@contextmanager
def chromium(proxy=None, device_scale=None):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError('IDEA CUT needs the "playwright" Python package (pip install playwright).') from None
    with sync_playwright() as pw:
        options = {} if proxy is None else {'proxy': {'server': f'http://127.0.0.1:{proxy.port}', 'bypass': ''}}
        browser = pw.chromium.launch(executable_path=browser_path(), headless=True, chromium_sandbox=True, **options, args=[
            '--hide-scrollbars', '--force-color-profile=srgb', '--disable-lcd-text', '--font-render-hinting=none',
            '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling']
            + ([f'--force-device-scale-factor={device_scale}'] if device_scale else []))
        try:
            yield browser
        finally:
            browser.close()


def stage_html(project, assets):
    """One self-contained page: player source, storyboard and local image paths."""
    payload = json.dumps({'project': project, 'assets': assets}, ensure_ascii=False).replace('</', '<\\/')
    return ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#000;overflow:hidden}'
            '#root{position:absolute;left:0;top:0}</style></head><body><div id="root"></div>'
            f'<script>{PLAYER.read_text(encoding="utf-8")}</script>'
            f'<script>const data={payload};const root=document.getElementById("root");'
            'window.__errors=[];const player=IdeaCut.mount(root,data.project,{assets:data.assets,fit:false,'
            'onError:(e,i)=>window.__errors.push("scene "+(i+1)+": "+e.message)});'
            'window.__ready=player.ready;window.__seek=t=>{player.seek(t);return player.settle()};</script></body></html>')


def clip_frames(clip, out_dir, start=0.0, end=None, width=None):
    """Decode a clip into numbered JPEGs (000001.jpg = frame 0) so the stage can show exact frames."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    first = max(0, int(math.floor(start * FPS)))
    command = [ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-y']
    if first:
        command += ['-ss', f'{first / FPS:.4f}']
    command += ['-i', str(clip)]
    if end is not None:
        command += ['-t', f'{max(0.1, end - first / FPS + 0.1):.4f}']
    vf = 'fps=30' + (f',scale={width}:-2:flags=lanczos' if width else '')
    command += ['-vf', vf, '-q:v', '2', '-start_number', str(first + 1), str(out_dir / '%06d.jpg')]
    subprocess.run(command, check=True, timeout=600, capture_output=True)
    frames = sorted(out_dir.glob('*.jpg'))
    if not frames:
        raise RuntimeError(f'{Path(clip).name}: no frames could be decoded')
    return {'base': out_dir.as_uri() + '/', 'count': int(frames[-1].stem)}


def stage_clips(project, assets_dir, workdir):
    """Frame sequences for every clip used by screen, broll, or split scenes."""
    from . import model
    spans = {}
    meta = project.get('assets', {})

    def add_span(name, holder, scene_dur):
        if not name or not (Path(assets_dir) / name).is_file():
            return
        start, end = model.clip_span(holder, meta.get(name))
        end = min(end, start + scene_dur * holder.get('speed', 1.0) + 0.2)
        a, b = spans.get(name, (start, end))
        spans[name] = (min(a, start), max(b, end))

    for scene in project['scenes']:
        stype = scene['type']
        if stype in ('screen', 'broll') and scene.get('clip'):
            add_span(scene.get('clip'), scene, scene['duration'])
        elif stype == 'split':
            for side in ('left', 'right'):
                panel = scene.get(side)
                if isinstance(panel, dict) and panel.get('clip'):
                    add_span(panel.get('clip'), panel, scene['duration'])
    return {name: clip_frames(Path(assets_dir) / name, Path(workdir) / ('clip-' + str(i)), a, b)
            for i, (name, (a, b)) in enumerate(spans.items())}


@contextmanager
def stage(browser, project, assets_dir, scale=1.0):
    """A page showing the project at its native canvas size, ready for seek()."""
    width, height = SIZES[project['ratio']]
    assets_dir = Path(assets_dir).resolve()
    meta = project.get('assets', {})
    assets = {name: (assets_dir / name).as_uri() for name in meta
              if (assets_dir / name).is_file() and meta[name].get('kind') != 'clip'}
    workdir = Path(tempfile.mkdtemp(prefix='ideacut-stage-'))
    context = browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=scale)
    try:
        assets.update(stage_clips(project, assets_dir, workdir))
        page_file = workdir / 'stage.html'
        page_file.write_text(stage_html(project, assets), encoding='utf-8')
        allowed = (page_file.as_uri(), assets_dir.as_uri() + '/', workdir.as_uri() + '/')

        def guard(route):
            # The stage only ever needs its own file and the project's images.
            url = route.request.url
            if url.startswith('data:') or any(url.startswith(prefix) for prefix in allowed):
                route.continue_()
            else:
                route.abort()
        context.route('**/*', guard)
        page = context.new_page()
        page.set_default_timeout(30000)
        page.goto(page_file.as_uri(), wait_until='load')
        page.evaluate('() => window.__ready')
        yield page
    finally:
        context.close()
        shutil.rmtree(workdir, ignore_errors=True)


def _shot(client, kind='png', quality=None):
    params = {'format': kind, 'optimizeForSpeed': True, 'captureBeyondViewport': False}
    if quality:
        params['quality'] = quality
    return base64.b64decode(client.send('Page.captureScreenshot', params)['data'])


def stills(project, assets_dir, times, out_dir, scale=0.5):
    """PNG frames at the given times. Returns the written paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    total = sum(s['duration'] for s in project['scenes'])
    paths = []
    with chromium() as browser, stage(browser, project, assets_dir, scale) as page:
        client = page.context.new_cdp_session(page)
        for i, t in enumerate(times):
            page.evaluate('t => window.__seek(t)', max(0.0, min(float(t), total - 0.001)))
            path = out_dir / f'frame-{i + 1:02d}.png'
            path.write_bytes(_shot(client))
            paths.append(path)
        errors = page.evaluate('() => window.__errors')
    return paths, errors


def contact_sheet(project, assets_dir, out_path, times=None):
    """One image with a frame per scene, so the storyboard can be judged at a glance."""
    from PIL import Image, ImageDraw
    if times is None:
        times, t = [], 0.0
        for scene in project['scenes']:
            times.append(t + min(scene['duration'] * 0.62, max(0.0, scene['duration'] - 0.7)))
            t += scene['duration']
    work = Path(tempfile.mkdtemp(prefix='ideacut-sheet-'))
    try:
        paths, errors = stills(project, assets_dir, times, work, scale=0.5)
        frames = [Image.open(p).convert('RGB') for p in paths]
        fw, fh = frames[0].size
        cols = 1 if len(frames) == 1 else 2 if fw >= fh and len(frames) <= 8 else 3 if fw >= fh else 4
        tw = 1800 // cols
        th = round(tw * fh / fw)
        rows = math.ceil(len(frames) / cols)
        gap, label = 12, 30
        sheet = Image.new('RGB', (cols * tw + (cols + 1) * gap, rows * (th + label + gap) + gap), '#101114')
        draw = ImageDraw.Draw(sheet)
        for i, frame in enumerate(frames):
            x = gap + (i % cols) * (tw + gap)
            y = gap + (i // cols) * (th + label + gap)
            sheet.paste(frame.resize((tw, th), Image.Resampling.LANCZOS), (x, y + label))
            draw.text((x + 2, y + 6), f'{i + 1}  ·  {times[i]:.1f}s', fill='#c9ccd6')
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out_path, 'PNG')
        return {'path': str(out_path), 'frames': len(frames), 'errors': errors}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def export(project, assets_dir, out_path, quality='1080p', audio=None, progress=lambda done, total: None):
    """Render every frame and encode an H.264 MP4. Returns facts about the file."""
    if quality not in QUALITY:
        raise ValueError('quality must be 720p, 1080p or 4k')
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        raise FileExistsError(f'Export already exists: {out_path}')
    # Encode into an exclusive sibling path. FFmpeg must never overwrite an
    # existing export, and a failed render must not unlink somebody else's file.
    staging = out_path.with_name(f'.{out_path.stem}-{uuid.uuid4().hex}.tmp{out_path.suffix}')
    width, height = SIZES[project['ratio']]
    scale = QUALITY[quality]
    out_w, out_h = (round(width * scale / 2) * 2, round(height * scale / 2) * 2)
    total = sum(s['duration'] for s in project['scenes'])
    frames = max(1, math.ceil(total * FPS - 1e-6))
    capture_scale = 2.0 if quality == '4k' else 1.0
    command = [ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-n', '-f', 'image2pipe', '-framerate', str(FPS),
               '-c:v', 'mjpeg', '-i', 'pipe:0']
    if audio:
        command += ['-i', str(audio)]
    command += ['-vf', f'scale={out_w}:{out_h}:flags=lanczos:in_range=pc:out_range=tv,format=yuv420p', '-color_range', 'tv', '-c:v', 'libx264', '-preset', 'medium',
                '-crf', '18', '-r', str(FPS), '-movflags', '+faststart']
    if audio:
        command += ['-c:a', 'aac', '-b:a', '192k', '-shortest']
    command += ['-t', f'{frames / FPS:.3f}']  # the file can never outgrow the storyboard
    command.append(str(staging))
    log = tempfile.TemporaryFile()
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
    deadline = time.monotonic() + 600
    watchdog = threading.Timer(600, encoder.kill)
    watchdog.daemon = True
    watchdog.start()
    try:
        with chromium() as browser, stage(browser, project, assets_dir, capture_scale) as page:
            client = page.context.new_cdp_session(page)
            for i in range(frames):
                if time.monotonic() >= deadline:
                    raise TimeoutError('Video rendering exceeded the 10-minute limit')
                page.evaluate('t => window.__seek(t)', i / FPS)
                encoder.stdin.write(_shot(client, 'jpeg', 96))
                if encoder.poll() is not None:
                    raise RuntimeError('FFmpeg stopped while receiving frames')
                if staging.exists() and staging.stat().st_size > 2 * 1024 * 1024 * 1024:
                    raise RuntimeError('FFmpeg output exceeded the 2 GB limit')
                if i % 10 == 0:
                    progress(i, frames)
            errors = page.evaluate('() => window.__errors')
        encoder.stdin.close()
        status = encoder.wait(timeout=600)
        if status:
            log.seek(0)
            raise RuntimeError('FFmpeg failed: ' + log.read(4000).decode(errors='replace'))
        if staging.stat().st_size > 2 * 1024 * 1024 * 1024:
            raise RuntimeError('FFmpeg output exceeded the 2 GB limit')
        # Hard-link creation is atomic and fails if a concurrent writer won.
        os.link(staging, out_path)
    except BaseException:
        if encoder.poll() is None:
            encoder.kill()
        encoder.wait()
        staging.unlink(missing_ok=True)
        raise
    finally:
        watchdog.cancel()
        try:
            encoder.stdin.close()
        except OSError:
            pass
        log.close()
        staging.unlink(missing_ok=True)
    progress(frames, frames)
    return {'path': str(out_path), 'width': out_w, 'height': out_h, 'fps': FPS, 'frames': frames,
            'duration': round(frames / FPS, 2), 'bytes': out_path.stat().st_size, 'audio': bool(audio), 'errors': errors}


CAPTURE_JS = r"""
() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 24 && r.height > 12 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.1 }
  const text = el => (el.innerText || el.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim().slice(0, 90)
  const H = Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0)
  const W = document.documentElement.clientWidth
  const box = el => { const r = el.getBoundingClientRect(); return { x: +(r.left / W).toFixed(4), y: +((r.top + scrollY) / H).toFixed(4), w: +(r.width / W).toFixed(4), h: +(r.height / H).toFixed(4) } }
  const pick = (sel, kind, max) => Array.from(document.querySelectorAll(sel)).filter(vis).map(el => ({ kind, text: text(el), box: box(el) })).filter(e => e.text && e.box.x >= 0 && e.box.x + e.box.w <= 1.001).slice(0, max)
  const meta = n => (document.querySelector(`meta[name="${n}"],meta[property="${n}"]`) || {}).content || ''
  const colors = {}
  for (const el of Array.from(document.querySelectorAll('a,button,[class*=btn],[class*=button]')).filter(vis).slice(0, 60)) {
    const c = getComputedStyle(el).backgroundColor
    const m = /rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?/.exec(c)
    if (!m || (m[4] !== undefined && +m[4] < 0.5)) continue
    const [r, g, b] = [+m[1], +m[2], +m[3]]
    if (Math.max(r, g, b) - Math.min(r, g, b) < 40) continue
    const hex = '#' + [r, g, b].map(v => v.toString(16).padStart(2, '0')).join('')
    colors[hex] = (colors[hex] || 0) + 1
  }
  return {
    title: document.title, description: meta('description') || meta('og:description'), theme_color: meta('theme-color'),
    page_height: H, viewport_width: W,
    background: getComputedStyle(document.body).backgroundColor,
    accent_candidates: Object.entries(colors).sort((a, b) => b[1] - a[1]).slice(0, 3).map(e => e[0]),
    headings: pick('h1,h2,h3', 'heading', 16), buttons: pick('button,a[class*=btn],a[class*=button],[role=button],input[type=submit]', 'button', 14),
    links: Array.from(document.querySelectorAll('nav a[href],header a[href]')).filter(vis).map(a => ({ text: text(a), href: a.href })).filter(l => l.text).slice(0, 16)
  }
}
"""


MAX_PROXY_CONNECTIONS = 64
PROXY_TIMEOUT = 25


def _addresses(host, port):
    import ipaddress
    import socket
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return []
    out = []
    for info in infos:
        try:
            ip = ipaddress.ip_address(str(info[4][0]).split('%')[0])
        except (ValueError, IndexError):
            continue
        ip = getattr(ip, 'ipv4_mapped', None) or ip
        if ip not in out:
            out.append(ip)
    return out


def _public_address(host, port):
    """Resolve now, insist every answer is public, and return the address to dial.

    Because the returned address is the one this connection uses, a later DNS
    answer cannot swap a validated name for an internal one: there is no
    check-then-resolve window for a rebinding attack to use.
    """
    addresses = _addresses(host, port)
    if not addresses:
        raise RuntimeError(f'{host}: that site cannot be resolved')
    for ip in addresses:
        if not ip.is_global:
            raise RuntimeError(f'{host}: points at a private, loopback or reserved address')
    return str(addresses[0])


class _PinnedProxy:
    """Local HTTP proxy that validates and pins every connection the browser makes.

    Chromium is pointed at this proxy. For each request (including redirects,
    subresources and WebSocket upgrades) the proxy resolves the hostname itself,
    refuses private/loopback/link-local/metadata answers and connects to the exact
    address it just validated. It listens on loopback only and lives as long as
    one capture.
    """

    def __init__(self):
        self.server = None
        self.port = 0
        self._stop = threading.Event()
        self._workers = []
        self._sockets = []

    def __enter__(self):
        import socket
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(('127.0.0.1', 0))
        self.server.listen(64)
        self.server.settimeout(0.5)
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._accept, name='ideacut-capture-proxy', daemon=True).start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        for sock in [self.server] + list(self._sockets):
            try:
                sock.close()
            except OSError:
                pass
        return False

    def _accept(self):
        import socket
        while not self._stop.is_set():
            try:
                conn, _ = self.server.accept()
            except (OSError, socket.timeout):
                continue
            self._workers = [w for w in self._workers if w.is_alive()]
            if len(self._workers) >= MAX_PROXY_CONNECTIONS:
                conn.close()
                continue
            worker = threading.Thread(target=self._serve, args=(conn,), daemon=True)
            self._workers.append(worker)
            worker.start()

    def _serve(self, client):
        import socket
        from urllib.parse import urlsplit
        self._sockets.append(client)
        upstream = None
        try:
            client.settimeout(PROXY_TIMEOUT)
            head = b''
            while b"\r\n\r\n" not in head:
                chunk = client.recv(4096)
                if not chunk:
                    return
                head += chunk
                if len(head) > 32 * 1024:
                    return
            line, _, rest = head.partition(b"\r\n")
            parts = line.decode('latin-1').split()
            if len(parts) < 2:
                return
            method, target = parts[0].upper(), parts[1]
            if method == 'CONNECT':
                host, _, port = target.rpartition(':')
                host = host.strip('[]')
                port = int(port or 443)
                upstream = socket.create_connection((_public_address(host, port), port), timeout=PROXY_TIMEOUT)
                client.sendall(b'HTTP/1.1 200 Connection established\r\n\r\n')
                self._sockets.append(upstream)
                self._pump(client, upstream)
                return
            parsed = urlsplit(target)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname:
                client.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n')
                return
            port = parsed.port or (443 if parsed.scheme == 'https' else 80)
            upstream = socket.create_connection((_public_address(parsed.hostname, port), port), timeout=PROXY_TIMEOUT)
            path = (parsed.path or '/') + (('?' + parsed.query) if parsed.query else '')
            upstream.sendall(('{0} {1} HTTP/1.1\r\n'.format(method, path)).encode('latin-1') + rest)
            self._sockets.append(upstream)
            self._pump(client, upstream)
        except Exception:
            try:
                client.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n')
            except OSError:
                pass
        finally:
            for sock in (client, upstream):
                try:
                    if sock is not None:
                        sock.close()
                except OSError:
                    pass

    @staticmethod
    def _pump(client, upstream):
        import select
        peers = [client, upstream]
        while True:
            try:
                readable, _, errored = select.select(peers, [], peers, 5)
            except OSError:
                return
            if errored:
                return
            if not readable:
                continue  # idle keep-alive connection
            for sock in readable:
                try:
                    data = sock.recv(65536)
                except OSError:
                    return
                if not data:
                    return
                try:
                    (upstream if sock is client else client).sendall(data)
                except OSError:
                    return


def _reachable(url):
    """Cheap pre-check: IP literals must be global. Hostnames are pinned by the proxy."""
    import ipaddress
    from urllib.parse import urlparse
    parsed = urlparse(url)
    if parsed.scheme in ('data', 'blob', 'about'):
        return True
    host = (parsed.hostname or '').rstrip('.').lower()
    if parsed.scheme not in ('http', 'https') or not host:
        return False
    if host == 'localhost' or host.endswith('.localhost'):
        return False
    try:
        ip = ipaddress.ip_address(host.split('%')[0])
    except ValueError:
        return True  # a name is allowed here; the capture proxy validates and pins it
    ip = getattr(ip, 'ipv4_mapped', None) or ip
    return ip.is_global


def _pinned_request(url, headers=None, timeout=30, max_redirects=5):
    """Open an HTTP(S) connection pinned to a validated public IP; follows safe redirects only."""
    import http.client
    import socket
    import ssl
    from urllib.parse import urljoin, urlsplit

    current = str(url)
    req_headers = {'User-Agent': 'IDEA-CUT/2.0 (Hermes Plugin)'}
    if headers:
        req_headers.update(headers)

    for _ in range(max_redirects + 1):
        parsed = urlsplit(current)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            raise ValueError('url must start with http:// or https://')
        if not _reachable(current):
            raise ValueError('that address is blocked: localhost, private networks and cloud-metadata addresses are not allowed')
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        ip = _public_address(host, port)
        path = (parsed.path or '/') + (('?' + parsed.query) if parsed.query else '')
        host_header = host if (parsed.port is None or parsed.port in (80, 443)) else f'{host}:{parsed.port}'

        raw_sock = socket.create_connection((ip, port), timeout=timeout)
        try:
            if parsed.scheme == 'https':
                ctx = ssl.create_default_context()
                sock = ctx.wrap_socket(raw_sock, server_hostname=host)
            else:
                sock = raw_sock
        except BaseException:
            raw_sock.close()
            raise

        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        conn.sock = sock
        try:
            send_headers = {**req_headers, 'Host': host_header}
            conn.request('GET', path, headers=send_headers)
            resp = conn.getresponse()
        except BaseException:
            conn.close()
            raise

        if resp.status in (301, 302, 303, 307, 308):
            location = resp.getheader('Location')
            conn.close()
            if not location:
                raise RuntimeError(f'Redirect without Location header (HTTP {resp.status})')
            next_url = urljoin(current, location)
            next_parsed = urlsplit(next_url)
            next_port = next_parsed.port or (443 if next_parsed.scheme == 'https' else 80)
            if (
                (next_parsed.hostname or '').lower() != (host or '').lower()
                or next_port != port
                or next_parsed.scheme != parsed.scheme
            ):
                # Drop caller-supplied headers (e.g. Authorization) when crossing origin boundaries.
                req_headers = {'User-Agent': 'IDEA-CUT/2.0 (Hermes Plugin)'}
            current = next_url
            continue
        return conn, resp, current

    raise RuntimeError('Too many redirects')


def safe_fetch_json(url, headers=None, timeout=25, max_bytes=4 * 1024 * 1024):
    """Fetch JSON over an SSRF-safe, DNS-pinned connection with a strict size limit."""
    conn, resp, final_url = _pinned_request(url, headers=headers, timeout=timeout)
    try:
        if resp.status < 200 or resp.status >= 300:
            raise RuntimeError(f'HTTP {resp.status} from {final_url}')
        chunks, total = [], 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise RuntimeError(f'Response exceeded {max_bytes} byte limit')
            chunks.append(chunk)
        return json.loads(b''.join(chunks).decode('utf-8'))
    finally:
        conn.close()


def safe_download(url, dest_path, allowed_mimes=(), max_bytes=64 * 1024 * 1024, headers=None, timeout=60):
    """Download a remote file over an SSRF-safe, DNS-pinned connection with MIME and size checks."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    conn, resp, final_url = _pinned_request(url, headers=headers, timeout=timeout)
    staging = dest_path.with_name(f'.dl-{uuid.uuid4().hex[:10]}.tmp')
    try:
        if resp.status < 200 or resp.status >= 300:
            raise RuntimeError(f'HTTP {resp.status} downloading {final_url}')
        ctype = (resp.getheader('Content-Type') or '').split(';', 1)[0].strip().lower()
        if allowed_mimes:
            ok = any(ctype == m or (m.endswith('/*') and ctype.startswith(m[:-1])) for m in allowed_mimes)
            if not ok:
                raise ValueError(f'Disallowed Content-Type {ctype!r} from {final_url}')
        clen = resp.getheader('Content-Length')
        if clen and clen.isdigit() and int(clen) > max_bytes:
            raise ValueError(f'File size {int(clen)} exceeds limit of {max_bytes} bytes')
        written = 0
        with open(staging, 'wb') as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise ValueError(f'Download exceeded limit of {max_bytes} bytes')
                out.write(chunk)
        if written == 0:
            raise RuntimeError('Downloaded file is empty')
        os.replace(staging, dest_path)
        return {'path': str(dest_path), 'bytes': written, 'content_type': ctype, 'url': final_url}
    except BaseException:
        staging.unlink(missing_ok=True)
        raise
    finally:
        conn.close()


def capture(url, out_dir, name='capture', full_page=True, mobile=False, wait=1.2, actions=None):
    """Open a web page like a visitor, screenshot it, and describe what is on it.

    Element boxes are fractions of the full-page image, ready to be used as a
    showcase scene's focus/cursor target.
    """
    from urllib.parse import urlparse
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        raise ValueError('url must start with http:// or https://')
    if not _reachable(url):
        raise ValueError('that address cannot be captured: localhost, private networks and cloud-metadata addresses are blocked')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    viewport = {'width': 412, 'height': 892} if mobile else {'width': 1440, 'height': 900}
    # Every browser connection goes through a local, validating, pinning proxy.
    with _PinnedProxy() as proxy, chromium(proxy=proxy) as browser:
        context = browser.new_context(viewport=viewport, device_scale_factor=2 if mobile else 1.5, is_mobile=mobile,
                                      has_touch=mobile, reduced_motion='reduce', accept_downloads=False, service_workers='block')
        try:
            def guard(route):
                # Belt and braces: the proxy already pinned every connection; here we
                # also refuse non-web schemes and literal internal addresses.
                route.continue_() if _reachable(route.request.url) else route.abort()
            context.route('**/*', guard)
            # WebSockets do not pass through ordinary request routing.
            context.route_web_socket('**/*', lambda ws: ws.close())
            page = context.new_page()
            page.set_default_timeout(25000)
            page.goto(url, wait_until='domcontentloaded')
            try:
                page.wait_for_load_state('networkidle', timeout=8000)
            except Exception:
                pass
            # Some hosts show a short automatic browser check first. Give it time to
            # pass by itself; never try to defeat it.
            check = re.compile(r'checking your browser|just a moment|verify you are human|attention required|access denied', re.I)
            for _ in range(12):
                if not check.search(page.title() or ''):
                    break
                page.wait_for_timeout(1000)
            if check.search(page.title() or ''):
                raise RuntimeError('This site shows a bot check to automated browsers, so it cannot be captured automatically. '
                                   'Ask the user for screenshots (any image path works as a scene image).')
            done = []
            for action in (actions or [])[:8]:
                if not isinstance(action, dict):
                    continue
                if action.get('click'):
                    page.get_by_text(str(action['click']), exact=False).first.click(timeout=8000)
                    done.append('click ' + str(action['click']))
                elif action.get('scroll') is not None:
                    page.mouse.wheel(0, float(action['scroll']))
                    done.append('scroll')
                page.wait_for_timeout(700)
            # let lazy sections render before the full-page shot
            height = page.evaluate('() => document.documentElement.scrollHeight')
            if full_page:
                for y in range(0, min(height, 16000), 700):
                    page.evaluate('y => window.scrollTo(0, y)', y)
                    page.wait_for_timeout(90)
                page.evaluate('() => window.scrollTo(0, 0)')
            page.wait_for_timeout(int(max(0.0, min(float(wait), 8.0)) * 1000))
            info = page.evaluate(CAPTURE_JS)
            base = out_dir / name
            fold = base.with_name(base.name + '-top.png')
            page.screenshot(path=str(fold), full_page=False)
            result = {'url': page.url, 'top': str(fold), 'actions': done, **info}
            if full_page:
                full = base.with_name(base.name + '-full.png')
                page.screenshot(path=str(full), full_page=True)
                result['full'] = str(full)
            return result
        finally:
            context.close()
