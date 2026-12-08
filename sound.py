"""Sound: music catalog, SFX engine, multi-provider EN/ID narration, and auto-ducked final mix.

Supports:
- Multi-provider TTS with graceful fallback: Edge TTS (default, zero API key, WordBoundary
  timestamps), ElevenLabs (BYOK), Gemini TTS (BYOK), Google Cloud TTS (BYOK), Kokoro (local CPU),
  and optional fallback to Hermes's configured TTS tool.
- Curated EN & ID Voice Preset Bank with rate/pitch control.
- Structured music catalog (`assets/audio/catalog.json`) supporting local CC0 tracks,
  user-dropped tracks in plugin data, optional safe pack download, and offline numpy beds.
- Lightweight SFX engine (`whoosh`, `click`, `pop`, `ding`, `rise`) for transitions, clicks & stats.
- FFmpeg auto-ducking (`sidechaincompress` with volume-envelope fallback) so music dips smoothly
  under narration and swells during pauses.
"""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import wave
from pathlib import Path

RATE = 44100
# a 10-minute stereo WAV is ~110 MB; anything beyond this means something went wrong
MAX_MIX_BYTES = 256 * 1024 * 1024
MAX_PACK_TRACK_BYTES = 32 * 1024 * 1024

AUDIO_ASSETS = Path(__file__).resolve().parent / 'assets' / 'audio'
CATALOG_PATH = AUDIO_ASSETS / 'catalog.json'
SFX_DIR = AUDIO_ASSETS / 'sfx'
AUDIO_EXTENSIONS = ('.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac')
AUDIO_MIMES = ('audio/mpeg', 'audio/mp3', 'audio/wav', 'audio/x-wav', 'audio/wave',
               'audio/ogg', 'audio/mp4', 'audio/aac', 'audio/flac', 'application/ogg')

# Natural voices of the free Edge provider, per narration language (v1.2 compat).
EDGE_VOICES = {'en': 'en-US-AriaNeural', 'id': 'id-ID-GadisNeural'}

VOICE_PRESETS = {
    'id-female-natural': {
        'language': 'id', 'label': 'ID · Female Natural',
        'edge': 'id-ID-GadisNeural', 'rate': '+0%', 'pitch': '+0Hz',
        'elevenlabs': '21m00Tcm4TlvDq8ikWAM', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Aoede', 'google': 'id-ID-Wavenet-A', 'kokoro': 'af_heart',
    },
    'id-male-casual': {
        'language': 'id', 'label': 'ID · Male Casual',
        'edge': 'id-ID-ArdiNeural', 'rate': '+5%', 'pitch': '+1Hz',
        'elevenlabs': 'pNInz6obpgDQGcFmaJgB', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Puck', 'google': 'id-ID-Wavenet-B', 'kokoro': 'am_michael',
    },
    'id-pro-narrator': {
        'language': 'id', 'label': 'ID · Pro Narrator',
        'edge': 'id-ID-ArdiNeural', 'rate': '-3%', 'pitch': '-2Hz',
        'elevenlabs': 'VR6AewLTigWG4xSOukaG', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Charon', 'google': 'id-ID-Wavenet-C', 'kokoro': 'am_adam',
    },
    'id-energetic': {
        'language': 'id', 'label': 'ID · Energetic',
        'edge': 'id-ID-GadisNeural', 'rate': '+8%', 'pitch': '+3Hz',
        'elevenlabs': 'EXAVITQu4vr4xnSDxMaL', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Kore', 'google': 'id-ID-Wavenet-D', 'kokoro': 'af_bella',
    },
    'en-founder': {
        'language': 'en', 'label': 'EN · Founder',
        'edge': 'en-US-AndrewMultilingualNeural', 'rate': '+0%', 'pitch': '+0Hz',
        'elevenlabs': 'pNInz6obpgDQGcFmaJgB', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Charon', 'google': 'en-US-Studio-Q', 'kokoro': 'am_adam',
    },
    'en-energetic': {
        'language': 'en', 'label': 'EN · Energetic',
        'edge': 'en-US-BrianNeural', 'rate': '+8%', 'pitch': '+2Hz',
        'elevenlabs': 'TxGEqnHWrfWFTfGW9XjX', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Puck', 'google': 'en-US-Wavenet-D', 'kokoro': 'am_michael',
    },
    'en-studio-female': {
        'language': 'en', 'label': 'EN · Studio Female',
        'edge': 'en-US-AriaNeural', 'rate': '+0%', 'pitch': '+0Hz',
        'elevenlabs': '21m00Tcm4TlvDq8ikWAM', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Aoede', 'google': 'en-US-Studio-O', 'kokoro': 'af_heart',
    },
    'en-casual-female': {
        'language': 'en', 'label': 'EN · Casual Female',
        'edge': 'en-US-EmmaMultilingualNeural', 'rate': '+4%', 'pitch': '+0Hz',
        'elevenlabs': 'EXAVITQu4vr4xnSDxMaL', 'elevenlabs_model': 'eleven_multilingual_v2',
        'gemini': 'Kore', 'google': 'en-US-Wavenet-F', 'kokoro': 'af_bella',
    },
}

DEFAULT_PRESETS = {'en': 'en-studio-female', 'id': 'id-female-natural'}
SYNTH_STYLES = ('ambient', 'pulse', 'tech-launch', 'lofi-tutorial', 'hype-trend', 'cinematic', 'upbeat-short', 'minimal-corp')
SFX_KINDS = ('whoosh', 'click', 'pop', 'ding', 'rise')

_FILTER_CACHE = {}


def _ffmpeg(args, timeout=300):
    exe = shutil.which('ffmpeg')
    if not exe:
        raise RuntimeError('FFmpeg is required for audio.')
    with tempfile.TemporaryFile() as log:
        try:
            code = subprocess.run([exe, '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', *args], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=log, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            raise RuntimeError('FFmpeg audio step timed out') from None
        if code:
            log.seek(0)
            raise RuntimeError('FFmpeg audio step failed: ' + log.read()[-600:].decode(errors='replace'))


def _has_ffmpeg_filter(name):
    if name in _FILTER_CACHE:
        return _FILTER_CACHE[name]
    exe = shutil.which('ffmpeg')
    if not exe:
        _FILTER_CACHE[name] = False
        return False
    try:
        out = subprocess.run([exe, '-hide_banner', '-filters'], capture_output=True, text=True, timeout=15).stdout
        ok = bool(re.search(rf'\b{re.escape(name)}\b', out))
    except Exception:
        ok = False
    _FILTER_CACHE[name] = ok
    return ok


def seconds(path):
    exe = shutil.which('ffprobe')
    if not exe:
        raise RuntimeError('ffprobe is required for audio.')
    out = subprocess.run([exe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(path)],
                         capture_output=True, text=True, timeout=60)
    return float(json.loads(out.stdout)['format']['duration'])


def _write_wav(out_path, stereo, rate=RATE):
    import numpy as np
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo, -1.0, 1.0)
    data = (clipped * 32767).astype('<i2')
    with wave.open(str(out_path), 'wb') as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())
    return str(out_path)


# ---------------------------------------------------------------------------
# Music synthesis (offline fallback) + structured catalog
# ---------------------------------------------------------------------------

_SYNTH_PROFILES = {
    'ambient': {
        'bpm': 84, 'chords': [(57, 60, 64, 71), (53, 57, 60, 64), (48, 55, 59, 64), (55, 60, 62, 69)],
        'arp': False, 'kick': False, 'hat': False, 'warmth': 0.0, 'pluck_decay': 7.0,
    },
    'pulse': {
        'bpm': 104, 'chords': [(57, 60, 64, 71), (53, 57, 60, 64), (48, 55, 59, 64), (55, 60, 62, 69)],
        'arp': True, 'kick': True, 'hat': False, 'warmth': 0.0, 'pluck_decay': 7.0,
    },
    'tech-launch': {
        'bpm': 116, 'chords': [(62, 65, 69, 76), (58, 62, 65, 69), (53, 57, 60, 64), (60, 65, 67, 72)],
        'arp': True, 'kick': True, 'hat': True, 'warmth': 0.0, 'pluck_decay': 8.5,
    },
    'lofi-tutorial': {
        'bpm': 82, 'chords': [(60, 64, 67, 71), (57, 60, 64, 67), (53, 57, 60, 64), (55, 59, 62, 67)],
        'arp': False, 'kick': True, 'hat': True, 'warmth': 0.012, 'pluck_decay': 5.0,
    },
    'hype-trend': {
        'bpm': 126, 'chords': [(64, 67, 71, 74), (60, 64, 67, 71), (55, 59, 62, 67), (62, 66, 69, 74)],
        'arp': True, 'kick': True, 'hat': True, 'warmth': 0.0, 'pluck_decay': 11.0, 'punch': True,
    },
    'cinematic': {
        'bpm': 74, 'chords': [(57, 60, 64, 69), (53, 57, 60, 65), (48, 52, 55, 60), (55, 59, 62, 67)],
        'arp': False, 'kick': False, 'hat': False, 'warmth': 0.0, 'wide': True,
    },
    'upbeat-short': {
        'bpm': 118, 'chords': [(65, 69, 72, 76), (67, 71, 74, 76), (64, 67, 71, 74), (69, 72, 76, 79)],
        'arp': True, 'kick': True, 'hat': True, 'warmth': 0.0, 'pluck_decay': 9.5,
    },
    'minimal-corp': {
        'bpm': 98, 'chords': [(60, 64, 67, 71), (55, 59, 62, 64), (57, 60, 64, 67), (53, 57, 60, 64)],
        'arp': True, 'kick': False, 'hat': False, 'warmth': 0.0, 'pluck_decay': 6.0, 'soft_arp': True,
    },
}


def music(style, length, out_path):
    """Write a calm, loopless music bed of the requested length (WAV)."""
    import numpy as np
    profile = _SYNTH_PROFILES.get(style, _SYNTH_PROFILES['ambient'])
    n = int((length + 0.5) * RATE)
    t = np.arange(n) / RATE
    bpm = profile['bpm']
    beat = 60 / bpm
    bar = beat * 4
    chords = profile['chords']
    hz = lambda m: 440.0 * 2 ** ((m - 69) / 12)
    left = np.zeros(n)
    right = np.zeros(n)
    bars = int(length / bar) + 2
    wide = profile.get('wide', False)
    for b in range(bars):
        chord = chords[b % len(chords)]
        start = int(b * bar * RATE)
        size = int((bar + 1.2) * RATE)
        if start >= n:
            break
        tt = np.arange(min(size, n - start)) / RATE
        attack = 1.4 if wide else 0.9
        env = np.minimum(1, tt / attack) * np.minimum(1, np.maximum(0, (bar + 1.2 - tt) / 1.2))
        for i, note in enumerate(chord):
            f = hz(note)
            tone = (np.sin(2 * np.pi * f * tt)
                    + 0.35 * np.sin(2 * np.pi * f * 2.001 * tt + 0.3)
                    + 0.5 * np.sin(2 * np.pi * f * 0.5 * tt))
            if wide:
                tone += 0.25 * np.sin(2 * np.pi * f * 1.003 * tt + 1.1)
            tone *= env * (0.9 + 0.1 * np.sin(2 * np.pi * (0.13 + i * 0.05) * tt))
            pan = (0.15 + 0.7 * (i / max(1, len(chord) - 1))) if wide else (0.3 + 0.4 * (i / max(1, len(chord) - 1)))
            gain = 0.048 if profile.get('soft_arp') else 0.055
            left[start:start + len(tt)] += tone * (1 - pan) * gain
            right[start:start + len(tt)] += tone * pan * gain
        bass = np.sin(2 * np.pi * hz(chord[0] - 24) * tt) * env * (0.14 if wide else 0.11)
        left[start:start + len(tt)] += bass
        right[start:start + len(tt)] += bass

    if profile.get('arp') or profile.get('kick') or profile.get('hat'):
        step = beat / 2
        order = (0, 2, 1, 3, 2, 1, 3, 2)
        rng = np.random.default_rng(1337)
        decay = profile.get('pluck_decay', 7.0)
        arp_gain = 0.036 if profile.get('soft_arp') else 0.06
        for k in range(int(length / step) + 1):
            chord = chords[int(k * step / bar) % len(chords)]
            start = int(k * step * RATE)
            tt = np.arange(min(int(0.9 * RATE), max(0, n - start))) / RATE
            if not len(tt):
                break
            if profile.get('arp'):
                f = hz(chord[order[k % 8]] + 12)
                pluck = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * decay) * arp_gain
                pan = 0.25 if k % 2 else 0.75
                left[start:start + len(tt)] += pluck * (1 - pan)
                right[start:start + len(tt)] += pluck * pan
                echo = start + int(step * 1.5 * RATE)
                if echo + len(tt) < n:
                    left[echo:echo + len(tt)] += pluck * pan * 0.4
                    right[echo:echo + len(tt)] += pluck * (1 - pan) * 0.4
            if profile.get('kick') and k % 2 == 0:
                kt = np.arange(min(int(0.3 * RATE), n - start)) / RATE
                kick_gain = 0.21 if profile.get('punch') else (0.11 if style == 'lofi-tutorial' else 0.16)
                kick = np.sin(2 * np.pi * (48 + 70 * np.exp(-kt * 30)) * kt) * np.exp(-kt * 13) * kick_gain
                left[start:start + len(kt)] += kick
                right[start:start + len(kt)] += kick
            if profile.get('hat') and k % 2 == 1:
                ht = np.arange(min(int(0.055 * RATE), n - start)) / RATE
                noise = rng.standard_normal(len(ht))
                # simple high-pass via first difference
                hp = np.diff(noise, prepend=0.0)
                hat = hp * np.exp(-ht * 65) * (0.045 if profile.get('punch') else 0.024)
                left[start:start + len(ht)] += hat * 0.45
                right[start:start + len(ht)] += hat * 0.55

    if profile.get('warmth'):
        rng = np.random.default_rng(42)
        dust = rng.standard_normal(n) * profile['warmth']
        # gentle low-pass smoothing
        dust = np.convolve(dust, np.ones(9) / 9, mode='same')
        left += dust * 0.6
        right += dust * 0.6

    fade_in = np.minimum(1, t / 1.2)
    fade_out = np.minimum(1, np.maximum(0, (length - t) / 2.0))
    stereo = np.stack([left, right], axis=1) * (fade_in * fade_out)[:, None]
    peak = float(np.abs(stereo).max()) or 1.0
    stereo = stereo / peak * 0.7
    return _write_wav(out_path, stereo)


def load_catalog(user_music_dir=None):
    """Load `assets/audio/catalog.json` and append any user-dropped audio tracks."""
    if CATALOG_PATH.is_file():
        catalog = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
    else:
        catalog = {'version': 1, 'moods': {}, 'tracks': [], 'sfx': {}}
    tracks = []
    for entry in catalog.get('tracks') or []:
        item = dict(entry)
        rel = item.get('file')
        bundled = (AUDIO_ASSETS / rel) if rel else None
        item['bundled_path'] = str(bundled) if bundled and bundled.is_file() else None
        item['source'] = 'bundled' if item['bundled_path'] else 'synth'
        tracks.append(item)

    if user_music_dir:
        base = Path(user_music_dir)
        if base.is_dir():
            known_moods = set((catalog.get('moods') or {}).keys())
            for path in sorted(base.rglob('*')):
                if not path.is_file() or path.suffix.lower() not in AUDIO_EXTENSIONS:
                    continue
                rel_parts = path.relative_to(base).parts
                mood = rel_parts[0].lower() if len(rel_parts) > 1 and rel_parts[0].lower() in known_moods else None
                if not mood:
                    stem_low = path.stem.lower()
                    for m in known_moods:
                        if m in stem_low:
                            mood = m
                            break
                tracks.append({
                    'id': f'user-{re.sub(r"[^a-z0-9-]+", "-", path.stem.lower()).strip("-") or "track"}',
                    'title': path.stem.replace('-', ' ').replace('_', ' ').title(),
                    'mood': mood or 'ambient',
                    'bpm': (catalog.get('moods') or {}).get(mood or '', {}).get('bpm', 100),
                    'energy': (catalog.get('moods') or {}).get(mood or '', {}).get('energy', 'medium'),
                    'tags': ['user', mood] if mood else ['user'],
                    'path': str(path),
                    'source': 'user',
                    'license': 'user-supplied',
                })
    catalog['tracks'] = tracks
    return catalog


def select_music_track(style='ambient', track_id=None, tag=None, energy=None, user_music_dir=None):
    """Select the best matching music track from user files, bundled CC0 tracks, or synth profiles."""
    catalog = load_catalog(user_music_dir=user_music_dir)
    tracks = catalog.get('tracks') or []

    if track_id:
        for tr in tracks:
            if tr.get('id') == track_id or Path(tr.get('path') or tr.get('file') or '').name == track_id:
                return tr

    candidates = [tr for tr in tracks if tr.get('mood') == style]
    if tag:
        tag_low = str(tag).lower()
        tagged = [tr for tr in (candidates or tracks) if tag_low in [t.lower() for t in (tr.get('tags') or [])]]
        if tagged:
            candidates = tagged
    if energy:
        en_low = str(energy).lower()
        by_energy = [tr for tr in (candidates or tracks) if str(tr.get('energy') or '').lower() == en_low]
        if by_energy:
            candidates = by_energy

    # Prefer user-dropped files, then bundled CC0 files, then built-in synth catalog entries
    for source in ('user', 'bundled', 'synth'):
        for tr in candidates:
            if tr.get('source') == source:
                return tr

    synth_style = style if style in SYNTH_STYLES else 'ambient'
    mood_info = (catalog.get('moods') or {}).get(synth_style) or {}
    return {
        'id': f'synth-{synth_style}',
        'title': mood_info.get('label') or synth_style.title(),
        'mood': synth_style,
        'bpm': mood_info.get('bpm', 84 if synth_style == 'ambient' else 104),
        'energy': mood_info.get('energy', 'low' if synth_style == 'ambient' else 'medium'),
        'tags': mood_info.get('tags') or [synth_style],
        'synth_profile': synth_style,
        'source': 'synth',
        'license': 'CC0-1.0',
    }


def download_music_pack(dest_dir, entries):
    """Download optional royalty-free audio pack entries through the SSRF-safe downloader.

    entries: list of dicts with {'url', 'mood', 'id'?, 'title'?, 'license'?, 'attribution'?}.
    """
    from . import render
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for entry in entries or []:
        if not isinstance(entry, dict) or not entry.get('url'):
            continue
        mood = re.sub(r'[^a-z0-9-]+', '-', str(entry.get('mood') or 'ambient').lower()).strip('-') or 'ambient'
        tid = re.sub(r'[^a-z0-9-]+', '-', str(entry.get('id') or entry.get('title') or 'track').lower()).strip('-') or 'track'
        url = str(entry['url'])
        ext = Path(url.split('?', 1)[0]).suffix.lower()
        if ext not in AUDIO_EXTENSIONS:
            ext = '.mp3'
        target = dest_dir / mood / f'{tid}{ext}'
        info = render.safe_download(url, target, allowed_mimes=AUDIO_MIMES, max_bytes=MAX_PACK_TRACK_BYTES)
        saved.append({
            'id': tid, 'mood': mood, 'title': entry.get('title') or tid,
            'path': info['path'], 'bytes': info['bytes'], 'content_type': info['content_type'],
            'license': entry.get('license') or 'CC0-1.0', 'attribution': entry.get('attribution') or '',
            'url': info['url'],
        })
    manifest = dest_dir / 'pack-manifest.json'
    manifest.write_text(json.dumps({'tracks': saved}, ensure_ascii=False, indent=2), encoding='utf-8')
    return saved


# ---------------------------------------------------------------------------
# Lightweight SFX Engine (bundled CC0 WAVs + deterministic numpy synthesis)
# ---------------------------------------------------------------------------

def _synth_sfx_array(kind):
    """Return stereo float64 array in [-1, 1] at RATE Hz for one SFX kind."""
    import numpy as np
    rng = np.random.default_rng({'whoosh': 11, 'click': 22, 'pop': 33, 'ding': 44, 'rise': 55}.get(kind, 99))

    if kind == 'click':
        n = int(0.08 * RATE)
        t = np.arange(n) / RATE
        # Crisp tactile UI click: bright high transient + short low-mid thump
        body = np.sin(2 * np.pi * (240 + 480 * np.exp(-t * 140)) * t) * np.exp(-t * 85) * 0.55
        snap = np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 260) * 0.45
        tick = np.diff(rng.standard_normal(n), prepend=0.0) * np.exp(-t * 220) * 0.28
        sig = body + snap + tick
        stereo = np.stack([sig * 0.98, sig * 1.0], axis=1)
    elif kind == 'pop':
        n = int(0.12 * RATE)
        t = np.arange(n) / RATE
        # Clean upward bubble pop
        freq = 280 + 420 * (1 - np.exp(-t * 45))
        phase = 2 * np.pi * np.cumsum(freq) / RATE
        env = np.minimum(1, t / 0.004) * np.exp(-t * 38)
        sig = (np.sin(phase) + 0.25 * np.sin(2 * phase)) * env * 0.75
        stereo = np.stack([sig, sig * 0.96], axis=1)
    elif kind == 'ding':
        n = int(0.48 * RATE)
        t = np.arange(n) / RATE
        # Clean bright bell harmonic chime for stats reveals
        env = np.minimum(1, t / 0.005)
        sig = (0.55 * np.sin(2 * np.pi * 880 * t) * np.exp(-t * 7.5)
               + 0.30 * np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 11.0)
               + 0.15 * np.sin(2 * np.pi * 2637 * t) * np.exp(-t * 15.0)) * env
        stereo = np.stack([sig * 0.94, sig * 1.0], axis=1)
    elif kind == 'whoosh':
        n = int(0.36 * RATE)
        t = np.arange(n) / RATE
        # Smooth air whoosh with stereo pan sweep
        raw = rng.standard_normal(n)
        # band-shape with moving-average smooth minus wider average
        smooth1 = np.convolve(raw, np.ones(14) / 14, mode='same')
        smooth2 = np.convolve(raw, np.ones(64) / 64, mode='same')
        band = (smooth1 - smooth2) * 3.0
        p = t / (n / RATE)
        env = np.sin(np.pi * p) ** 1.6
        tone = np.sin(2 * np.pi * (160 + 420 * np.sin(np.pi * p)) * t) * 0.14
        sig = (band + tone) * env
        pan = 0.2 + 0.6 * p
        stereo = np.stack([sig * (1 - pan), sig * pan], axis=1)
    elif kind == 'rise':
        n = int(0.60 * RATE)
        t = np.arange(n) / RATE
        p = t / (n / RATE)
        # Shimmering upward harmonic swell
        freq = 220 * (2 ** (1.25 * p))
        phase = 2 * np.pi * np.cumsum(freq) / RATE
        env = (p ** 1.4) * np.minimum(1, (1 - p) * 10)
        shimmer = (np.sin(phase) + 0.4 * np.sin(1.5 * phase) + 0.25 * np.sin(2 * phase)) * 0.42
        air = np.convolve(rng.standard_normal(n), np.ones(12) / 12, mode='same') * 0.55
        sig = (shimmer + air) * env
        stereo = np.stack([sig * (0.85 + 0.15 * np.sin(p * 6)), sig * (0.85 - 0.15 * np.sin(p * 6))], axis=1)
    else:
        raise ValueError(f'Unknown SFX kind: {kind!r}. Choose from {", ".join(SFX_KINDS)}')

    peak = float(np.abs(stereo).max()) or 1.0
    return stereo / peak * 0.85


def synthesize_sfx(kind, out_path):
    """Synthesize a single SFX WAV deterministically."""
    return _write_wav(out_path, _synth_sfx_array(kind))


def generate_bundled_sfx(target_dir=SFX_DIR):
    """Ensure all 5 bundled CC0 SFX WAV files exist on disk."""
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for kind in SFX_KINDS:
        out = target_dir / f'{kind}.wav'
        synthesize_sfx(kind, out)
        paths[kind] = str(out)
    return paths


def _load_sfx_samples(kind):
    import numpy as np
    path = SFX_DIR / f'{kind}.wav'
    if path.is_file():
        try:
            with wave.open(str(path), 'rb') as wf:
                if wf.getnchannels() == 2 and wf.getsampwidth() == 2 and wf.getframerate() == RATE:
                    raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2').astype(np.float64) / 32767.0
                    return raw.reshape(-1, 2)
        except Exception:
            pass
    return _synth_sfx_array(kind)


def collect_sfx_events(project):
    """Derive automatic SFX cues from transitions, cursor clicks, and stat reveals."""
    events = []
    assets = project.get('assets') or {}
    start = 0.0
    for idx, scene in enumerate(project.get('scenes') or []):
        dur = float(scene.get('duration') or 0)
        kind = scene.get('type')
        trans = scene.get('transition') or 'fade'
        if idx > 0 and trans != 'none':
            if trans in ('slide', 'wipe'):
                events.append({'t': max(0.0, start - 0.12), 'kind': 'whoosh', 'gain': 0.36})
            elif trans == 'zoom':
                events.append({'t': max(0.0, start - 0.22), 'kind': 'rise', 'gain': 0.30})
            elif trans == 'fade':
                events.append({'t': start + 0.04, 'kind': 'pop', 'gain': 0.20})

        if kind == 'showcase' and scene.get('cursor'):
            click_at = 2.25  # matches player.js cAt(1.25) + cDur(1.0)
            if click_at < dur - 0.1:
                events.append({'t': round(start + click_at, 3), 'kind': 'click', 'gain': 0.45})

        elif kind == 'screen':
            meta = assets.get(scene.get('clip')) or {}
            log = (meta.get('events') or {}).get('events') or []
            if log:
                trim = scene.get('trim') or {}
                clip_len = float(meta.get('duration') or dur)
                t0 = float(trim.get('start', 0))
                t1 = float(trim.get('end', clip_len))
                speed = float(scene.get('speed') or 1.0)
                clicks = [e for e in log if e.get('type') == 'click' and t0 <= float(e.get('t', -1)) <= t1][:16]
                for ev in clicks:
                    local_t = (float(ev['t']) - t0) / speed
                    if 0.05 <= local_t < dur - 0.05:
                        events.append({'t': round(start + local_t, 3), 'kind': 'click', 'gain': 0.42})

        elif kind == 'stats':
            items = (scene.get('items') or [])[:4]
            for i in range(len(items)):
                at = 0.75 + i * 0.22
                if at < dur - 0.1:
                    events.append({'t': round(start + at, 3), 'kind': 'ding', 'gain': 0.24})

        elif kind == 'news_card':
            if 0.85 < dur - 0.1:
                events.append({'t': round(start + 0.85, 3), 'kind': 'pop', 'gain': 0.26})

        start += dur

    events.sort(key=lambda e: e['t'])
    return events[:48]


def render_sfx_track(events, length, out_path):
    """Mix all SFX cues sample-accurately into one stereo WAV of exact length."""
    import numpy as np
    n = max(1, int(round(length * RATE)))
    buf = np.zeros((n, 2), dtype=np.float64)
    cache = {}
    for ev in events:
        kind = ev.get('kind')
        if kind not in SFX_KINDS:
            continue
        if kind not in cache:
            cache[kind] = _load_sfx_samples(kind)
        samples = cache[kind]
        idx = int(round(max(0.0, float(ev.get('t', 0))) * RATE))
        if idx >= n:
            continue
        end = min(n, idx + len(samples))
        gain = float(ev.get('gain', 0.35))
        buf[idx:end] += samples[:end - idx] * gain
    # Soft saturation to prevent harsh clipping when SFX overlap
    buf = np.tanh(buf)
    return _write_wav(out_path, buf)


# ---------------------------------------------------------------------------
# Word-level timing helpers
# ---------------------------------------------------------------------------

def estimate_word_timings(text, duration):
    """Proportional fallback word timings weighted by length and punctuation pauses."""
    clean = str(text or '').replace('*', '').strip()
    tokens = [tok for tok in re.split(r'\s+', clean) if tok]
    duration = max(0.0, float(duration or 0))
    if not tokens or duration <= 0:
        return []
    weights = []
    for tok in tokens:
        alnum = sum(1 for c in tok if c.isalnum())
        w = max(2.0, float(alnum))
        if tok.endswith((',', ';', ':')):
            w += 1.6
        elif tok.endswith(('.', '!', '?')):
            w += 3.0
        weights.append(w)
    total_w = sum(weights) or 1.0
    pad = min(0.04, duration * 0.05)
    usable = max(0.02, duration - 2 * pad)
    out = []
    cursor = pad
    for tok, w in zip(tokens, weights):
        span = usable * (w / total_w)
        start = round(cursor, 3)
        end = round(min(duration, cursor + span), 3)
        if end <= start:
            end = round(min(duration, start + 0.01), 3)
        out.append({'word': tok, 'start': start, 'end': end})
        cursor += span
    return out


def parse_edge_word_boundaries(boundaries, text, duration):
    """Normalize Edge TTS WordBoundary events (100ns ticks or seconds) into word timings."""
    duration = max(0.0, float(duration or 0))
    out = []
    for item in boundaries or []:
        if not isinstance(item, dict):
            continue
        word = str(item.get('text') or item.get('word') or '').strip()
        if not word:
            continue
        if 'offset' in item and 'duration' in item:
            # Edge TTS reports 100-nanosecond ticks (1e-7 s)
            raw_off = float(item['offset'])
            raw_dur = float(item['duration'])
            start = raw_off / 10_000_000.0
            end = (raw_off + raw_dur) / 10_000_000.0
        elif 'start' in item and 'end' in item:
            start = float(item['start'])
            end = float(item['end'])
        else:
            continue
        start = max(0.0, start)
        if duration > 0:
            start = min(start, max(0.0, duration - 0.01))
            end = min(duration, max(start + 0.01, end))
        else:
            end = max(start + 0.01, end)
        out.append({'word': word, 'start': round(start, 3), 'end': round(end, 3)})
    if not out:
        return estimate_word_timings(text, duration), 'proportional'
    return out, 'word_boundary'


def words_from_char_alignment(alignment, duration=None):
    """Convert ElevenLabs character alignment arrays into word-level timings."""
    if not isinstance(alignment, dict):
        return []
    chars = alignment.get('characters') or []
    starts = alignment.get('character_start_times_seconds') or []
    ends = alignment.get('character_end_times_seconds') or []
    n = min(len(chars), len(starts), len(ends))
    if n == 0:
        return []
    words = []
    buf, w_start, w_end = [], None, None
    for i in range(n):
        ch = str(chars[i])
        if ch.isspace():
            if buf:
                words.append({'word': ''.join(buf), 'start': round(w_start, 3), 'end': round(max(w_start + 0.01, w_end), 3)})
                buf, w_start, w_end = [], None, None
        else:
            if w_start is None:
                w_start = float(starts[i])
            w_end = float(ends[i])
            buf.append(ch)
    if buf:
        end_v = max(w_start + 0.01, w_end)
        if duration is not None and duration > 0:
            end_v = min(float(duration), end_v)
        words.append({'word': ''.join(buf), 'start': round(w_start, 3), 'end': round(end_v, 3)})
    return words


def save_word_timings(out_path, scene_id, text, duration, words, provider='', voice='', source=''):
    """Save `<scene>_words.json` alongside audio for animated captions."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        'scene_id': scene_id,
        'text': text,
        'duration': round(float(duration or 0), 3),
        'offset': 0.35,
        'provider': provider,
        'voice': voice,
        'source': source,
        'words': words,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    return str(out_path)


# ---------------------------------------------------------------------------
# Multi-provider TTS router
# ---------------------------------------------------------------------------

def resolve_voice(voice=None, language=None, provider=None, rate=None, pitch=None):
    """Resolve a voice preset, raw voice id, language and provider into concrete TTS parameters."""
    preset_id = None
    raw_name = None
    explicit_provider = provider
    explicit_rate = rate
    explicit_pitch = pitch

    if isinstance(voice, dict):
        if voice.get('preset'):
            preset_id = str(voice['preset']).strip().lower()
        if voice.get('name'):
            raw_name = str(voice['name']).strip()
            if not preset_id and raw_name.lower() in VOICE_PRESETS:
                preset_id = raw_name.lower()
                raw_name = None
        if not explicit_provider and voice.get('provider'):
            explicit_provider = str(voice['provider']).strip().lower()
        if not explicit_rate and voice.get('rate'):
            explicit_rate = str(voice['rate']).strip()
        if not explicit_pitch and voice.get('pitch'):
            explicit_pitch = str(voice['pitch']).strip()
    elif isinstance(voice, str) and voice.strip():
        s = voice.strip()
        if s.lower() in VOICE_PRESETS:
            preset_id = s.lower()
        else:
            raw_name = s

    lang = str(language or '').strip().lower() or None
    if not preset_id:
        if raw_name and re.match(r'^id-', raw_name, re.I):
            lang = lang or 'id'
        preset_id = DEFAULT_PRESETS.get(lang or 'en', 'en-studio-female')

    preset = VOICE_PRESETS.get(preset_id, VOICE_PRESETS['en-studio-female'])
    lang = lang or preset['language']

    env_provider = (os.environ.get('IDEACUT_TTS_PROVIDER') or '').strip().lower()
    chosen_provider = explicit_provider or (env_provider if env_provider in ('edge', 'elevenlabs', 'gemini', 'google', 'kokoro', 'hermes') else 'auto')

    final_rate = explicit_rate or preset.get('rate', '+0%')
    final_pitch = explicit_pitch or preset.get('pitch', '+0Hz')

    voices_by_provider = {
        'edge': raw_name if (raw_name and re.fullmatch(r'[a-z]{2,3}-[A-Za-z]{2,4}-[A-Za-z]+Neural', raw_name)) else preset['edge'],
        'elevenlabs': raw_name or preset['elevenlabs'],
        'gemini': raw_name or preset['gemini'],
        'google': raw_name or preset['google'],
        'kokoro': raw_name or preset['kokoro'],
        'hermes': raw_name or preset['edge'],
    }
    return {
        'preset': preset_id,
        'language': lang,
        'provider': chosen_provider,
        'rate': final_rate,
        'pitch': final_pitch,
        'raw_name': raw_name,
        'voices': voices_by_provider,
        'elevenlabs_model': preset.get('elevenlabs_model', 'eleven_multilingual_v2'),
    }


def _get_secret(name, default=None):
    """Read a credential through Hermes's profile-scoped secret store when available."""
    try:
        from agent.secret_scope import get_secret
    except ImportError:
        return os.environ.get(name, default)
    return get_secret(name, default)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse HTTP redirects on keyed vendor API calls so API keys cannot leak across redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url, code, f'Redirects are refused for keyed TTS API calls (HTTP {code})', headers, fp
        )


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def provider_chain(preferred='auto'):
    """Ordered TTS providers to attempt, defaulting to keyless Edge TTS with graceful fallbacks."""
    preferred = (preferred or 'auto').strip().lower()
    available_byok = []
    if _get_secret('ELEVENLABS_API_KEY'):
        available_byok.append('elevenlabs')
    if _get_secret('GEMINI_API_KEY'):
        available_byok.append('gemini')
    if _get_secret('GOOGLE_TTS_API_KEY'):
        available_byok.append('google')

    order = []
    if preferred != 'auto':
        order.append(preferred)
    order.append('edge')
    order.extend(available_byok)
    order.extend(['kokoro', 'hermes'])

    seen, out = set(), []
    for p in order:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _run_coro(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _edge_voice(language, voice):
    """Return an Edge neural voice name for compatibility with v1.2 callers."""
    spec = resolve_voice(voice=voice, language=language)
    return spec['voices']['edge']


def _speak_edge(text, raw_path, voice_id, rate='+0%', pitch='+0Hz'):
    import edge_tts

    async def _run():
        last_err = None
        for attempt in range(2):
            try:
                try:
                    comm = edge_tts.Communicate(text, voice_id, rate=rate, pitch=pitch, boundary='WordBoundary')
                except TypeError:
                    # Older edge-tts versions without the boundary kwarg
                    comm = edge_tts.Communicate(text, voice_id, rate=rate, pitch=pitch)
                boundaries = []
                audio_chunks = bytearray()
                async for chunk in comm.stream():
                    ctype = chunk.get('type')
                    if ctype == 'audio' and chunk.get('data'):
                        audio_chunks.extend(chunk['data'])
                    elif ctype == 'WordBoundary':
                        boundaries.append({
                            'text': chunk.get('text', ''),
                            'offset': chunk.get('offset', 0),
                            'duration': chunk.get('duration', 0),
                        })
                if not audio_chunks:
                    raise RuntimeError('Edge TTS returned no audio bytes')
                Path(raw_path).write_bytes(bytes(audio_chunks))
                return boundaries
            except Exception as exc:
                last_err = exc
                if attempt == 0:
                    await asyncio.sleep(0.4)
        raise last_err

    boundaries = _run_coro(asyncio.wait_for(_run(), timeout=90))
    return Path(raw_path), boundaries


def _speak_elevenlabs(text, raw_path, voice_id, model_id='eleven_multilingual_v2'):
    api_key = _get_secret('ELEVENLABS_API_KEY')
    if not api_key:
        raise RuntimeError('ELEVENLABS_API_KEY is not set')
    safe_voice = re.sub(r'[^A-Za-z0-9_-]', '', str(voice_id or ''))
    if not safe_voice:
        raise RuntimeError('Invalid ElevenLabs voice_id')
    url = f'https://api.elevenlabs.io/v1/text-to-speech/{safe_voice}/with-timestamps'
    body = json.dumps({
        'text': text,
        'model_id': model_id,
        'voice_settings': {'stability': 0.5, 'similarity_boost': 0.75},
    }).encode('utf-8')
    req = urllib.request.Request(url, data=body, method='POST', headers={
        'xi-api-key': api_key,
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    })
    with _NO_REDIRECT_OPENER.open(req, timeout=60) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    audio_b64 = data.get('audio_base64')
    if not audio_b64:
        raise RuntimeError('ElevenLabs response missing audio_base64')
    Path(raw_path).write_bytes(base64.b64decode(audio_b64))
    return Path(raw_path), data.get('alignment')


def _speak_gemini(text, raw_path, voice_id):
    api_key = _get_secret('GEMINI_API_KEY')
    if not api_key:
        raise RuntimeError('GEMINI_API_KEY is not set')
    model_name = os.environ.get('IDEACUT_GEMINI_TTS_MODEL') or 'gemini-2.5-flash-preview-tts'
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent'
    body = json.dumps({
        'contents': [{'parts': [{'text': text}]}],
        'generationConfig': {
            'responseModalities': ['AUDIO'],
            'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': voice_id or 'Aoede'}}},
        },
    }).encode('utf-8')
    req = urllib.request.Request(url, data=body, method='POST', headers={
        'x-goog-api-key': api_key,
        'Content-Type': 'application/json',
    })
    with _NO_REDIRECT_OPENER.open(req, timeout=60) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    parts = (((data.get('candidates') or [{}])[0]).get('content') or {}).get('parts') or []
    inline = next((p.get('inlineData') for p in parts if isinstance(p, dict) and p.get('inlineData')), None)
    if not inline or not inline.get('data'):
        raise RuntimeError('Gemini TTS returned no audio data')
    raw_bytes = base64.b64decode(inline['data'])
    mime = str(inline.get('mimeType') or '').lower()
    raw_path = Path(raw_path)
    if 'l16' in mime or 'pcm' in mime:
        m = re.search(r'rate=(\d+)', mime)
        sr = int(m.group(1)) if m else 24000
        wav_path = raw_path.with_suffix('.pcm.wav')
        with wave.open(str(wav_path), 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(raw_bytes)
        return wav_path, None
    raw_path.write_bytes(raw_bytes)
    return raw_path, None


def _rate_to_float(rate_str):
    m = re.fullmatch(r'([+-]?\d{1,3})%', str(rate_str or '+0%').strip())
    pct = int(m.group(1)) if m else 0
    return max(0.5, min(2.0, 1.0 + pct / 100.0))


def _pitch_to_semitones(pitch_str):
    m = re.fullmatch(r'([+-]?\d{1,2})Hz', str(pitch_str or '+0Hz').strip(), re.I)
    hz = int(m.group(1)) if m else 0
    return max(-12.0, min(12.0, hz / 5.0))


def _speak_google(text, raw_path, voice_id, language='en', rate='+0%', pitch='+0Hz'):
    api_key = _get_secret('GOOGLE_TTS_API_KEY')
    if not api_key:
        raise RuntimeError('GOOGLE_TTS_API_KEY is not set')
    lang_code = 'id-ID' if language == 'id' else 'en-US'
    url = 'https://texttospeech.googleapis.com/v1/text:synthesize'
    body = json.dumps({
        'input': {'text': text},
        'voice': {'languageCode': lang_code, 'name': voice_id},
        'audioConfig': {
            'audioEncoding': 'MP3',
            'speakingRate': _rate_to_float(rate),
            'pitch': _pitch_to_semitones(pitch),
        },
    }).encode('utf-8')
    req = urllib.request.Request(url, data=body, method='POST', headers={
        'X-Goog-Api-Key': api_key,
        'Content-Type': 'application/json',
    })
    with _NO_REDIRECT_OPENER.open(req, timeout=60) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    content = data.get('audioContent')
    if not content:
        raise RuntimeError('Google TTS response missing audioContent')
    Path(raw_path).write_bytes(base64.b64decode(content))
    return Path(raw_path), None


def _speak_kokoro(text, raw_path, voice_id, language='en'):
    import numpy as np
    raw_wav = Path(raw_path).with_suffix('.kokoro.wav')
    try:
        kokoro_mod = importlib.import_module('kokoro')
        KPipeline = getattr(kokoro_mod, 'KPipeline')
        lang_code = 'a' if language == 'en' else 'a'
        pipe = KPipeline(lang_code=lang_code)
        chunks = [audio for _, _, audio in pipe(text, voice=voice_id or 'af_heart')]
        if not chunks:
            raise RuntimeError('Kokoro produced empty audio')
        mono = np.concatenate([np.asarray(c, dtype=np.float32) for c in chunks])
        stereo = np.stack([mono, mono], axis=1)
        _write_wav(raw_wav, stereo, rate=24000)
        return raw_wav, None
    except ImportError:
        raise RuntimeError('kokoro is not installed') from None


def _speak_hermes(text, raw_path, voice_id=None):
    try:
        from tools.tts_tool import text_to_speech_tool
    except ImportError:
        raise RuntimeError('Hermes TTS module not available') from None
    res_raw = text_to_speech_tool(text, output_path=str(raw_path), voice_id=voice_id) if voice_id else text_to_speech_tool(text, output_path=str(raw_path))
    result = json.loads(res_raw)
    if not result.get('success'):
        raise RuntimeError(result.get('error') or 'Hermes TTS provider failed')
    produced = Path((result.get('file_paths') or [result.get('file_path')])[0])
    return produced, None


def speak_with_timings(text, out_path, voice=None, language=None, provider=None, rate=None, pitch=None,
                       words_out=None, scene_id=''):
    """Narrate one line via the multi-provider router and return audio length + word timings."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    spec = resolve_voice(voice=voice, language=language, provider=provider, rate=rate, pitch=pitch)
    chain = provider_chain(spec['provider'])
    errors = []

    for prov in chain:
        raw = out_path.with_suffix(f'.{prov}.src')
        produced = None
        try:
            vid = spec['voices'].get(prov)
            boundaries = None
            alignment = None
            if prov == 'edge':
                produced, boundaries = _speak_edge(text, raw.with_suffix('.mp3'), vid, rate=spec['rate'], pitch=spec['pitch'])
            elif prov == 'elevenlabs':
                produced, alignment = _speak_elevenlabs(text, raw.with_suffix('.mp3'), vid, model_id=spec['elevenlabs_model'])
            elif prov == 'gemini':
                produced, _ = _speak_gemini(text, raw.with_suffix('.bin'), vid)
            elif prov == 'google':
                produced, _ = _speak_google(text, raw.with_suffix('.mp3'), vid, language=spec['language'],
                                            rate=spec['rate'], pitch=spec['pitch'])
            elif prov == 'kokoro':
                produced, _ = _speak_kokoro(text, raw.with_suffix('.wav'), vid, language=spec['language'])
            elif prov == 'hermes':
                produced, _ = _speak_hermes(text, raw.with_suffix('.mp3'), voice_id=vid)
            else:
                continue

            _ffmpeg(['-i', str(produced), '-ar', str(RATE), '-ac', '2', str(out_path)])
            dur = seconds(out_path)

            if boundaries is not None:
                words, source = parse_edge_word_boundaries(boundaries, text, dur)
            elif alignment is not None:
                words = words_from_char_alignment(alignment, dur)
                source = 'alignment' if words else 'proportional'
                if not words:
                    words = estimate_word_timings(text, dur)
            else:
                words = estimate_word_timings(text, dur)
                source = 'proportional'

            words_file = None
            if words_out:
                save_word_timings(words_out, scene_id=scene_id, text=text, duration=dur,
                                  words=words, provider=prov, voice=str(vid or ''), source=source)
                words_file = Path(words_out).name

            return {
                'seconds': dur,
                'words': words,
                'provider': prov,
                'voice': str(vid or ''),
                'preset': spec['preset'],
                'source': source,
                'words_file': words_file,
            }
        except Exception as exc:
            errors.append(f'{prov}: {exc}')
        finally:
            for leftover in {raw, raw.with_suffix('.mp3'), raw.with_suffix('.wav'), raw.with_suffix('.bin'),
                             raw.with_suffix('.pcm.wav'), raw.with_suffix('.kokoro.wav'), produced}:
                if leftover and leftover != out_path:
                    try:
                        Path(leftover).unlink(missing_ok=True)
                    except OSError:
                        pass

    raise RuntimeError('Voice-over unavailable: ' + '; '.join(errors[-3:])) from None


def speak(text, out_path, voice=None, language=None, **kwargs):
    """Narrate one line and return clip length in seconds (v1.2 compatible)."""
    info = speak_with_timings(text, out_path, voice=voice, language=language, **kwargs)
    return info['seconds']


def narrate(project, audio_dir, progress=lambda message: None):
    """Make sure every narrated scene has a WAV clip and `<scene>_words.json`."""
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    voice_cfg = project.get('voice') or {}
    language = project.get('language')
    spec = resolve_voice(voice=voice_cfg, language=language)
    known = project.get('narration_audio') or {}
    out = {}
    lines = [s for s in project['scenes'] if s.get('narration')]
    for i, scene in enumerate(lines):
        sid = scene['id']
        key_src = f'{spec["provider"]}|{spec["language"]}|{spec["preset"]}|{spec["raw_name"]}|{spec["rate"]}|{spec["pitch"]}|{scene["narration"]}'
        key = hashlib.sha256(key_src.encode('utf-8')).hexdigest()[:16]
        words_path = audio_dir / f'{sid}_words.json'
        old = known.get(sid)
        if old and old.get('hash') == key and (audio_dir / old['file']).is_file():
            entry = dict(old)
            if not words_path.is_file():
                words = entry.get('words') or estimate_word_timings(scene['narration'], entry.get('seconds', 0))
                save_word_timings(words_path, sid, scene['narration'], entry.get('seconds', 0), words,
                                  provider=entry.get('provider', ''), voice=entry.get('voice', ''), source='cached')
                entry['words'] = words
                entry['words_file'] = words_path.name
            elif not entry.get('words'):
                try:
                    entry['words'] = json.loads(words_path.read_text(encoding='utf-8')).get('words') or []
                except Exception:
                    entry['words'] = estimate_word_timings(scene['narration'], entry.get('seconds', 0))
                entry['words_file'] = words_path.name
            out[sid] = entry
            continue
        progress(f'Recording voice-over {i + 1}/{len(lines)}…')
        name = f'voice-{key}.wav'
        info = speak_with_timings(
            scene['narration'],
            audio_dir / name,
            voice=voice_cfg,
            language=language,
            words_out=words_path,
            scene_id=sid,
        )
        out[sid] = {
            'file': name,
            'seconds': round(info['seconds'], 2),
            'hash': key,
            'words_file': info['words_file'],
            'words': info['words'],
            'provider': info['provider'],
            'voice': info['voice'],
        }
    return out


# ---------------------------------------------------------------------------
# Auto-ducking and final soundtrack mix
# ---------------------------------------------------------------------------

def build_ducking_filter(bed_label, voice_labels, total, windows, use_sidechain=None):
    """Build FFmpeg filter fragments that smoothly duck music under narration.

    Returns (filter_steps, final_bed_label, final_voice_label).
    """
    steps = []
    if not voice_labels:
        return steps, bed_label, None

    if use_sidechain is None:
        use_sidechain = _has_ffmpeg_filter('sidechaincompress')

    if len(voice_labels) == 1:
        vox_combined = voice_labels[0]
    else:
        steps.append(f'{"".join(voice_labels)}amix=inputs={len(voice_labels)}:duration=longest:normalize=0[vox_raw]')
        vox_combined = '[vox_raw]'

    if use_sidechain:
        steps.append(f'{vox_combined}apad=whole_dur={total:.3f},atrim=duration={total:.3f},asplit=2[vox_mix][vox_sc]')
        steps.append(f'{bed_label}[vox_sc]sidechaincompress=threshold=0.015:ratio=5:attack=60:release=420:makeup=1[bed_duck]')
        return steps, '[bed_duck]', '[vox_mix]'

    # Fallback: smooth volume envelope ducking using narration windows
    expr = '+'.join(f'between(t,{max(0.0, a - 0.25):.2f},{b + 0.3:.2f})' for a, b in windows)
    steps.append(f"{bed_label}volume='1-0.62*min(1,{expr})':eval=frame[bed_duck]")
    return steps, '[bed_duck]', vox_combined


def track(project, audio_dir, out_path, user_music_dir=None):
    """Mix music (with auto-ducking), narration, and optional SFX into one exact-length WAV."""
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    total = sum(s['duration'] for s in project['scenes'])
    settings = project.get('music') or {}
    style = settings.get('style', 'ambient')
    clips = project.get('narration_audio') or {} if (project.get('voice') or {}).get('enabled') else {}

    inputs, filters, voice_labels, mix_labels, windows = [], [], [], [], []
    input_idx = 0

    start = 0.0
    for scene in project['scenes']:
        clip = clips.get(scene['id'])
        if clip and scene.get('narration') and (audio_dir / clip['file']).is_file():
            inputs += ['-i', str(audio_dir / clip['file'])]
            at = start + 0.35
            label = f'[v{len(voice_labels)}]'
            filters.append(f'[{input_idx}:a]aresample={RATE},aformat=channel_layouts=stereo,adelay={int(at * 1000)}:all=1{label}')
            voice_labels.append(label)
            windows.append((at, at + clip['seconds']))
            input_idx += 1
        start += scene['duration']

    bed_label = None
    if style != 'none':
        loop_file = False
        if style == 'file' and settings.get('file') and (audio_dir / settings['file']).is_file():
            bed = audio_dir / settings['file']
            loop_file = True
        else:
            selected = select_music_track(style=style, track_id=settings.get('track'), user_music_dir=user_music_dir)
            if selected.get('source') == 'user' and selected.get('path') and Path(selected['path']).is_file():
                bed = Path(selected['path'])
                loop_file = True
            elif selected.get('source') == 'bundled' and selected.get('bundled_path') and Path(selected['bundled_path']).is_file():
                bed = Path(selected['bundled_path'])
                loop_file = True
            else:
                synth_style = selected.get('synth_profile') or (style if style in SYNTH_STYLES else 'ambient')
                bed = audio_dir / f'music-{synth_style}-{int(total * 10)}.wav'
                if not bed.is_file():
                    music(synth_style, total, bed)
        inputs += ['-protocol_whitelist', 'file', '-stream_loop', '-1', '-i', str(bed)] if loop_file else ['-i', str(bed)]
        volume = float(settings.get('volume', 0.5))
        chain = f'[{input_idx}:a]aresample={RATE},aformat=channel_layouts=stereo,atrim=duration={total:.3f},volume={volume}'
        if loop_file:
            chain += f',afade=t=in:d=1,afade=t=out:st={max(0, total - 2):.3f}:d=2'
        filters.append(chain + '[bed]')
        bed_label = '[bed]'
        input_idx += 1

    # Optional SFX layer
    sfx_label = None
    if project.get('sfx'):
        sfx_events = collect_sfx_events(project)
        if sfx_events:
            sfx_path = audio_dir / 'sfx-mix.wav'
            render_sfx_track(sfx_events, total, sfx_path)
            inputs += ['-i', str(sfx_path)]
            filters.append(f'[{input_idx}:a]aresample={RATE},aformat=channel_layouts=stereo,atrim=duration={total:.3f}[sfx]')
            sfx_label = '[sfx]'
            input_idx += 1

    if bed_label and voice_labels:
        duck_steps, final_bed, final_vox = build_ducking_filter(bed_label, voice_labels, total, windows)
        filters.extend(duck_steps)
        mix_labels.extend([final_vox, final_bed])
    else:
        if voice_labels:
            mix_labels.extend(voice_labels)
        if bed_label:
            mix_labels.append(bed_label)

    if sfx_label:
        mix_labels.append(sfx_label)

    if not mix_labels:
        return None

    # one silent input of exactly the video's length sets the duration of the mix
    silence = input_idx
    inputs += ['-f', 'lavfi', '-t', f'{total:.3f}', '-i', f'anullsrc=r={RATE}:cl=stereo']
    filters.append(f'[{silence}:a]{"".join(mix_labels)}amix=inputs={len(mix_labels) + 1}:duration=first:normalize=0,alimiter=limit=0.95[out]')
    _ffmpeg([*inputs, '-filter_complex', ';'.join(filters), '-map', '[out]', '-t', f'{total:.3f}', '-ar', str(RATE), '-ac', '2', str(out_path)], timeout=120)
    size = Path(out_path).stat().st_size
    if size > MAX_MIX_BYTES:
        Path(out_path).unlink(missing_ok=True)
        raise RuntimeError('the mixed soundtrack exceeded the size limit, so the export was stopped')
    return str(out_path)


if __name__ == '__main__':
    # Helper CLI: `python sound.py gen-sfx` or `python sound.py catalog`
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'catalog'
    if cmd == 'gen-sfx':
        print(json.dumps(generate_bundled_sfx(), indent=2))
    elif cmd == 'catalog':
        print(json.dumps(load_catalog(), indent=2))
    else:
        print('Usage: python sound.py [gen-sfx|catalog]')
