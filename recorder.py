"""Smart screen recording: Hermes drives a real browser and films it.

The agent writes a short script (open, scroll, click, type, go back ...). This
module plays it in headless Chrome at a human pace and records two things:

* the pixels, from Chrome's own compositor (CDP screencast, ~60 fps, HiDPI),
  resampled to a constant 30 fps H.264 clip;
* an interaction log: where the pointer was, what was clicked and when, every
  scroll and every page change.

The raw clip has no cursor and no camera. The player turns the log into the
premium part at render time: a smooth synthetic pointer, click ripples and a
camera that pushes in on each interaction and pulls back for scrolls. Keeping
the two apart means the camera can be re-directed in the editor without
recording again.

Waiting for a page to load is real time in the browser but not in the film:
those spans are squeezed so navigation feels instant.
"""
import base64
import json
import math
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import render

FPS = 30
MAX_STEPS = 40
MAX_PRE_STEPS = 20
MAX_SECONDS = 120
MAX_STORAGE_STATE_BYTES = 10 * 1024 * 1024
DESKTOP = {'width': 1440, 'height': 900, 'scale': 1.5}
MOBILE = {'width': 390, 'height': 844, 'scale': 3}

DOM_OBSERVER_JS = r"""
() => {
  if (window.__icObsInstalled) return
  window.__icObsInstalled = true
  window.__icDomTicks = []
  let last = 0
  const obs = new MutationObserver(() => {
    const now = Date.now() / 1000
    if (now - last >= 0.2 && window.__icDomTicks.length < 2000) {
      last = now
      window.__icDomTicks.push(now)
    }
  })
  if (document.documentElement) {
    obs.observe(document.documentElement, { childList: true, subtree: true, attributes: true, characterData: true })
  }
}
"""

# Same easing as the player's E.inOut, so the hover a site shows matches the pointer we draw.
_ease = lambda p: 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2

SMOOTH_SCROLL_JS = r"""
([to, ms]) => new Promise(done => {
  const el = document.scrollingElement || document.documentElement
  const from = el.scrollTop, max = el.scrollHeight - innerHeight
  const target = Math.max(0, Math.min(max, to))
  if (Math.abs(target - from) < 2) return done([from, from])
  const t0 = performance.now()
  const ease = p => p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2
  const html = document.documentElement, prev = html.style.scrollBehavior
  html.style.scrollBehavior = 'auto'
  const step = now => {
    const p = Math.min(1, (now - t0) / ms)
    el.scrollTop = from + (target - from) * ease(p)
    if (p < 1) requestAnimationFrame(step)
    else { html.style.scrollBehavior = prev; done([from, el.scrollTop]) }
  }
  requestAnimationFrame(step)
})
"""


class RecordError(RuntimeError):
    """A step could not be performed; the message says which and why."""


class _Film:
    """Collects screencast frames on disk with their capture time."""

    def __init__(self, page, workdir, width, height, scale):
        self.page = page
        self.dir = Path(workdir)
        self.frames = []          # (wall seconds, path)
        self.client = page.context.new_cdp_session(page)
        self.size = (round(width * scale), round(height * scale))
        self.client.on('Page.screencastFrame', self._frame)

    def _frame(self, event):
        try:
            self.client.send('Page.screencastFrameAck', {'sessionId': event['sessionId']})
        except Exception:
            return
        ts = float(event.get('metadata', {}).get('timestamp') or time.time())
        # ~60 fps arrives; keep at most ~50 so a long take stays small on disk
        if self.frames and ts - self.frames[-1][0] < 0.02:
            return
        path = self.dir / f'{len(self.frames):06d}.jpg'
        path.write_bytes(base64.b64decode(event['data']))
        self.frames.append((ts, path))

    def start(self):
        self.client.send('Page.startScreencast', {'format': 'jpeg', 'quality': 92, 'everyNthFrame': 1,
                                                  'maxWidth': self.size[0], 'maxHeight': self.size[1]})

    def stop(self):
        try:
            self.client.send('Page.stopScreencast')
        except Exception:
            pass


class _Director:
    """Plays a script in the page at a human pace and writes down what it did."""

    def __init__(self, page, viewport, mobile):
        self.page = page
        self.vw, self.vh = viewport['width'], viewport['height']
        self.mobile = mobile
        self.x, self.y = self.vw * 0.72, self.vh * 0.82   # pointer rests low-right before the first move
        self.cursor = []      # [wall, x, y]
        self.events = []      # dicts with wall-clock times
        self.idle = []        # (start, end) wall spans that the film squeezes
        self.navigated = False
        page.on('framenavigated', lambda frame: frame == page.main_frame and setattr(self, 'navigated', True))

    # ---- helpers
    def wait(self, seconds):
        # never time.sleep: Playwright delivers screencast frames while it waits
        self.page.wait_for_timeout(int(max(0.0, seconds) * 1000))

    def mark(self, kind, **data):
        event = {'type': kind, 't': time.time(), **data}
        self.events.append(event)
        return event

    def locate(self, spec):
        text = str(spec).strip()
        if not text:
            raise RecordError('empty target')
        page = self.page
        candidates = []
        if re.match(r'^([#.\[]|(a|button|input|nav|header|footer|section|form|textarea|select|li|div|span|img)([#.\[:> ]|$))', text):
            candidates.append(page.locator(text))
        candidates += [page.get_by_role('link', name=text), page.get_by_role('button', name=text),
                       page.get_by_placeholder(text), page.get_by_label(text), page.get_by_text(text)]
        for locator in candidates:
            try:
                count = min(locator.count(), 10)
            except Exception:
                continue
            for i in range(count):
                node = locator.nth(i)
                try:
                    if node.is_visible() and (node.bounding_box() or {}).get('width', 0) > 2:
                        return node
                except Exception:
                    continue
        raise RecordError(f'could not find "{text}" on {page.url}')

    def scroll_y(self):
        return self.page.evaluate('() => (document.scrollingElement || document.documentElement).scrollTop')

    def scroll_to(self, target, seconds=None):
        start = self.scroll_y()
        distance = abs(target - start)
        if distance < 4:
            return
        seconds = seconds or min(3.4, max(1.0, 0.75 + distance / 1500))
        t0 = time.time()
        try:
            before, after = self.page.evaluate(SMOOTH_SCROLL_JS, [target, int(seconds * 1000)])
        except Exception:
            before = after = start
        if abs(after - before) < 2 and target >= 0:
            # pages that scroll an inner container instead of the document: use the wheel
            steps = max(8, int(seconds * 30))
            for i in range(steps):
                delta = (target - start) * (_ease((i + 1) / steps) - _ease(i / steps))
                self.page.mouse.wheel(0, delta)
                self.wait(seconds / steps)
            after = start + (target - start)
        self.events.append({'type': 'scroll', 't': t0, 't1': time.time(), 'from': round(before), 'to': round(after)})
        self.wait(0.25)

    def move(self, x, y, seconds=None):
        """Glide the pointer along a gentle arc, moving the real mouse so hovers fire in sync."""
        x0, y0 = self.x, self.y
        distance = math.hypot(x - x0, y - y0)
        if distance < 2:
            return
        seconds = seconds or min(1.0, max(0.42, 0.3 + distance / 1900))
        steps = max(6, int(seconds * 40))
        bend = min(0.12, 40 / max(distance, 1)) * distance  # arcs a little, like a wrist
        nx, ny = -(y - y0) / distance, (x - x0) / distance
        t0 = time.time()
        for i in range(1, steps + 1):
            p = _ease(i / steps)
            arc = math.sin(p * math.pi) * bend
            px, py = x0 + (x - x0) * p + nx * arc, y0 + (y - y0) * p + ny * arc
            if not self.mobile:
                self.page.mouse.move(px, py)
            self.cursor.append([time.time(), round(px, 1), round(py, 1)])
            remaining = t0 + seconds * i / steps - time.time()
            if remaining > 0.004:
                self.wait(remaining)
        self.x, self.y = x, y

    def bring_into_view(self, node):
        box = node.bounding_box()
        if not box:
            raise RecordError('target has no size on screen')
        if box['y'] < 4 or box['y'] + box['height'] > self.vh * 0.94:
            limit = self.page.evaluate('() => (document.scrollingElement || document.documentElement).scrollHeight') - self.vh
            target = max(0, min(limit, self.scroll_y() + box['y'] + box['height'] / 2 - self.vh * 0.42))
            self.scroll_to(target)
            box = node.bounding_box() or box
        return box

    def settle_navigation(self, since):
        """If the last action changed the page, wait for it and squeeze the wait out of the film."""
        self.wait(0.3)
        if not self.navigated:
            return
        self.navigated = False
        start = time.time()
        for state, limit in (('domcontentloaded', 15000), ('load', 8000), ('networkidle', 2500)):
            try:
                self.page.wait_for_load_state(state, timeout=limit)
            except Exception:
                pass
        self.page.wait_for_timeout(250)
        self.mark('navigate', url=self.page.url, title=(self.page.title() or '')[:120])
        if time.time() - start > 0.5:
            self.idle.append((since + 0.35, time.time() - 0.15))

    # ---- actions
    def act(self, step):
        page = self.page
        label = step.get('label')
        focus = step.get('zoom', True) is not False
        if 'wait' in step:
            self.wait(min(8.0, float(step['wait'] or 0)))
        elif 'goto' in step:
            url = str(step['goto'])
            if not render._reachable(url):
                raise RecordError(f'goto {url}: blocked address')
            since = time.time()
            self.navigated = True
            page.goto(url, wait_until='domcontentloaded')
            self.settle_navigation(since)
        elif 'scroll' in step:
            what = step['scroll']
            current = self.scroll_y()
            height = page.evaluate('() => (document.scrollingElement || document.documentElement).scrollHeight')
            if isinstance(what, (int, float)) and not isinstance(what, bool):
                target = current + float(what)
            elif what in ('down', 'more'):
                target = current + self.vh * 0.8
            elif what == 'up':
                target = current - self.vh * 0.8
            elif what == 'top':
                target = 0
            elif what in ('bottom', 'end'):
                target = height - self.vh
            else:
                node = self.locate(what)
                box = node.bounding_box() or {'y': 0, 'height': 0}
                target = current + box['y'] - self.vh * 0.18
            self.scroll_to(max(0, min(height - self.vh, target)), step.get('duration'))
        elif 'click' in step or 'hover' in step or 'type' in step:
            spec = step.get('click') or step.get('hover') or step.get('into') or step.get('field')
            if spec is None:
                raise RecordError('type needs "into": the field to type in (its label, placeholder or a CSS selector)')
            node = self.locate(spec)
            box = self.bring_into_view(node)
            x = box['x'] + box['width'] / 2
            y = box['y'] + min(box['height'] / 2, 40)
            self.move(x, y)
            box_n = [round(box['x'] / self.vw, 4), round(box['y'] / self.vh, 4), round(box['width'] / self.vw, 4), round(box['height'] / self.vh, 4)]
            if 'hover' in step and 'click' not in step:
                self.mark('hover', x=round(x / self.vw, 4), y=round(y / self.vh, 4), box=box_n, focus=focus, label=label)
                self.wait(float(step.get('hold', 0.9)))
                return
            # a link that would open a new tab plays in this one, so the film can follow it
            try:
                node.evaluate("n => { const a = n.closest('a'); if (a) a.removeAttribute('target') }")
            except Exception:
                pass
            self.wait(0.12)
            since = time.time()
            self.mark('click', x=round(x / self.vw, 4), y=round(y / self.vh, 4), box=box_n, focus=focus, label=label)
            if self.mobile:
                page.touchscreen.tap(x, y)
            else:
                page.mouse.down()
                self.wait(0.07)
                page.mouse.up()
            if 'type' in step:
                text = str(step['type'])[:200]
                is_secret = bool(step.get('secret'))
                self.wait(0.25)
                t0 = time.time()
                page.keyboard.type(text, delay=65)
                ev = {'type': 'type', 't': t0, 't1': time.time(), 'x': round(x / self.vw, 4), 'y': round(y / self.vh, 4),
                      'box': box_n, 'focus': focus}
                if not is_secret:
                    ev['text'] = text
                self.events.append(ev)
                if step.get('submit'):
                    since = time.time()
                    page.keyboard.press('Enter')
            self.settle_navigation(since)
            self.wait(float(step.get('hold', 0.7)))
        elif 'press' in step:
            since = time.time()
            page.keyboard.press(str(step['press'])[:40])
            self.mark('key', key=str(step['press'])[:40])
            self.settle_navigation(since)
            self.wait(0.5)
        elif 'back' in step:
            since = time.time()
            self.navigated = True
            page.go_back(wait_until='domcontentloaded')
            self.settle_navigation(since)
            self.wait(0.4)
        else:
            raise RecordError('unknown step; use goto, wait, scroll, click, hover, type (+ into), press or back')


def _validate_storage_state(path):
    """Validate and load a Playwright storage_state JSON file safely (regular file, < 10 MB)."""
    p = Path(str(path)).expanduser()
    if not p.is_file() or p.is_symlink():
        raise ValueError(f'storage_state_path not found or not a regular file: {p.name}')
    if p.suffix.lower() != '.json':
        raise ValueError('storage_state_path must point to a .json Playwright storage state file')
    if p.stat().st_size > MAX_STORAGE_STATE_BYTES:
        raise ValueError('storage_state_path exceeds the 10 MB limit')
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        raise ValueError('storage_state_path is not valid JSON') from None
    if not isinstance(data, dict) or not (isinstance(data.get('cookies'), list) or isinstance(data.get('origins'), list)):
        raise ValueError('storage_state_path must be a Playwright storage state object with cookies and/or origins')
    return data


def _run_pre_steps(director, pre_steps, film, include_auth=False, progress=lambda message: None):
    """Run optional setup/login steps.

    When include_auth is False (default), filming starts AFTER pre_steps finish and
    all setup telemetry is cleared so credentials never enter the video or event log.
    """
    steps = [s for s in (pre_steps or []) if isinstance(s, dict)][:MAX_PRE_STEPS]
    problems = []
    if include_auth:
        film.start()
        director.wait(0.6)
    for i, step in enumerate(steps):
        progress(f'Setup step {i + 1}/{len(steps)}…')
        safe_step = dict(step)
        if not include_auth and 'type' in safe_step:
            safe_step['secret'] = True
        try:
            director.act(safe_step)
        except Exception as exc:
            if safe_step.get('optional'):
                problems.append(f'pre_step {i + 1} skipped')
                continue
            raise RecordError(f'pre_step {i + 1} failed: {str(exc)[:180]}') from None
    if not include_auth:
        if steps:
            director.wait(0.5)
        # Clear setup telemetry completely before filming starts
        director.events.clear()
        director.cursor.clear()
        director.idle.clear()
        director.navigated = False
        film.start()
        director.wait(0.9)
    return problems


def find_idle_gaps(start, end, events=(), cursor=(), dom_changes=(), threshold=2.0, margin=0.25):
    """Find dead-air stretches (> threshold seconds with no pointer/scroll/DOM activity).

    Returns wall-clock (a, b) spans suitable for `_timeline()` compression.
    """
    if end - start <= threshold:
        return []
    active = []
    for ev in events or ():
        if not isinstance(ev, dict) or ev.get('t') is None:
            continue
        t0 = float(ev['t'])
        t1 = float(ev.get('t1') if ev.get('t1') is not None else t0)
        active.append((max(start, t0 - 0.15), min(end, t1 + 0.35)))

    prev_c = None
    for sample in cursor or ():
        if not isinstance(sample, (list, tuple)) or len(sample) < 3:
            continue
        ct, cx, cy = float(sample[0]), float(sample[1]), float(sample[2])
        if prev_c is not None:
            dist = math.hypot(cx - prev_c[1], cy - prev_c[2])
            # Works for both pixel coords (>= 4px) and normalized coords (>= 0.003)
            moved = dist >= (4.0 if max(abs(cx), abs(cy)) > 2.0 else 0.003)
            if moved and ct > prev_c[0]:
                active.append((max(start, prev_c[0]), min(end, ct + 0.1)))
        prev_c = (ct, cx, cy)

    for dt in dom_changes or ():
        try:
            ts = float(dt)
        except (TypeError, ValueError):
            continue
        if start <= ts <= end:
            active.append((max(start, ts - 0.1), min(end, ts + 0.25)))

    # Merge overlapping activity intervals
    merged = []
    for a, b in sorted(active):
        if b <= start or a >= end:
            continue
        if merged and a <= merged[-1][1] + 0.05:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))

    gaps = []
    cursor_t = start
    for a, b in merged:
        if a - cursor_t > threshold:
            ga = cursor_t + margin
            gb = a - margin
            if gb - ga > 0.45:
                gaps.append((ga, gb))
        cursor_t = max(cursor_t, b)
    if end - cursor_t > threshold:
        ga = cursor_t + margin
        gb = end - margin
        if gb - ga > 0.45:
            gaps.append((ga, gb))
    return gaps


def _timeline(start, end, idle):
    """Map wall-clock time to film time: idle spans keep at most 0.4 s of themselves."""
    spans = []
    for a, b in sorted(idle):
        a, b = max(a, start), min(b, end)
        if spans and a < spans[-1][1]:
            a = spans[-1][1]
        if b - a > 0.45:
            spans.append((a, b))

    def to_film(wall):
        film, cursor = 0.0, start
        for a, b in spans:
            if wall <= a:
                break
            film += a - cursor
            keep = 0.4
            if wall < b:
                return film + (wall - a) * keep / (b - a)
            film += keep
            cursor = b
        return film + max(0.0, wall - cursor)
    return to_film, to_film(end)


def _encode(frames, film_time, length, out_path):
    """Constant 30 fps H.264 from irregular screencast frames (hold-last-frame resampling)."""
    timed = [(film_time(ts), path) for ts, path in frames]
    count = max(1, math.ceil(length * FPS))
    command = [render.ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', str(FPS),
               '-c:v', 'mjpeg', '-i', 'pipe:0', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2:in_range=pc:out_range=tv,format=yuv420p',
               '-color_range', 'tv', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-tune', 'animation',
               '-r', str(FPS), '-movflags', '+faststart', str(out_path)]
    log = tempfile.TemporaryFile()
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
    try:
        j = 0
        for i in range(count):
            tick = i / FPS
            while j + 1 < len(timed) and timed[j + 1][0] <= tick + 1e-4:
                j += 1
            encoder.stdin.write(timed[j][1].read_bytes())
        encoder.stdin.close()
        if encoder.wait(timeout=600):
            log.seek(0)
            raise RuntimeError('FFmpeg failed: ' + log.read(3000).decode(errors='replace'))
    except BaseException:
        if encoder.poll() is None:
            encoder.kill()
        raise
    finally:
        log.close()
    return count


def contact_strip(clip, out_path, length, tiles=8):
    """A 4x2 grid of thumbnails across the take, so the agent can check what it filmed."""
    every = max(0.2, length / tiles)
    subprocess.run([render.ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-y', '-i', str(clip), '-vf',
                    f'fps=1/{every:.3f},scale=640:-2,tile=4x{math.ceil(tiles / 4)}:padding=6:color=0x101114', '-frames:v', '1',
                    '-q:v', '3', str(out_path)], check=True, timeout=120)
    return out_path


def record(url, steps, out_dir, name='recording', mobile=False, progress=lambda message: None,
           storage_state_path=None, pre_steps=None, include_auth=False, auto_trim_idle=False):
    """Open url, perform optional pre_steps + steps, and write <name>.mp4 + <name>.events.json."""
    from urllib.parse import urlparse
    parsed = urlparse(str(url))
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        raise ValueError('url must start with http:// or https://')
    if not render._reachable(url):
        raise ValueError('that address cannot be recorded: localhost, private networks and cloud-metadata addresses are blocked')
    if not isinstance(steps, list):
        raise ValueError('steps must be a list, e.g. [{"scroll":"down"},{"click":"Pricing"}]')
    steps = [s for s in steps if isinstance(s, dict)][:MAX_STEPS]
    storage_state = _validate_storage_state(storage_state_path) if storage_state_path else None
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    shape = MOBILE if mobile else DESKTOP
    viewport = {'width': shape['width'], 'height': shape['height']}
    workdir = Path(tempfile.mkdtemp(prefix='ideacut-rec-'))
    done, problems = [], []
    dom_changes = []
    try:
        with render._PinnedProxy() as proxy, render.chromium(proxy=proxy, device_scale=shape['scale']) as browser:
            ctx_opts = {
                'viewport': viewport, 'device_scale_factor': shape['scale'], 'is_mobile': mobile,
                'has_touch': mobile, 'accept_downloads': False, 'service_workers': 'block', 'locale': 'en-US',
            }
            if storage_state is not None:
                ctx_opts['storage_state'] = storage_state
            context = browser.new_context(**ctx_opts)
            try:
                context.route('**/*', lambda route: route.continue_() if render._reachable(route.request.url) else route.abort())
                context.route_web_socket('**/*', lambda ws: ws.close())
                page = context.new_page()
                page.set_default_timeout(15000)
                progress('Opening the page…')
                page.goto(url, wait_until='domcontentloaded', timeout=30000)
                for state, limit in (('load', 12000), ('networkidle', 6000)):
                    try:
                        page.wait_for_load_state(state, timeout=limit)
                    except Exception:
                        pass
                check = re.compile(r'checking your browser|just a moment|verify you are human|attention required|access denied', re.I)
                for _ in range(12):
                    if not check.search(page.title() or ''):
                        break
                    page.wait_for_timeout(1000)
                if check.search(page.title() or ''):
                    raise RecordError('This site shows a bot check to automated browsers, so it cannot be recorded automatically. '
                                      'Ask the user for a screen recording file instead (MP4/WebM works as a screen scene).')
                page.wait_for_timeout(600)
                director = _Director(page, viewport, mobile)
                director.navigated = False
                film = _Film(page, workdir, viewport['width'], viewport['height'], shape['scale'])
                pre_problems = _run_pre_steps(director, pre_steps, film, include_auth=bool(include_auth), progress=progress)
                problems.extend(pre_problems)
                if auto_trim_idle:
                    try:
                        page.evaluate(DOM_OBSERVER_JS)
                    except Exception:
                        pass
                start = time.time()
                director.cursor.append([start, round(director.x, 1), round(director.y, 1)])
                deadline = start + MAX_SECONDS
                for i, step in enumerate(steps):
                    if time.time() > deadline:
                        problems.append(f'stopped after {MAX_SECONDS}s; later steps were skipped')
                        break
                    progress(f'Step {i + 1}/{len(steps)}: {json.dumps(step, ensure_ascii=False)[:80]}')
                    try:
                        director.act(step)
                        done.append(i + 1)
                    except Exception as exc:
                        if step.get('optional'):
                            problems.append(f'step {i + 1} skipped: {str(exc)[:160]}')
                            continue
                        raise RecordError(f'step {i + 1} {json.dumps(step, ensure_ascii=False)[:100]} failed: {str(exc)[:240]}') from None
                director.wait(1.1)
                end = time.time()
                if auto_trim_idle:
                    try:
                        dom_changes = page.evaluate('() => window.__icDomTicks || []') or []
                    except Exception:
                        dom_changes = []
                film.stop()
                final_url = page.url
            finally:
                context.close()
        frames = film.frames
        if len(frames) < 5:
            raise RecordError('the browser produced no video frames')
        progress('Encoding the take…')
        idle_spans = list(director.idle)
        if auto_trim_idle:
            idle_spans.extend(find_idle_gaps(start, end, director.events, director.cursor, dom_changes))
        raw_len = max(0.0, end - start)
        to_film, length = _timeline(start, end, idle_spans)
        trimmed_idle = round(max(0.0, raw_len - length), 2)
        clip = out_dir / f'{name}.mp4'
        count = _encode([f for f in frames if f[0] <= end + 0.05], to_film, length, clip)
        rel = lambda wall: round(min(length, max(0.0, to_film(wall))), 3)
        events = []
        for event in director.events:
            event = {k: v for k, v in event.items() if v is not None}
            event['t'] = rel(event['t'])
            if 't1' in event:
                event['t1'] = rel(event['t1'])
            events.append(event)
        cursor = [[rel(w), round(x / viewport['width'], 4), round(y / viewport['height'], 4)] for w, x, y in director.cursor]
        log = {'version': 1, 'source': 'ideacut-recorder', 'url': url, 'final_url': final_url, 'mobile': bool(mobile),
               'viewport': viewport, 'scale': shape['scale'], 'fps': FPS, 'duration': round(count / FPS, 3),
               'auto_trim_idle': bool(auto_trim_idle), 'idle_trimmed_seconds': trimmed_idle,
               'cursor': cursor, 'events': events}
        events_path = out_dir / f'{name}.events.json'
        events_path.write_text(json.dumps(log, ensure_ascii=False), encoding='utf-8')
        strip = contact_strip(clip, out_dir / f'{name}-strip.jpg', length)
        summary = []
        for e in events:
            if e['type'] in ('click', 'hover', 'type'):
                summary.append(f"{e['t']:.1f}s {e['type']}" + (f" \"{e.get('text')}\"" if e.get('text') else ''))
            elif e['type'] == 'scroll':
                summary.append(f"{e['t']:.1f}-{e['t1']:.1f}s scroll {e['from']}→{e['to']}px")
            elif e['type'] == 'navigate':
                summary.append(f"{e['t']:.1f}s page → {e.get('title') or e['url']}")
        return {'clip': str(clip), 'events': str(events_path), 'strip': str(strip), 'duration': log['duration'],
                'width': round(viewport['width'] * shape['scale']) // 2 * 2, 'height': round(viewport['height'] * shape['scale']) // 2 * 2,
                'steps_done': len(done), 'idle_trimmed_seconds': trimmed_idle, 'timeline': summary,
                **({'warnings': problems} if problems else {})}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
