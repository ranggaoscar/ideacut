"""The IDEA CUT storyboard: a short list of typed scenes.

A storyboard says *what* each scene is (a title, a product showcase, a feature
grid ...) and its words. It never says where pixels go; the player owns layout
and motion. Validation is forgiving on purpose: a model writing a storyboard
gets its near-misses repaired and reported as warnings instead of a rejection.
"""
import copy
import math
import re

RATIOS = ('16:9', '9:16', '1:1', '4:5')
THEMES = ('midnight', 'noir', 'aurora', 'ember', 'paper', 'cloud')
TRANSITIONS = ('fade', 'slide', 'zoom', 'wipe', 'none')
MOTIONS = ('auto', 'rise', 'fade', 'zoom', 'drift', 'still')
EASINGS = ('smooth', 'snappy', 'linear')
MUSIC_MOODS = ('tech-launch', 'lofi-tutorial', 'hype-trend', 'cinematic', 'upbeat-short', 'minimal-corp')
MUSIC = ('none', 'ambient', 'pulse', *MUSIC_MOODS, 'file')
LANGUAGES = ('en', 'id')
CAPTION_STYLES = ('off', 'clean', 'bold-pop', 'karaoke')
BROLL_MOTIONS = ('ken-burns', 'zoom-in', 'zoom-out', 'drift-left', 'drift-right', 'still')
SCRIM_MODES = ('dark', 'subtle', 'none')
FRAMES = ('browser', 'macos', 'phone', 'none')
BACKDROPS = ('auto', 'gradient', 'studio', 'sunset', 'ocean', 'none')
TTS_PROVIDERS = ('auto', 'edge', 'elevenlabs', 'gemini', 'google', 'kokoro', 'hermes')
VOICE_PRESETS = (
    'id-female-natural', 'id-male-casual', 'id-pro-narrator', 'id-energetic',
    'en-founder', 'en-energetic', 'en-studio-female', 'en-casual-female',
)
SFX_KINDS = ('whoosh', 'click', 'pop', 'ding', 'rise')
ICONS = ('sparkles', 'bolt', 'shield', 'chart', 'clock', 'heart', 'code', 'globe', 'lock', 'rocket', 'check', 'star',
         'users', 'layers', 'wand', 'play', 'cursor', 'image', 'mic', 'search', 'chat', 'dollar', 'phone', 'edit',
         'download', 'link')
MAX_SCENES = 40
MAX_SECONDS = 600

# field -> ('text', limit) | ('enum', choices) | ('image',) | ('images',) | ('box',) | ('point',) | ('unit',) | ('items', {..}, max)
T = lambda n: ('text', n)
SCENES = {
    'title': {'headline': T(140), 'kicker': T(60), 'text': T(260), 'align': ('enum', ('center', 'left')), 'logo': ('image',)},
    'statement': {'headline': T(220), 'kicker': T(60), 'text': T(260)},
    'showcase': {'image': ('image',), 'headline': T(120), 'text': T(260), 'step': T(30), 'url': T(120), 'label': T(60),
                 'frame': ('enum', FRAMES), 'backdrop': ('enum', BACKDROPS), 'layout': ('enum', ('left', 'right', 'center')),
                 'focus': ('box',), 'cursor': ('point',), 'scroll': ('unit',)},
    'features': {'headline': T(120), 'text': T(200), 'items': ('items', {'title': T(60), 'text': T(150), 'icon': ('enum', ICONS)}, 6)},
    'steps': {'headline': T(120), 'kicker': T(60), 'text': T(200), 'items': ('items', {'title': T(70), 'text': T(150)}, 6)},
    'stats': {'headline': T(120), 'kicker': T(60), 'items': ('items', {'value': T(14), 'label': T(80)}, 4)},
    'quote': {'quote': T(340), 'author': T(60), 'role': T(80)},
    'code': {'code': T(1800), 'headline': T(120), 'text': T(200), 'title': T(60)},
    'photo': {'image': ('image',), 'kicker': T(60), 'headline': T(140), 'text': T(260), 'position': T(30)},
    'gallery': {'images': ('images',), 'kicker': T(60), 'headline': T(120), 'text': T(200)},
    'outro': {'headline': T(140), 'text': T(260), 'cta': T(40), 'url': T(80), 'logo': ('image',)},
    # a screen recording or imported video clip, filmed with an automatic camera
    'screen': {'clip': ('clip',), 'headline': T(120), 'text': T(260), 'step': T(30), 'url': T(120),
               'frame': ('enum', FRAMES), 'backdrop': ('enum', BACKDROPS), 'trim': ('range',), 'speed': ('number', 0.25, 4.0),
               'zoom': ('zoom',), 'cursor': ('bool',), 'crop': ('box',)},
    # v2.0 general content scenes: B-roll, trend/news card, and two-panel split comparison
    'broll': {'clip': ('clip',), 'image': ('image',), 'kicker': T(60), 'headline': T(140), 'text': T(240),
              'motion': ('enum', BROLL_MOTIONS), 'scrim': ('enum', SCRIM_MODES), 'position': T(30),
              'trim': ('range',), 'speed': ('number', 0.25, 4.0)},
    'news_card': {'headline': T(180), 'excerpt': T(340), 'highlight': T(120), 'source': T(80), 'date': T(40),
                  'url': T(160), 'image': ('image',), 'kicker': T(60), 'badge': T(40)},
    'split': {'headline': T(120), 'kicker': T(60), 'left': ('panel',), 'right': ('panel',),
              'divider': T(24), 'ratio': ('number', 0.3, 0.7)},
}
REQUIRED = {'title': ('headline',), 'statement': ('headline',), 'showcase': ('image',), 'features': ('items',),
            'steps': ('items',), 'stats': ('items',), 'quote': ('quote',), 'code': ('code',), 'photo': ('image',),
            'gallery': ('images',), 'outro': ('headline',), 'screen': ('clip',),
            'broll': (), 'news_card': (), 'split': ('left', 'right')}
ALIASES = {'title': 'headline', 'heading': 'headline', 'subtitle': 'text', 'sub': 'text', 'body': 'text', 'caption': 'text',
           'description': 'text', 'bullets': 'items', 'cards': 'items', 'eyebrow': 'kicker', 'screenshot': 'image',
           'voiceover': 'narration', 'voice_over': 'narration', 'button': 'cta', 'highlight': 'focus', 'click': 'cursor', 'video': 'clip',
           'recording': 'clip'}
TYPE_ALIASES = {'hero': 'title', 'intro': 'title', 'cta': 'outro', 'end': 'outro', 'closing': 'outro', 'demo': 'showcase',
                'screenshot': 'showcase', 'feature': 'features', 'list': 'features', 'tutorial': 'steps',
                'process': 'steps', 'stat': 'stats', 'metrics': 'stats', 'numbers': 'stats', 'testimonial': 'quote',
                'terminal': 'code', 'image': 'photo', 'text': 'statement', 'wall': 'gallery', 'recording': 'screen',
                'video': 'screen', 'clip': 'screen', 'screencast': 'screen', 'walkthrough': 'screen',
                'b-roll': 'broll', 'b_roll': 'broll', 'footage': 'broll', 'cutaway': 'broll', 'stock': 'broll',
                'news': 'news_card', 'article': 'news_card', 'card': 'news_card', 'post': 'news_card',
                'tweet': 'news_card', 'social': 'news_card', 'trend': 'news_card', 'source': 'news_card',
                'compare': 'split', 'comparison': 'split', 'before_after': 'split', 'before-after': 'split',
                'versus': 'split', 'vs': 'split', 'side_by_side': 'split'}
VIDEO_EXTS = ('.mp4', '.webm', '.mov', '.m4v', '.mkv')
MAX_CLIP_SCENE = 90
ZOOM_MODES = ('auto', 'off')


class StoryboardError(ValueError):
    """The storyboard cannot be repaired automatically; the message says what to change."""


def _clean(value, limit, name, warn):
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        warn(f'{name}: expected text, ignored')
        return None
    value = ''.join(c for c in value if c in '\n\t' or ord(c) >= 32).strip()
    if len(value) > limit:
        warn(f'{name}: longer than {limit} characters, shortened')
        value = value[:limit].rstrip() + '…'
    return value or None


def _unit(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1


def _design(value, name, warn):
    """Per-scene art direction: where the composition sits, how it enters, its own accent."""
    if value is None:
        return None
    if not isinstance(value, dict):
        warn(f'{name}: expected an object with x, y, scale, rotate, motion, easing, accent or crop')
        return None
    out, unknown = {}, []
    for key, lo, hi in (('x', -0.4, 0.4), ('y', -0.4, 0.4), ('scale', 0.7, 1.5), ('rotate', -8, 8)):
        if key not in value:
            continue
        raw = value[key]
        if isinstance(raw, (int, float)) and not isinstance(raw, bool) and math.isfinite(raw) and lo <= raw <= hi:
            out[key] = round(float(raw), 3)
        else:
            warn(f'{name}.{key}: expected a number from {lo} to {hi}; ignored')
    if value.get('motion') is not None:
        if value['motion'] in MOTIONS:
            out['motion'] = value['motion']
        else:
            warn(f'{name}.motion: use one of {", ".join(MOTIONS)}; ignored')
    if value.get('easing') is not None:
        if value['easing'] in EASINGS:
            out['easing'] = value['easing']
        else:
            warn(f'{name}.easing: use one of {", ".join(EASINGS)}; ignored')
    accent = value.get('accent')
    if isinstance(accent, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
        out['accent'] = accent.lower()
    elif accent:
        warn(f'{name}.accent: expected a colour like #2f5bff; ignored')
    crop = value.get('crop')
    if crop is not None:
        got = _field(('box',), crop, f'{name}.crop', warn)
        if got:
            out['crop'] = got
    unknown = sorted(k for k in value if k not in ('x', 'y', 'scale', 'rotate', 'motion', 'easing', 'accent', 'crop'))
    if unknown:
        warn(f'{name}: ignored unknown design field(s) {", ".join(unknown)}')
    return out or None


def _field(spec, value, name, warn):
    kind = spec[0]
    if value is None:
        return None
    if kind == 'text':
        return _clean(value, spec[1], name, warn)
    if kind == 'enum':
        if value in spec[1]:
            return value
        warn(f'{name}: {value!r} is not one of {", ".join(spec[1])}; using the default')
        return None
    if kind in ('image', 'clip'):
        return _clean(value, 600, name, warn)
    if kind == 'bool':
        return bool(value)
    if kind == 'number':
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            if not spec[1] <= value <= spec[2]:
                warn(f'{name}: kept between {spec[1]} and {spec[2]}')
            return round(min(spec[2], max(spec[1], float(value))), 3)
        warn(f'{name}: expected a number')
        return None
    if kind == 'zoom':
        if value in ZOOM_MODES:
            return value
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            return round(min(3.0, max(1.0, float(value))), 2)
        warn(f'{name}: use auto, off or a maximum zoom from 1 to 3')
        return None
    if kind == 'range':
        if isinstance(value, (list, tuple)) and len(value) == 2:
            value = {'start': value[0], 'end': value[1]}
        ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
        if not isinstance(value, dict) or not (ok(value.get('start', 0)) and (value.get('end') is None or ok(value['end']))):
            warn(f'{name}: expected {{start, end}} in seconds of the clip; ignored')
            return None
        out = {'start': round(float(value.get('start', 0)), 3)}
        if value.get('end') is not None:
            if value['end'] <= out['start'] + 0.3:
                warn(f'{name}: end must be after start; ignored')
                return None
            out['end'] = round(float(value['end']), 3)
        return out
    if kind == 'images':
        if not isinstance(value, list):
            warn(f'{name}: expected a list of images')
            return None
        return [v for v in (_clean(v, 600, name, warn) for v in value[:8]) if v] or None
    if kind == 'unit':
        if _unit(value):
            return float(value)
        warn(f'{name}: expected a number from 0 to 1')
        return None
    if kind in ('box', 'point'):
        if isinstance(value, dict) and 'width' in value:
            value = dict(value, w=value.get('width'), h=value.get('height'))
        keys = ('x', 'y', 'w', 'h') if kind == 'box' else ('x', 'y')
        if not isinstance(value, dict) or not all(_unit(value.get(k)) for k in keys):
            warn(f'{name}: expected {{{", ".join(keys)}}} as fractions (0..1) of the image; ignored')
            return None
        out = {k: round(float(value[k]), 4) for k in keys}
        if kind == 'box':
            out['w'] = min(out['w'], 1 - out['x'])
            out['h'] = min(out['h'], 1 - out['y'])
            if out['w'] < 0.01 or out['h'] < 0.01:
                warn(f'{name}: area is empty; ignored')
                return None
        return out
    if kind == 'items':
        if not isinstance(value, list):
            warn(f'{name}: expected a list')
            return None
        if len(value) > spec[2]:
            warn(f'{name}: only the first {spec[2]} are shown')
        out = []
        for i, item in enumerate(value[:spec[2]]):
            if isinstance(item, str):
                item = {'title': item}
            if not isinstance(item, dict):
                continue
            item = {ALIASES.get(k, k): v for k, v in item.items()}
            if 'title' in spec[1] and 'title' not in item and 'headline' in item:
                item['title'] = item['headline']
            if 'value' in spec[1] and 'value' not in item and 'number' in item:
                item['value'] = item['number']
            row = {}
            for key, sub in spec[1].items():
                got = _field(sub, item.get(key), f'{name}[{i + 1}].{key}', warn)
                if got is not None:
                    row[key] = got
            if row:
                out.append(row)
        return out or None
    if kind == 'panel':
        if isinstance(value, str):
            ref = _clean(value, 600, name, warn)
            if not ref:
                return None
            return {'clip': ref} if ref.lower().endswith(VIDEO_EXTS) else {'image': ref}
        if not isinstance(value, dict):
            warn(f'{name}: expected a panel object with image, clip, items or title')
            return None
        panel_raw = dict(value)
        if 'media' in panel_raw and 'image' not in panel_raw and 'clip' not in panel_raw and isinstance(panel_raw['media'], str):
            mref = panel_raw.pop('media').strip()
            panel_raw['clip' if mref.lower().endswith(VIDEO_EXTS) else 'image'] = mref
        if 'screenshot' in panel_raw and 'image' not in panel_raw:
            panel_raw['image'] = panel_raw.pop('screenshot')
        if 'video' in panel_raw and 'clip' not in panel_raw:
            panel_raw['clip'] = panel_raw.pop('video')
        if 'metrics' in panel_raw and 'items' not in panel_raw:
            panel_raw['items'] = panel_raw.pop('metrics')
        if 'bullets' in panel_raw and 'items' not in panel_raw:
            panel_raw['items'] = panel_raw.pop('bullets')
        if 'headline' in panel_raw and 'title' not in panel_raw:
            panel_raw['title'] = panel_raw.pop('headline')
        pspec = {
            'label': T(50), 'title': T(100), 'text': T(200),
            'image': ('image',), 'clip': ('clip',), 'trim': ('range',), 'speed': ('number', 0.25, 4.0),
            'items': ('items', {'value': T(24), 'label': T(80), 'title': T(60), 'text': T(140)}, 4),
        }
        out = {}
        for pkey, psub in pspec.items():
            got = _field(psub, panel_raw.get(pkey), f'{name}.{pkey}', warn)
            if got is not None:
                out[pkey] = got
        accent = panel_raw.get('accent')
        if isinstance(accent, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
            out['accent'] = accent.lower()
        elif accent:
            warn(f'{name}.accent: expected a colour like #2f5bff; ignored')
        if not any(out.get(k) for k in ('image', 'clip', 'items', 'title', 'text')):
            warn(f'{name}: panel needs image, clip, items or title')
            return None
        return out
    return None


def auto_duration(scene):
    """Seconds a scene needs so its motion finishes and its words can be read."""
    kind = scene['type']
    words = len(' '.join(str(scene.get(k) or '') for k in ('headline', 'text', 'quote')).split())
    items = scene.get('items') or []
    if kind in ('title', 'outro'):
        base = 3.6 + words * 0.11
    elif kind == 'statement':
        base = 3.2 + words * 0.16
    elif kind == 'showcase':
        base = 5.5 + (2.2 if scene.get('focus') else 0) + (1.2 if scene.get('cursor') else 0) + words * 0.06
    elif kind == 'features':
        base = 3.0 + len(items) * 1.15
    elif kind == 'steps':
        base = 3.0 + len(items) * 1.3
    elif kind == 'stats':
        base = 4.4 + len(items) * 0.3
    elif kind == 'quote':
        base = 3.4 + words * 0.2
    elif kind == 'code':
        base = 4.0 + min(8.0, len(str(scene.get('code') or '')) / 34)
    elif kind == 'gallery':
        base = 5.5
    elif kind == 'broll':
        base = 4.5 + words * 0.12
    elif kind == 'news_card':
        extra = len(str(scene.get('excerpt') or '').split())
        base = 4.2 + (words + extra) * 0.14
    elif kind == 'split':
        base = 5.2 + words * 0.1
    elif kind == 'screen':
        return 8.0  # replaced by the clip's real length once it is known (fit_clips)
    else:
        base = 5.0
    narration = len(str(scene.get('narration') or '').split())
    if narration:
        base = max(base, 1.2 + narration / 2.5)
    return round(min(20.0, max(2.5, base)) * 2) / 2


def _scene(raw, index, warn, used):
    if not isinstance(raw, dict):
        raise StoryboardError(f'scene {index + 1}: must be an object with a "type"')
    raw = dict(raw)
    kind = raw.pop('type', None) or raw.pop('kind', None)
    if isinstance(kind, str):
        kind = TYPE_ALIASES.get(kind.strip().lower(), kind.strip().lower())
    if kind == 'screen' and not (raw.get('clip') or raw.get('video') or raw.get('recording')) and (raw.get('image') or raw.get('screenshot')):
        kind = 'showcase'  # 1.1 storyboards used "screen" for a still screenshot
    if kind not in SCENES:
        raise StoryboardError(f'scene {index + 1}: unknown type {kind!r}. Use one of: {", ".join(SCENES)}')
    spec = SCENES[kind]
    # Scene-specific forgiving aliases before generic alias mapping
    if kind == 'broll':
        if 'media' in raw and 'clip' not in raw and 'image' not in raw and isinstance(raw['media'], str):
            mref = raw.pop('media').strip()
            raw['clip' if mref.lower().endswith(VIDEO_EXTS) else 'image'] = mref
        if isinstance(raw.get('motion'), str):
            raw['motion'] = {'kenburns': 'ken-burns', 'ken_burns': 'ken-burns', 'zoom': 'zoom-in',
                             'drift': 'drift-right', 'none': 'still'}.get(raw['motion'].strip().lower(), raw['motion'].strip().lower())
    elif kind == 'news_card':
        if 'excerpt' not in raw:
            for src_k in ('quote', 'text', 'body', 'summary', 'description'):
                if raw.get(src_k):
                    raw['excerpt'] = raw.pop(src_k)
                    break
        if 'source' not in raw:
            for src_k in ('publisher', 'domain', 'author', 'outlet', 'site'):
                if raw.get(src_k):
                    raw['source'] = raw.pop(src_k)
                    break
        if 'highlight' not in raw and raw.get('mark'):
            raw['highlight'] = raw.pop('mark')
    elif kind == 'split':
        if 'left' not in raw and 'before' in raw:
            raw['left'] = raw.pop('before')
            if isinstance(raw['left'], dict) and 'label' not in raw['left']:
                raw['left'] = {'label': 'Before', **raw['left']}
        if 'right' not in raw and 'after' in raw:
            raw['right'] = raw.pop('after')
            if isinstance(raw['right'], dict) and 'label' not in raw['right']:
                raw['right'] = {'label': 'After', **raw['right']}
        if 'left' not in raw and 'top' in raw:
            raw['left'] = raw.pop('top')
        if 'right' not in raw and 'bottom' in raw:
            raw['right'] = raw.pop('bottom')
        if ('left' not in raw or 'right' not in raw) and isinstance(raw.get('panels'), list) and len(raw['panels']) >= 2:
            panels = raw.pop('panels')
            raw.setdefault('left', panels[0])
            raw.setdefault('right', panels[1])
    for alias, real in ALIASES.items():
        if alias in raw and alias not in spec and real not in raw:
            raw[real] = raw.pop(alias)
    if kind == 'quote' and 'quote' not in raw:
        raw['quote'] = raw.pop('headline', None) or raw.pop('text', None)
    scene = {'type': kind}
    where = f'scene {index + 1} ({kind})'
    for key, sub in spec.items():
        got = _field(sub, raw.get(key), f'{where}.{key}', warn)
        if got is not None:
            scene[key] = got
    for key in REQUIRED[kind]:
        if key not in scene:
            raise StoryboardError(f'{where}: "{key}" is required')
    if kind == 'broll' and not (scene.get('clip') or scene.get('image')):
        raise StoryboardError(f'{where}: "clip" or "image" is required')
    if kind == 'news_card' and not (scene.get('headline') or scene.get('excerpt') or scene.get('image')):
        raise StoryboardError(f'{where}: "headline", "excerpt" or "image" is required')
    if kind == 'gallery' and len(scene['images']) < 2:
        raise StoryboardError(f'{where}: needs at least 2 images')
    narration = _clean(raw.get('narration'), 420, f'{where}.narration', warn)
    if narration:
        scene['narration'] = narration
    design = _design(raw.get('design'), f'{where}.design', warn)
    if design:
        # a crop on a screenshot is exactly the camera focus the showcase already understands
        if kind == 'showcase' and 'crop' in design and 'focus' not in scene:
            scene['focus'] = design.pop('crop')
        scene['design'] = design
    transition = raw.get('transition')
    if isinstance(transition, dict):
        transition = transition.get('type')
    if transition is not None and transition not in TRANSITIONS:
        warn(f'{where}.transition: {transition!r} is not one of {", ".join(TRANSITIONS)}; choosing automatically')
        transition = None
    scene['transition'] = transition or ('none' if index == 0 else ('fade', 'zoom', 'slide', 'fade', 'wipe')[(index - 1) % 5])
    duration = raw.get('duration')
    explicit = isinstance(duration, (int, float)) and not isinstance(duration, bool) and math.isfinite(duration) and not raw.get('duration_auto')
    if explicit:
        top = MAX_CLIP_SCENE if kind == 'screen' else 30
        if not 1.5 <= duration <= top:
            warn(f'{where}.duration: kept between 1.5 and {top} seconds')
        scene['duration'] = round(min(float(top), max(1.5, float(duration))), 2)
    else:
        scene['duration'] = auto_duration(scene)
        scene['duration_auto'] = True
    sid = raw.get('id')
    if not isinstance(sid, str) or not re.fullmatch(r's[0-9a-z]{1,8}', sid) or sid in used:
        n = len(used) + 1
        while f's{n}' in used:
            n += 1
        sid = f's{n}'
    used.add(sid)
    scene['id'] = sid
    known = set(spec) | {'id', 'type', 'kind', 'narration', 'transition', 'duration', 'duration_auto', 'design'} | set(ALIASES)
    extra = sorted(k for k in raw if k not in known)
    if extra:
        warn(f'{where}: ignored unknown field(s) {", ".join(extra)}. Fields for {kind}: {", ".join(spec)}')
    return scene


def normalize(data):
    """Return (project, warnings). Raises StoryboardError only for what cannot be repaired."""
    warnings = []
    warn = warnings.append
    if not isinstance(data, dict):
        raise StoryboardError('storyboard must be an object with "title" and "scenes"')
    scenes = data.get('scenes')
    if not isinstance(scenes, list) or not scenes:
        raise StoryboardError('storyboard needs a non-empty "scenes" list')
    if len(scenes) > MAX_SCENES:
        raise StoryboardError(f'at most {MAX_SCENES} scenes')
    project = {'title': _clean(data.get('title'), 120, 'title', warn) or 'Untitled video'}
    ratio = data.get('ratio', '16:9')
    ratio = {'landscape': '16:9', 'horizontal': '16:9', 'vertical': '9:16', 'portrait': '9:16', 'square': '1:1'}.get(ratio, ratio)
    if ratio not in RATIOS:
        warn(f'ratio: {ratio!r} is not one of {", ".join(RATIOS)}; using 16:9')
        ratio = '16:9'
    project['ratio'] = ratio
    theme = data.get('theme', 'midnight')
    if theme not in THEMES:
        warn(f'theme: {theme!r} is not one of {", ".join(THEMES)}; using midnight')
        theme = 'midnight'
    project['theme'] = theme
    accent = data.get('accent')
    if accent:
        if isinstance(accent, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
            project['accent'] = accent.lower()
        else:
            warn('accent: expected a colour like #2f5bff; ignored')
    for key, limit in (('brand', 40), ('url', 120)):
        value = _clean(data.get(key), limit, key, warn)
        if value:
            project[key] = value
    language = data.get('language')
    if isinstance(language, str):
        language = {'english': 'en', 'inggris': 'en', 'indonesian': 'id', 'indonesia': 'id', 'bahasa': 'id'}.get(language.strip().lower(), language.strip().lower())
    if language in LANGUAGES:
        project['language'] = language
    elif language:
        warn(f'language: use one of {", ".join(LANGUAGES)}; using the voice provider default')
    captions_raw = data.get('captions', 'off')
    if isinstance(captions_raw, dict):
        captions_raw = captions_raw.get('style', 'clean' if captions_raw.get('enabled', True) else 'off')
    if isinstance(captions_raw, bool):
        project['captions'] = 'clean' if captions_raw else 'off'
    elif captions_raw is None:
        project['captions'] = 'off'
    elif isinstance(captions_raw, str):
        cval = {'none': 'off', 'false': 'off', 'on': 'clean', 'true': 'clean', 'default': 'clean',
                'pop': 'bold-pop', 'bold': 'bold-pop', 'bold_pop': 'bold-pop', 'social': 'bold-pop',
                'word': 'karaoke', 'highlight': 'karaoke'}.get(captions_raw.strip().lower(), captions_raw.strip().lower())
        if cval in CAPTION_STYLES:
            project['captions'] = cval
        else:
            warn(f'captions: use one of {", ".join(CAPTION_STYLES)}; using off')
            project['captions'] = 'off'
    else:
        project['captions'] = 'clean' if captions_raw else 'off'
    project['progress'] = data.get('progress', True) is not False
    sfx = data.get('sfx', False)
    if isinstance(sfx, dict):
        project['sfx'] = bool(sfx.get('enabled', True))
    else:
        project['sfx'] = bool(sfx)
    music = data.get('music', 'ambient')
    if isinstance(music, str):
        music = {'style': music.strip().lower()}
    if isinstance(music, dict) and 'mood' in music and 'style' not in music:
        music = {**music, 'style': music['mood']}
    if not isinstance(music, dict) or str(music.get('style', 'ambient')).strip().lower() not in MUSIC:
        warn(f'music: use one of {", ".join(MUSIC)}; using ambient')
        music = {'style': 'ambient'}
    style = str(music.get('style', 'ambient')).strip().lower()
    volume = music.get('volume', 0.5)
    project['music'] = {'style': style, 'volume': float(volume) if _unit(volume) else 0.5}
    if music.get('file'):
        project['music']['file'] = str(music['file'])[:600]
    if isinstance(music.get('track'), str) and music['track'].strip():
        project['music']['track'] = music['track'].strip()[:120]
    voice = data.get('voice', False)
    if isinstance(voice, str):
        raw_v = voice.strip()
        low_v = raw_v.lower()
        if low_v in ('', 'false', 'none', 'off'):
            project['voice'] = {'enabled': False}
        elif low_v in ('true', 'on'):
            project['voice'] = {'enabled': True}
        elif low_v in VOICE_PRESETS:
            project['voice'] = {'enabled': True, 'preset': low_v}
        else:
            project['voice'] = {'enabled': True, 'name': raw_v[:80]}
    elif isinstance(voice, dict):
        vout = {'enabled': bool(voice.get('enabled', True))}
        preset = voice.get('preset')
        if isinstance(preset, str) and preset.strip():
            pl = preset.strip().lower()
            if pl in VOICE_PRESETS:
                vout['preset'] = pl
            else:
                warn(f'voice.preset: {preset!r} is not one of {", ".join(VOICE_PRESETS)}; ignored')
        if isinstance(voice.get('name'), str) and voice['name'].strip():
            raw_name = voice['name'].strip()[:80]
            if 'preset' not in vout and raw_name.lower() in VOICE_PRESETS:
                vout['preset'] = raw_name.lower()
            else:
                vout['name'] = raw_name
        provider = voice.get('provider')
        if isinstance(provider, str) and provider.strip():
            pr = provider.strip().lower()
            if pr in TTS_PROVIDERS:
                vout['provider'] = pr
            else:
                warn(f'voice.provider: {provider!r} is not one of {", ".join(TTS_PROVIDERS)}; using auto')
        rate = voice.get('rate')
        if isinstance(rate, (int, float)) and not isinstance(rate, bool) and math.isfinite(rate):
            pct = round((float(rate) - 1.0) * 100)
            pct = max(-50, min(100, pct))
            vout['rate'] = f'{pct:+d}%'
        elif isinstance(rate, str) and rate.strip():
            m = re.fullmatch(r'([+-]?\d{1,3})%', rate.strip())
            if m and -50 <= int(m.group(1)) <= 100:
                vout['rate'] = f'{int(m.group(1)):+d}%'
            else:
                warn('voice.rate: expected a percentage like +10% or -5% (or multiplier 0.5..2.0); ignored')
        pitch = voice.get('pitch')
        if isinstance(pitch, str) and pitch.strip():
            m = re.fullmatch(r'([+-]?\d{1,2})Hz', pitch.strip(), re.I)
            if m and -50 <= int(m.group(1)) <= 50:
                vout['pitch'] = f'{int(m.group(1)):+d}Hz'
            else:
                warn('voice.pitch: expected a value like +2Hz or -4Hz; ignored')
        project['voice'] = vout
    else:
        project['voice'] = {'enabled': bool(voice)}
    used = set()
    project['scenes'] = [_scene(s, i, warn, used) for i, s in enumerate(scenes)]
    if isinstance(data.get('assets'), dict):
        fit_clips(project, data['assets'])
    total = sum(s['duration'] for s in project['scenes'])
    if total > MAX_SECONDS:
        raise StoryboardError(f'video is {total:.0f}s; keep it under {MAX_SECONDS}s')
    for key in ('id', 'revision', 'assets', 'created', 'updated', 'narration_audio'):
        if key in data:
            project[key] = copy.deepcopy(data[key])
    return project, warnings


def clip_span(scene, meta):
    """(start, end) seconds of the clip a screen scene plays."""
    length = float((meta or {}).get('duration') or 0)
    trim = scene.get('trim') or {}
    start = min(float(trim.get('start', 0)), max(0.0, length - 0.5))
    end = min(float(trim.get('end', length)), length) if length else float(trim.get('end', start + 8))
    return start, max(start + 0.5, end)


def fit_clips(project, assets):
    """Time screen/broll scenes by their clip: (end - start) / speed, unless a duration was set by hand."""
    for scene in project['scenes']:
        if scene['type'] not in ('screen', 'broll'):
            continue
        meta = assets.get(scene.get('clip'))
        if not meta or not meta.get('duration'):
            continue
        start, end = clip_span(scene, meta)
        if scene.get('duration_auto'):
            raw_dur = (end - start) / scene.get('speed', 1.0)
            if scene['type'] == 'broll' and not scene.get('trim'):
                narration = len(str(scene.get('narration') or '').split())
                cap = max(10.0, 1.2 + narration / 2.5) if narration else 10.0
                raw_dur = min(raw_dur, cap)
            scene['duration'] = round(min(float(MAX_CLIP_SCENE), max(1.5, raw_dur)), 2)
    return project


def images(project):
    """Every image reference in scene order (may contain duplicates)."""
    out = []
    for scene in project['scenes']:
        for key in ('image', 'logo'):
            if scene.get(key):
                out.append(scene[key])
        out.extend(scene.get('images') or [])
        for side in ('left', 'right'):
            panel = scene.get(side)
            if isinstance(panel, dict) and panel.get('image'):
                out.append(panel['image'])
    return out


def _find(project, ref):
    scenes = project['scenes']
    if isinstance(ref, bool):
        raise StoryboardError('scene reference must be a number or id')
    if isinstance(ref, int) or (isinstance(ref, str) and ref.strip().isdigit()):
        n = int(ref)
        if not 1 <= n <= len(scenes):
            raise StoryboardError(f'there is no scene {n}; the video has {len(scenes)} scenes')
        return n - 1
    for i, scene in enumerate(scenes):
        if scene['id'] == ref:
            return i
    raise StoryboardError(f'scene {ref!r} not found; refer to scenes by number (1..{len(scenes)}) or id')


PROJECT_FIELDS = ('title', 'ratio', 'theme', 'accent', 'brand', 'url', 'language', 'captions', 'progress', 'music', 'sfx', 'voice')


def apply(project, ops):
    """Apply edit operations to a normalized project; returns (project, warnings)."""
    if isinstance(ops, dict):
        ops = [ops]
    if not isinstance(ops, list) or not ops:
        raise StoryboardError('ops must be a non-empty list')
    draft = copy.deepcopy(project)
    for op in ops:
        if not isinstance(op, dict):
            raise StoryboardError('each op must be an object')
        name = op.get('op')
        if name == 'set':
            fields = op.get('fields') or {k: v for k, v in op.items() if k in PROJECT_FIELDS}
            unknown = [k for k in fields if k not in PROJECT_FIELDS]
            if unknown or not fields:
                raise StoryboardError(f'set: project fields are {", ".join(PROJECT_FIELDS)}')
            for key, value in fields.items():
                if value is None:
                    draft.pop(key, None)
                else:
                    draft[key] = value
        elif name == 'update':
            i = _find(draft, op.get('scene'))
            fields = op.get('fields')
            if not isinstance(fields, dict) or not fields:
                raise StoryboardError('update: "fields" must list what to change')
            scene = dict(draft['scenes'][i])
            if 'duration' in fields:
                scene.pop('duration_auto', None)
            if fields.get('duration') in (None, 'auto') and 'duration' in fields:
                scene['duration_auto'] = True
                fields = {k: v for k, v in fields.items() if k != 'duration'}
            for key, value in fields.items():
                key = ALIASES.get(key, key) if key not in SCENES.get(scene['type'], {}) else key
                if value is None:
                    scene.pop(key, None)
                else:
                    scene[key] = value
            draft['scenes'][i] = scene
        elif name == 'add':
            scene = op.get('scene')
            if not isinstance(scene, dict):
                raise StoryboardError('add: "scene" must be a scene object')
            at = op.get('at')
            position = len(draft['scenes']) if at is None else max(0, min(len(draft['scenes']), int(at) - 1))
            draft['scenes'].insert(position, {k: v for k, v in scene.items() if k != 'id'})
        elif name == 'remove':
            if len(draft['scenes']) == 1:
                raise StoryboardError('a video needs at least one scene')
            del draft['scenes'][_find(draft, op.get('scene'))]
        elif name == 'move':
            i = _find(draft, op.get('scene'))
            to = op.get('to')
            if isinstance(to, bool) or not isinstance(to, int) or not 1 <= to <= len(draft['scenes']):
                raise StoryboardError(f'move: "to" must be a position from 1 to {len(draft["scenes"])}')
            draft['scenes'].insert(to - 1, draft['scenes'].pop(i))
        elif name == 'replace':
            if not isinstance(op.get('scenes'), list):
                raise StoryboardError('replace: "scenes" must be the new scene list')
            draft['scenes'] = op['scenes']
        else:
            raise StoryboardError('unknown op; use set, update, add, remove, move or replace')
    for i, scene in enumerate(draft['scenes']):
        if i == 0 and isinstance(scene, dict):
            scene['transition'] = 'none'
    return normalize(draft)


def summary(project):
    """Compact text an agent (or a person) can read to know what the video is."""
    total = sum(s['duration'] for s in project['scenes'])
    lines = [f'"{project["title"]}" — {project["ratio"]}, theme {project["theme"]}, {len(project["scenes"])} scenes, {total:.1f}s']
    t = 0.0
    for i, scene in enumerate(project['scenes']):
        label = scene.get('headline') or scene.get('quote') or (scene.get('code') or '').split('\n')[0] or scene.get('image') or ''
        lines.append(f'{i + 1}. [{scene["type"]}] {t:.1f}s +{scene["duration"]:g}s  {str(label)[:70]}')
        t += scene['duration']
    return '\n'.join(lines)
