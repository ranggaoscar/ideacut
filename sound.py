"""Sound: a generated music bed, optional narration, and the final mix.

The music is synthesized locally (no downloads, no licence questions). Narration
goes through the Hermes text-to-speech tool, i.e. the provider the user already
configured; that is the only step that sends text off the machine.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

RATE = 44100
# a 10-minute stereo WAV is ~110 MB; anything beyond this means something went wrong
MAX_MIX_BYTES = 256 * 1024 * 1024


def _ffmpeg(args, timeout=300):
    exe = shutil.which('ffmpeg')
    if not exe:
        raise RuntimeError('FFmpeg is required for audio.')
    import tempfile
    with tempfile.TemporaryFile() as log:
        try:
            code = subprocess.run([exe, '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', *args], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=log, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            raise RuntimeError('FFmpeg audio step timed out') from None
        if code:
            log.seek(0)
            raise RuntimeError('FFmpeg audio step failed: ' + log.read()[-600:].decode(errors='replace'))


def seconds(path):
    exe = shutil.which('ffprobe')
    if not exe:
        raise RuntimeError('ffprobe is required for audio.')
    out = subprocess.run([exe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(path)],
                         capture_output=True, text=True, timeout=60)
    return float(json.loads(out.stdout)['format']['duration'])


def music(style, length, out_path):
    """Write a calm, loopless music bed of the requested length (WAV)."""
    import numpy as np
    n = int((length + 0.5) * RATE)
    t = np.arange(n) / RATE
    bpm = 84 if style == 'ambient' else 104
    beat = 60 / bpm
    bar = beat * 4
    # Am9 - Fmaj7 - Cmaj7 - Gsus: warm, unresolved, sits under speech
    chords = [(57, 60, 64, 71), (53, 57, 60, 64), (48, 55, 59, 64), (55, 60, 62, 69)]
    hz = lambda m: 440.0 * 2 ** ((m - 69) / 12)
    left = np.zeros(n)
    right = np.zeros(n)
    bars = int(length / bar) + 2
    for b in range(bars):
        chord = chords[b % 4]
        start = int(b * bar * RATE)
        size = int((bar + 1.2) * RATE)
        if start >= n:
            break
        tt = np.arange(min(size, n - start)) / RATE
        env = np.minimum(1, tt / 0.9) * np.minimum(1, np.maximum(0, (bar + 1.2 - tt) / 1.2))
        for i, note in enumerate(chord):
            f = hz(note)
            tone = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2.001 * tt + 0.3) + 0.5 * np.sin(2 * np.pi * f * 0.5 * tt))
            tone *= env * (0.9 + 0.1 * np.sin(2 * np.pi * (0.13 + i * 0.05) * tt))
            pan = 0.3 + 0.4 * (i / 3)
            left[start:start + len(tt)] += tone * (1 - pan) * 0.055
            right[start:start + len(tt)] += tone * pan * 0.055
        bass = np.sin(2 * np.pi * hz(chord[0] - 24) * tt) * env * 0.11
        left[start:start + len(tt)] += bass
        right[start:start + len(tt)] += bass
    if style == 'pulse':
        step = beat / 2
        order = (0, 2, 1, 3, 2, 1, 3, 2)
        for k in range(int(length / step) + 1):
            chord = chords[int(k * step / bar) % 4]
            start = int(k * step * RATE)
            tt = np.arange(min(int(0.9 * RATE), max(0, n - start))) / RATE
            if not len(tt):
                break
            f = hz(chord[order[k % 8]] + 12)
            pluck = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 7) * 0.06
            pan = 0.25 if k % 2 else 0.75
            left[start:start + len(tt)] += pluck * (1 - pan)
            right[start:start + len(tt)] += pluck * pan
            echo = start + int(step * 1.5 * RATE)
            if echo + len(tt) < n:
                left[echo:echo + len(tt)] += pluck * pan * 0.4
                right[echo:echo + len(tt)] += pluck * (1 - pan) * 0.4
            if k % 2 == 0:
                kt = np.arange(min(int(0.3 * RATE), n - start)) / RATE
                kick = np.sin(2 * np.pi * (48 + 70 * np.exp(-kt * 30)) * kt) * np.exp(-kt * 13) * 0.16
                left[start:start + len(kt)] += kick
                right[start:start + len(kt)] += kick
    fade_in = np.minimum(1, t / 1.2)
    fade_out = np.minimum(1, np.maximum(0, (length - t) / 2.0))
    stereo = np.stack([left, right], axis=1) * (fade_in * fade_out)[:, None]
    peak = float(np.abs(stereo).max()) or 1.0
    data = (stereo / peak * 0.7 * 32767).astype('<i2')
    with wave.open(str(out_path), 'wb') as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data.tobytes())
    return str(out_path)


# Natural voices of the free Edge provider, per narration language.
EDGE_VOICES = {'en': 'en-US-AriaNeural', 'id': 'id-ID-GadisNeural'}


def _edge_voice(language, voice):
    """An Edge voice for this language when Hermes speaks through Edge, else None.

    Hermes applies its one configured Edge voice to every line, so an Indonesian
    script would be read by the English voice (and the reverse). Asking Edge
    directly lets each project speak its own language. Other providers
    (ElevenLabs, OpenAI ...) are multilingual and keep the user's chosen voice.
    """
    if voice and re.fullmatch(r'[a-z]{2,3}-[A-Za-z]{2,4}-[A-Za-z]+Neural', voice):
        wanted = voice
    else:
        wanted = EDGE_VOICES.get(language or '')
    if not wanted:
        return None
    try:
        from tools.tts_tool import _get_provider, _load_tts_config
        if _get_provider(_load_tts_config()) != 'edge':
            return None
        import edge_tts  # noqa: F401
    except Exception:
        return None
    return wanted


def _speak_edge(text, raw, voice):
    import asyncio
    import edge_tts
    asyncio.run(asyncio.wait_for(edge_tts.Communicate(text, voice).save(str(raw)), timeout=90))


def speak(text, out_path, voice=None, language=None):
    """Narrate one line with the Hermes TTS provider. Returns clip length in seconds."""
    out_path = Path(out_path)
    try:
        try:
            from tools.tts_tool import text_to_speech_tool
        except ImportError:
            host = Path.home() / 'AppData/Local/hermes/hermes-agent'
            if not host.is_dir():
                raise
            sys.path.insert(0, str(host))
            from tools.tts_tool import text_to_speech_tool
        raw = out_path.with_suffix('.src.mp3')
        edge = _edge_voice(language, voice)
        if edge:
            _speak_edge(text, raw, edge)
            _ffmpeg(['-i', str(raw), '-ar', str(RATE), '-ac', '2', str(out_path)])
            raw.unlink(missing_ok=True)
            return seconds(out_path)
        result = json.loads(text_to_speech_tool(text, output_path=str(raw), voice_id=voice) if voice else text_to_speech_tool(text, output_path=str(raw)))
        if not result.get('success'):
            raise RuntimeError(result.get('error') or 'provider failed')
        produced = Path((result.get('file_paths') or [result.get('file_path')])[0])
        _ffmpeg(['-i', str(produced), '-ar', str(RATE), '-ac', '2', str(out_path)])
        for leftover in {raw, produced}:
            if leftover != out_path:
                leftover.unlink(missing_ok=True)
        return seconds(out_path)
    except Exception as exc:
        raise RuntimeError(f'Voice-over unavailable: {exc}') from None


def narrate(project, audio_dir, progress=lambda message: None):
    """Make sure every narrated scene has a clip. Returns {scene_id: {file, seconds, hash}}."""
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    voice = (project.get('voice') or {}).get('name')
    language = project.get('language')
    known = project.get('narration_audio') or {}
    out = {}
    lines = [s for s in project['scenes'] if s.get('narration')]
    for i, scene in enumerate(lines):
        key = hashlib.sha256(f'{language}|{voice}|{scene["narration"]}'.encode('utf-8')).hexdigest()[:16]
        old = known.get(scene['id'])
        if old and old.get('hash') == key and (audio_dir / old['file']).is_file():
            out[scene['id']] = old
            continue
        progress(f'Recording voice-over {i + 1}/{len(lines)}…')
        name = f'voice-{key}.wav'
        length = speak(scene['narration'], audio_dir / name, voice, language)
        out[scene['id']] = {'file': name, 'seconds': round(length, 2), 'hash': key}
    return out


def track(project, audio_dir, out_path):
    """Mix music and narration into one WAV exactly as long as the video. None if silent."""
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    total = sum(s['duration'] for s in project['scenes'])
    settings = project.get('music') or {}
    style = settings.get('style', 'ambient')
    clips = project.get('narration_audio') or {} if (project.get('voice') or {}).get('enabled') else {}
    inputs, filters, labels, windows = [], [], [], []
    start = 0.0
    for scene in project['scenes']:
        clip = clips.get(scene['id'])
        if clip and scene.get('narration') and (audio_dir / clip['file']).is_file():
            index = len(labels)
            inputs += ['-i', str(audio_dir / clip['file'])]
            at = start + 0.35
            filters.append(f'[{index}:a]aresample={RATE},aformat=channel_layouts=stereo,adelay={int(at * 1000)}:all=1[v{index}]')
            labels.append(f'[v{index}]')
            windows.append((at, at + clip['seconds']))
        start += scene['duration']
    if style != 'none':
        if style == 'file' and settings.get('file') and (audio_dir / settings['file']).is_file():
            bed = audio_dir / settings['file']
        else:
            style = style if style in ('ambient', 'pulse') else 'ambient'
            bed = audio_dir / f'music-{style}-{int(total * 10)}.wav'
            if not bed.is_file():
                music(style, total, bed)
        index = len(labels)
        inputs += ['-protocol_whitelist', 'file', '-stream_loop', '-1', '-i', str(bed)] if style == 'file' else ['-i', str(bed)]
        volume = float(settings.get('volume', 0.5))
        chain = f'[{index}:a]aresample={RATE},aformat=channel_layouts=stereo,atrim=duration={total},volume={volume}'
        if style == 'file':
            chain += f',afade=t=in:d=1,afade=t=out:st={max(0, total - 2)}:d=2'
        if windows:
            # duck the bed under each narrated line
            expr = '+'.join(f'between(t,{a - 0.25:.2f},{b + 0.3:.2f})' for a, b in windows)
            chain += f",volume='1-0.62*min(1,{expr})':eval=frame"
        filters.append(chain + '[bed]')
        labels.append('[bed]')
    if not labels:
        return None
    # one silent input of exactly the video's length sets the duration of the mix
    silence = len(labels)  # every label so far came from exactly one input
    inputs += ['-f', 'lavfi', '-t', f'{total:.3f}', '-i', f'anullsrc=r={RATE}:cl=stereo']
    filters.append(f'[{silence}:a]{"".join(labels)}amix=inputs={len(labels) + 1}:duration=first:normalize=0,alimiter=limit=0.95[out]')
    _ffmpeg([*inputs, '-filter_complex', ';'.join(filters), '-map', '[out]', '-t', f'{total:.3f}', '-ar', str(RATE), '-ac', '2', str(out_path)], timeout=120)
    size = Path(out_path).stat().st_size
    if size > MAX_MIX_BYTES:
        Path(out_path).unlink(missing_ok=True)
        raise RuntimeError('the mixed soundtrack exceeded the size limit, so the export was stopped')
    return str(out_path)
