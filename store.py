"""Projects on disk: one folder each, plain JSON, images copied next to it.

<root>/projects/<id>/project.json   the storyboard (what the editor and agent share)
                    /history.json   previous versions, for undo
                    /assets/        images used by scenes
                    /audio/         generated narration and music
                    /exports/       finished MP4s
<root>/captures/                    screenshots taken before a project exists
"""
import copy
import hashlib
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from . import model

IMAGE_TYPES = ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif')
MAX_WIDTH = 2880
MAX_HEIGHT = 14000
MAX_PIXELS = MAX_WIDTH * MAX_HEIGHT
MAX_BYTES = 60 * 1024 * 1024
HISTORY = 40
_lock = threading.RLock()


def _write(path, data):
    path = Path(path)
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, staging = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=1)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(staging, path)
    finally:
        try:
            os.unlink(staging)
        except FileNotFoundError:
            pass


def _slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:32] or 'video'


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.projects = self.root / 'projects'
        self.captures = self.root / 'captures'
        self.projects.mkdir(parents=True, exist_ok=True)
        self.captures.mkdir(parents=True, exist_ok=True)

    # ---- paths
    def dir(self, pid):
        if not isinstance(pid, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,48}', pid):
            raise KeyError('project not found')
        path = self.projects / pid
        if not (path / 'project.json').is_file():
            raise KeyError('project not found')
        return path

    def asset_path(self, pid, name):
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,120}', name):
            raise KeyError('asset not found')
        path = self.dir(pid) / 'assets' / name
        if not path.is_file():
            raise KeyError('asset not found')
        return path

    # ---- reads
    def get(self, pid):
        return json.loads((self.dir(pid) / 'project.json').read_text(encoding='utf-8'))

    def list(self):
        out = []
        for path in self.projects.iterdir():
            try:
                out.append(json.loads((path / 'project.json').read_text(encoding='utf-8')))
            except (OSError, ValueError):
                continue
        return sorted(out, key=lambda p: p.get('updated', 0), reverse=True)

    def latest(self):
        items = self.list()
        if not items:
            raise KeyError('no IDEA CUT project yet; create one first')
        return items[0]

    def resolve(self, pid=None):
        return self.get(pid) if pid else self.latest()

    # ---- images
    def _snapshot(self, source, folder):
        """Copy the bytes once, then let every decoder read OUR copy, never the user's path.

        Validating a pathname and reopening it later leaves a window where the file can
        be swapped for another one. Here the bytes are copied into the project, hashed,
        and the copy is what Pillow decodes; a race can only change what we copy, not
        what we validate versus what we read.
        """
        import tempfile
        data = source.read_bytes()
        if len(data) > MAX_BYTES:
            raise model.StoryboardError(f'{source.name}: must be a regular image file under 60 MB')
        staging = folder / 'assets'
        staging.mkdir(parents=True, exist_ok=True)
        fd, path = tempfile.mkstemp(prefix='.import-', suffix='.tmp', dir=staging)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            Path(path).unlink(missing_ok=True)
            raise
        return Path(path), hashlib.sha256(data).hexdigest()[:10]

    def _import(self, folder, source, assets):
        """Copy one image into the project (resized if huge) and record its real size."""
        from PIL import Image
        source = Path(source).expanduser()
        if not source.is_absolute():
            source = self.captures / source
        if not source.is_file():
            raise model.StoryboardError(f'image not found: {source}. Give an absolute path to an image file, or capture one first.')
        if source.suffix.lower() not in IMAGE_TYPES:
            raise model.StoryboardError(f'{source.name}: not an image ({", ".join(IMAGE_TYPES)})')
        if source.is_symlink():
            raise model.StoryboardError(f'{source.name}: must be a regular image file under 60 MB')
        snapshot, digest = self._snapshot(source, folder)
        for name, meta in assets.items():
            if meta.get('sha') == digest:
                snapshot.unlink(missing_ok=True)
                return name
        try:
            with Image.open(snapshot) as image:
                if image.width <= 0 or image.height <= 0 or image.width * image.height > MAX_PIXELS:
                    raise model.StoryboardError(f'{source.name}: image dimensions exceed the safe decode limit')
                image.load()
                has_alpha = image.mode in ('RGBA', 'LA', 'P')
                image = image.convert('RGBA' if has_alpha else 'RGB')
                if image.width > MAX_WIDTH:
                    image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)), Image.Resampling.LANCZOS)
                if image.height > MAX_HEIGHT:
                    image = image.crop((0, 0, image.width, MAX_HEIGHT))
                opaque = not has_alpha or image.getchannel('A').getextrema()[0] == 255
                name = f'{_slug(source.stem)}-{digest}' + ('.jpg' if opaque else '.png')
                if opaque:
                    image.convert('RGB').save(folder / 'assets' / name, 'JPEG', quality=92, optimize=True)
                else:
                    image.save(folder / 'assets' / name, 'PNG')
                assets[name] = {'width': image.width, 'height': image.height, 'sha': digest, 'source': source.name}
        except model.StoryboardError:
            raise
        except Exception as exc:
            raise model.StoryboardError(f'{source.name}: could not read image ({exc})') from None
        finally:
            snapshot.unlink(missing_ok=True)
        return name

    def _adopt_images(self, folder, project):
        """Turn every image reference (path or existing name) into a project asset name."""
        assets = project.setdefault('assets', {})

        def one(ref):
            return ref if ref in assets else self._import(folder, ref, assets)
        for scene in project['scenes']:
            for key in ('image', 'logo'):
                if scene.get(key):
                    scene[key] = one(scene[key])
            if scene.get('images'):
                scene['images'] = [one(ref) for ref in scene['images']]
        music = project.get('music') or {}
        if music.get('style') == 'file':
            source = Path(str(music.get('file', ''))).expanduser()
            if (folder / 'audio' / source.name).is_file() and not source.is_absolute():
                return
            if not source.is_file() or source.suffix.lower() not in ('.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac'):
                raise model.StoryboardError('music.file must be an absolute path to an audio file (mp3, wav, m4a, aac, ogg, flac)')
            (folder / 'audio').mkdir(exist_ok=True)
            data = source.read_bytes()
            if len(data) > MAX_BYTES * 4:
                raise model.StoryboardError('music.file must be an audio file under 240 MB')
            target = folder / 'audio' / ('music-' + hashlib.sha256(data).hexdigest()[:10] + source.suffix.lower())
            if not target.exists():
                target.write_bytes(data)
            music['file'] = target.name

    # ---- writes
    def create(self, storyboard):
        project, warnings = model.normalize({k: v for k, v in storyboard.items() if k not in ('id', 'revision', 'assets')})
        with _lock:
            pid = f'{_slug(project["title"])}-{secrets.token_hex(2)}'
            folder = self.projects / pid
            folder.mkdir(parents=True)
            try:
                project.update(id=pid, revision=1, assets={}, created=time.time(), updated=time.time())
                self._adopt_images(folder, project)
                _write(folder / 'project.json', project)
                _write(folder / 'history.json', {'undo': [], 'redo': []})
            except Exception:
                import shutil
                shutil.rmtree(folder, ignore_errors=True)
                raise
        return project, warnings

    def _commit(self, folder, before, after, history):
        after.update(id=before['id'], created=before.get('created'), revision=before['revision'] + 1, updated=time.time())
        history['undo'] = (history['undo'] + [before])[-HISTORY:]
        _write(folder / 'history.json', history)
        _write(folder / 'project.json', after)
        return after

    def edit(self, pid, ops):
        with _lock:
            folder = self.dir(pid)
            before = self.get(pid)
            after, warnings = model.apply(before, ops)
            after['assets'] = copy.deepcopy(before.get('assets', {}))
            self._adopt_images(folder, after)
            if {k: v for k, v in after.items() if k not in ('revision', 'updated')} == {k: v for k, v in before.items() if k not in ('revision', 'updated')}:
                return before, warnings
            history = json.loads((folder / 'history.json').read_text(encoding='utf-8'))
            history['redo'] = []
            return self._commit(folder, before, after, history), warnings

    def step(self, pid, direction):
        """Undo or redo one change."""
        with _lock:
            folder = self.dir(pid)
            current = self.get(pid)
            history = json.loads((folder / 'history.json').read_text(encoding='utf-8'))
            source, target = ('undo', 'redo') if direction == 'undo' else ('redo', 'undo')
            if not history[source]:
                raise ValueError(f'nothing to {direction}')
            restored = history[source].pop()
            history[target] = (history[target] + [current])[-HISTORY:]
            restored.update(revision=current['revision'] + 1, updated=time.time(), assets=current.get('assets', {}))
            _write(folder / 'history.json', history)
            _write(folder / 'project.json', restored)
            return restored

    def can(self, pid):
        history = json.loads((self.dir(pid) / 'history.json').read_text(encoding='utf-8'))
        return {'undo': bool(history['undo']), 'redo': bool(history['redo'])}

    def remember_audio(self, pid, narration, expected_revision=None, ops=None):
        """Attach narration only to its source revision, atomically with timing edits."""
        with _lock:
            project = self.get(pid)
            if expected_revision is not None and project['revision'] != expected_revision:
                raise ValueError('Project changed during narration; export again.')
            if ops:
                project, _ = self.edit(pid, ops)
            project['narration_audio'] = narration
            _write(self.dir(pid) / 'project.json', project)
            return project

    def delete(self, pid):
        import shutil
        with _lock:
            shutil.rmtree(self.dir(pid))
