"""Trend research, royalty-free media sourcing, and highlight clipping for IDEA CUT v2.0.

All remote API lookups and downloads go through render's SSRF-safe DNS-pinned layer
(`render.safe_fetch_json`, `render.safe_download`, and `render._PinnedProxy`).
"""
import hashlib
import html
import json
import math
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from . import render, store

PHOTO_MIMES = ('image/jpeg', 'image/png', 'image/webp', 'image/gif')
VIDEO_MIMES = ('video/mp4', 'video/webm', 'video/quicktime')
MAX_PHOTO_BYTES = 20 * 1024 * 1024
MAX_VIDEO_DOWNLOAD_BYTES = 64 * 1024 * 1024

MIME_TO_EXT = {
    'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'image/gif': '.gif',
    'video/mp4': '.mp4', 'video/webm': '.webm', 'video/quicktime': '.mov',
}


def _strip_html(text):
    clean = re.sub(r'<[^>]+>', ' ', str(text or ''))
    return re.sub(r'\s+', ' ', html.unescape(clean)).strip()


def _slug(text, limit=36):
    return re.sub(r'[^a-z0-9]+', '-', str(text or '').lower()).strip('-')[:limit] or 'media'


def _verify_magic_bytes(path, kind):
    """Verify file header magic bytes match the claimed image or video kind."""
    data = Path(path).read_bytes()[:16]
    if len(data) < 4:
        return False
    if kind == 'photo':
        if data.startswith(b'\xff\xd8\xff'):  # JPEG
            return True
        if data.startswith(b'\x89PNG\r\n\x1a\n'):  # PNG
            return True
        if data.startswith(b'RIFF') and data[8:12] == b'WEBP':  # WebP
            return True
        if data.startswith((b'GIF87a', b'GIF89a')):  # GIF
            return True
        return False
    if kind == 'video':
        if len(data) >= 8 and data[4:8] == b'ftyp':  # MP4 / MOV ISO BMFF
            return True
        if data.startswith(b'\x1a\x45\xdf\xa3'):  # WebM / Matroska EBML
            return True
        return False
    return False


# ---------------------------------------------------------------------------
# 1. Royalty-free media search & download (Wikimedia, Internet Archive, Pexels, Pixabay)
# ---------------------------------------------------------------------------

def search_wikimedia(query, kind='both', count=5):
    """Search Wikimedia Commons (keyless, CC0/CC-BY/PD) for photos or WebM videos."""
    q = str(query or '').strip()
    if not q:
        return []
    suffix = ' filetype:video' if kind == 'video' else ' filetype:bitmap' if kind == 'photo' else ''
    url = (
        'https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6'
        f'&gsrsearch={quote_plus(q + suffix)}&gsrlimit={min(20, max(6, count * 3))}'
        '&prop=imageinfo&iiprop=url|mime|size|extmetadata&iiurlwidth=1920&format=json'
    )
    data = render.safe_fetch_json(url)
    pages = (data.get('query') or {}).get('pages') or {}
    out = []
    for page in pages.values():
        infos = page.get('imageinfo') or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get('mime') or '').lower()
        item_kind = 'video' if mime in VIDEO_MIMES else ('photo' if mime in PHOTO_MIMES else None)
        if not item_kind:
            continue
        if kind != 'both' and item_kind != kind:
            continue
        size = int(info.get('size') or 0)
        limit = MAX_VIDEO_DOWNLOAD_BYTES if item_kind == 'video' else MAX_PHOTO_BYTES
        thumb = info.get('thumburl')
        if item_kind == 'video':
            if size > limit or size < 100_000:
                continue
            dl_url = info.get('url')
        else:
            w = int(info.get('width') or 0)
            if w and w < 640:
                continue
            dl_url = thumb if thumb else (info.get('url') if size <= limit else None)
        if not dl_url:
            continue
        meta = info.get('extmetadata') or {}
        lic = _strip_html((meta.get('LicenseShortName') or {}).get('value') or 'CC / Wikimedia Commons')
        artist = _strip_html((meta.get('Artist') or {}).get('value') or 'Wikimedia Commons Contributor')[:120]
        lic_url = _strip_html((meta.get('LicenseUrl') or {}).get('value') or 'https://commons.wikimedia.org/')
        title = re.sub(r'^File:', '', str(page.get('title') or ''), flags=re.I)
        out.append({
            'kind': item_kind, 'title': title[:120], 'url': dl_url, 'mime': mime,
            'source': 'wikimedia', 'source_url': info.get('descriptionurl') or dl_url,
            'license': lic, 'attribution': artist, 'license_url': lic_url,
        })
        if len(out) >= count:
            break
    return out


def search_archive(query, kind='both', count=5):
    """Search Internet Archive (keyless, open/CC0/Public Domain) for B-roll clips and images."""
    q = str(query or '').strip()
    if not q:
        return []
    mtypes = 'movies' if kind == 'video' else 'image' if kind == 'photo' else '(movies OR image)'
    search_url = (
        'https://archive.org/advancedsearch.php?'
        f'q={quote_plus(q)}+AND+mediatype:{quote_plus(mtypes)}'
        f'&fl[]=identifier&fl[]=title&fl[]=creator&fl[]=licenseurl&fl[]=mediatype&rows={min(12, max(4, count * 2))}&output=json'
    )
    data = render.safe_fetch_json(search_url)
    docs = (data.get('response') or {}).get('docs') or []
    out = []
    for doc in docs:
        ident = str(doc.get('identifier') or '').strip()
        if not ident or not re.fullmatch(r'[A-Za-z0-9._-]+', ident):
            continue
        try:
            meta = render.safe_fetch_json(f'https://archive.org/metadata/{ident}')
        except Exception:
            continue
        files = meta.get('files') or []
        picked = None
        for f in files:
            fname = str(f.get('name') or '')
            low_f = fname.lower()
            if 'thumb' in low_f or '__ia_thumb' in low_f:
                continue
            ext = Path(fname).suffix.lower()
            fsize = int(f.get('size') or 0) if str(f.get('size') or '').isdigit() else 0
            if kind in ('video', 'both') and ext in ('.mp4', '.webm') and 250_000 <= fsize <= MAX_VIDEO_DOWNLOAD_BYTES:
                picked = ('video', fname, 'video/mp4' if ext == '.mp4' else 'video/webm')
                break
            if kind in ('photo', 'both') and ext in ('.jpg', '.jpeg', '.png', '.webp') and 60_000 <= fsize <= MAX_PHOTO_BYTES:
                picked = ('photo', fname, 'image/jpeg' if ext in ('.jpg', '.jpeg') else ('image/png' if ext == '.png' else 'image/webp'))
                break
        if not picked:
            continue
        item_kind, fname, mime = picked
        creator = doc.get('creator')
        if isinstance(creator, list):
            creator = ', '.join(str(c) for c in creator[:2])
        lic_url = str(doc.get('licenseurl') or 'https://archive.org/about/terms.php')
        out.append({
            'kind': item_kind,
            'title': str(doc.get('title') or ident)[:120],
            'url': f'https://archive.org/download/{ident}/{quote_plus(fname, safe="/")}',
            'mime': mime,
            'source': 'archive',
            'source_url': f'https://archive.org/details/{ident}',
            'license': 'Public Domain / Open License' if 'publicdomain' in lic_url or 'zero' in lic_url else 'Internet Archive Open Media',
            'attribution': str(creator or 'Internet Archive Contributor')[:120],
            'license_url': lic_url,
        })
        if len(out) >= count:
            break
    return out


def _get_secret(name, default=None):
    """Read a credential through Hermes's profile-scoped secret store when available."""
    try:
        from agent.secret_scope import get_secret
    except ImportError:
        return os.environ.get(name, default)
    return get_secret(name, default)


def search_pexels(query, kind='both', count=5, orientation=None):
    """Search Pexels API (BYOK via PEXELS_API_KEY)."""
    key = _get_secret('PEXELS_API_KEY')
    if not key:
        raise RuntimeError('PEXELS_API_KEY is not set')
    headers = {'Authorization': key}
    ori = f'&orientation={quote_plus(orientation)}' if orientation in ('landscape', 'portrait', 'square') else ''
    out = []
    if kind in ('video', 'both'):
        data = render.safe_fetch_json(f'https://api.pexels.com/videos/search?query={quote_plus(query)}&per_page={count}{ori}', headers=headers)
        for v in data.get('videos') or []:
            files = sorted((v.get('video_files') or []), key=lambda x: abs(int(x.get('width') or 0) - 1280))
            mp4 = next((f for f in files if f.get('file_type') == 'video/mp4' and f.get('link')), None)
            if not mp4:
                continue
            out.append({
                'kind': 'video', 'title': f'pexels-video-{v.get("id")}', 'url': mp4['link'], 'mime': 'video/mp4',
                'source': 'pexels', 'source_url': v.get('url') or mp4['link'],
                'license': 'Pexels License (Free to use)',
                'attribution': str((v.get('user') or {}).get('name') or 'Pexels Creator')[:120],
                'license_url': 'https://www.pexels.com/license/',
            })
            if len(out) >= count:
                break
    if kind in ('photo', 'both') and len(out) < count:
        data = render.safe_fetch_json(f'https://api.pexels.com/v1/search?query={quote_plus(query)}&per_page={count}{ori}', headers=headers)
        for p in data.get('photos') or []:
            src = (p.get('src') or {}).get('large2x') or (p.get('src') or {}).get('large') or (p.get('src') or {}).get('original')
            if not src:
                continue
            out.append({
                'kind': 'photo', 'title': str(p.get('alt') or f'pexels-photo-{p.get("id")}')[:120], 'url': src, 'mime': 'image/jpeg',
                'source': 'pexels', 'source_url': p.get('url') or src,
                'license': 'Pexels License (Free to use)',
                'attribution': str(p.get('photographer') or 'Pexels Photographer')[:120],
                'license_url': 'https://www.pexels.com/license/',
            })
            if len(out) >= count:
                break
    return out[:count]


def search_pixabay(query, kind='both', count=5, orientation=None):
    """Search Pixabay API (BYOK via PIXABAY_API_KEY)."""
    key = _get_secret('PIXABAY_API_KEY')
    if not key:
        raise RuntimeError('PIXABAY_API_KEY is not set')
    ori = f'&orientation={quote_plus("vertical" if orientation == "portrait" else "horizontal")}' if orientation in ('landscape', 'portrait') else ''
    out = []
    if kind in ('video', 'both'):
        data = render.safe_fetch_json(f'https://pixabay.com/api/videos/?key={quote_plus(key)}&q={quote_plus(query)}&per_page={max(3, count)}')
        for hit in data.get('hits') or []:
            vids = hit.get('videos') or {}
            chosen = vids.get('medium') or vids.get('large') or vids.get('small') or {}
            if not chosen.get('url'):
                continue
            out.append({
                'kind': 'video', 'title': str(hit.get('tags') or f'pixabay-{hit.get("id")}')[:120], 'url': chosen['url'], 'mime': 'video/mp4',
                'source': 'pixabay', 'source_url': hit.get('pageURL') or chosen['url'],
                'license': 'Pixabay Content License',
                'attribution': str(hit.get('user') or 'Pixabay Creator')[:120],
                'license_url': 'https://pixabay.com/service/license-summary/',
            })
            if len(out) >= count:
                break
    if kind in ('photo', 'both') and len(out) < count:
        data = render.safe_fetch_json(f'https://pixabay.com/api/?key={quote_plus(key)}&q={quote_plus(query)}&image_type=photo&per_page={max(3, count)}{ori}')
        for hit in data.get('hits') or []:
            src = hit.get('largeImageURL') or hit.get('webformatURL')
            if not src:
                continue
            out.append({
                'kind': 'photo', 'title': str(hit.get('tags') or f'pixabay-{hit.get("id")}')[:120], 'url': src, 'mime': 'image/jpeg',
                'source': 'pixabay', 'source_url': hit.get('pageURL') or src,
                'license': 'Pixabay Content License',
                'attribution': str(hit.get('user') or 'Pixabay Creator')[:120],
                'license_url': 'https://pixabay.com/service/license-summary/',
            })
            if len(out) >= count:
                break
    return out[:count]


def fetch_media(query, dest_dir, kind='both', count=3, source='auto', orientation=None):
    """Search and download royalty-free B-roll clips/photos with license & attribution metadata."""
    q = str(query or '').strip()
    if not q:
        raise ValueError('query is required to search for media')
    kind = str(kind or 'both').strip().lower()
    if kind not in ('video', 'photo', 'both'):
        raise ValueError('kind must be video, photo, or both')
    count = max(1, min(8, int(count or 3)))
    source = str(source or 'auto').strip().lower()
    if source not in ('auto', 'wikimedia', 'archive', 'pexels', 'pixabay'):
        raise ValueError('source must be auto, wikimedia, archive, pexels, or pixabay')

    if source == 'auto':
        providers = ['archive', 'wikimedia'] if kind == 'video' else ['wikimedia', 'archive']
        if _get_secret('PEXELS_API_KEY'):
            providers.append('pexels')
        if _get_secret('PIXABAY_API_KEY'):
            providers.append('pixabay')
    else:
        providers = [source]

    candidates = []
    warnings = []
    for prov in providers:
        if len(candidates) >= count * 2:
            break
        try:
            if prov == 'wikimedia':
                candidates.extend(search_wikimedia(q, kind=kind, count=count * 2))
            elif prov == 'archive':
                candidates.extend(search_archive(q, kind=kind, count=count * 2))
            elif prov == 'pexels':
                candidates.extend(search_pexels(q, kind=kind, count=count * 2, orientation=orientation))
            elif prov == 'pixabay':
                candidates.extend(search_pixabay(q, kind=kind, count=count * 2, orientation=orientation))
        except Exception as exc:
            warnings.append(f'{prov}: {str(exc)[:160]}')

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    licenses_index_path = dest_dir / 'licenses.json'
    try:
        licenses_index = json.loads(licenses_index_path.read_text(encoding='utf-8')) if licenses_index_path.is_file() else {}
    except Exception:
        licenses_index = {}

    saved = []
    seen_urls = set()
    for cand in candidates:
        if len(saved) >= count:
            break
        url = cand.get('url')
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        item_kind = cand['kind']
        allowed_mimes = VIDEO_MIMES if item_kind == 'video' else PHOTO_MIMES
        max_bytes = MAX_VIDEO_DOWNLOAD_BYTES if item_kind == 'video' else MAX_PHOTO_BYTES
        digest = hashlib.sha256(url.encode('utf-8')).hexdigest()[:8]
        ext = MIME_TO_EXT.get(cand.get('mime'), '.mp4' if item_kind == 'video' else '.jpg')
        fname = f'{cand["source"]}-{_slug(cand.get("title") or q)}-{digest}{ext}'
        target = dest_dir / fname
        try:
            dl = render.safe_download(url, target, allowed_mimes=allowed_mimes, max_bytes=max_bytes)
            if not _verify_magic_bytes(target, item_kind):
                target.unlink(missing_ok=True)
                warnings.append(f'skipped {fname}: file signature did not match {item_kind}')
                continue
        except Exception as exc:
            target.unlink(missing_ok=True)
            warnings.append(f'download failed ({cand["source"]}): {str(exc)[:140]}')
            continue

        record = {
            'path': str(target),
            'filename': fname,
            'kind': item_kind,
            'title': cand.get('title') or fname,
            'query': q,
            'source': cand['source'],
            'source_url': cand.get('source_url') or dl['url'],
            'license': cand.get('license') or 'Unknown',
            'attribution': cand.get('attribution') or '',
            'license_url': cand.get('license_url') or '',
            'content_type': dl['content_type'],
            'bytes': dl['bytes'],
            'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        }
        lic_file = target.with_suffix(target.suffix + '.license.json')
        lic_file.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
        record['license_file'] = str(lic_file)
        licenses_index[fname] = record
        saved.append(record)

    if saved:
        licenses_index_path.write_text(json.dumps(licenses_index, ensure_ascii=False, indent=2), encoding='utf-8')

    return {
        'query': q,
        'kind': kind,
        'count': len(saved),
        'items': saved,
        'licenses_file': str(licenses_index_path) if saved else None,
        **({'warnings': warnings} if warnings else {}),
    }


# ---------------------------------------------------------------------------
# 2. Local video highlight detection (`ideacut_clip_highlights`)
# ---------------------------------------------------------------------------

def _extract_energy_curve(video_path, step=0.25):
    """Extract per-step RMS audio energy in [0, 1] using FFmpeg 8kHz mono PCM pipe."""
    import numpy as np
    sr = 8000
    cmd = [
        render.ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-nostdin',
        '-i', str(video_path), '-vn', '-ac', '1', '-ar', str(sr), '-f', 's16le', 'pipe:1',
    ]
    run = subprocess.run(cmd, capture_output=True, timeout=180)
    if run.returncode != 0 or not run.stdout:
        return None
    samples = np.frombuffer(run.stdout, dtype='<i2').astype(np.float64) / 32768.0
    if samples.size < int(sr * step):
        return None
    hop = max(1, int(round(sr * step)))
    n_bins = samples.size // hop
    trimmed = samples[:n_bins * hop].reshape(n_bins, hop)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
    peak = float(np.percentile(rms, 98)) if n_bins > 4 else float(rms.max())
    if peak < 1e-5:
        return None
    return np.clip(rms / peak, 0.0, 1.0)


def _normalize_transcript_chunks(transcript, duration):
    if not transcript:
        return []
    if isinstance(transcript, str):
        sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', transcript.strip()) if s.strip()]
        if not sents:
            return []
        total_chars = sum(len(s) for s in sents) or 1
        out, cursor = [], 0.0
        for s in sents:
            span = duration * (len(s) / total_chars)
            out.append({'start': round(cursor, 2), 'end': round(min(duration, cursor + span), 2), 'text': s})
            cursor += span
        return out
    if isinstance(transcript, list):
        out = []
        for item in transcript:
            if not isinstance(item, dict) or not item.get('text'):
                continue
            try:
                s = max(0.0, float(item.get('start', 0)))
                e = min(duration, float(item.get('end', s + 2.0)))
            except (TypeError, ValueError):
                continue
            if e > s:
                out.append({'start': round(s, 2), 'end': round(e, 2), 'text': str(item['text']).strip()})
        return out
    return []


def _transcript_hook_score(text):
    if not text:
        return 0.0
    score = 0.0
    if re.search(r'\b\d+(?:\.\d+)?(?:%|x|ms|s|k|m|b|\+)?\b', text, re.I):
        score += 0.35
    if '?' in text or '!' in text:
        score += 0.2
    if re.search(r'\b(launch|new|faster|secret|breakthrough|why|how|watch|instant|free|record|best|first|baru|cepat|rahasia|cara|langsung)\b', text, re.I):
        score += 0.25
    words = len(text.split())
    if 6 <= words <= 28:
        score += 0.2
    return min(1.0, score)


def clip_highlights(video_path, count=5, min_duration=3.0, max_duration=12.0, transcript=None):
    """Analyze audio energy/silence + optional transcript to rank highlight trim ranges."""
    import numpy as np
    src = Path(str(video_path)).expanduser()
    if not src.is_file() or src.is_symlink():
        raise ValueError(f'video not found: {src}')
    if src.suffix.lower() not in store.VIDEO_TYPES:
        raise ValueError(f'{src.name}: not a supported video ({", ".join(store.VIDEO_TYPES)})')
    if src.stat().st_size > store.MAX_VIDEO_BYTES:
        raise ValueError(f'{src.name}: video exceeds 1 GB limit')

    meta = store.probe_clip(src)
    duration = float(meta['duration'])
    count = max(1, min(12, int(count or 5)))
    min_d = max(1.5, min(float(min_duration or 3.0), duration))
    max_d = max(min_d, min(float(max_duration or 12.0), duration))
    step = 0.25

    curve = _extract_energy_curve(src, step=step)
    chunks = _normalize_transcript_chunks(transcript, duration)

    if curve is None:
        # Silent clip fallback: evenly distributed windows (or transcript-aligned windows)
        candidates = []
        if chunks:
            for ch in chunks:
                s = ch['start']
                e = min(duration, max(ch['end'], s + min_d))
                if e - s > max_d:
                    e = s + max_d
                t_score = 0.45 + 0.55 * _transcript_hook_score(ch['text'])
                candidates.append((t_score, s, e, 'transcript hook (silent clip)', ch['text'][:160]))
        else:
            win = min(max_d, max(min_d, duration / max(1, count)))
            stride = max(0.5, (duration - win) / max(1, count - 1)) if count > 1 and duration > win else win
            for i in range(count):
                s = round(min(max(0.0, i * stride), max(0.0, duration - min_d)), 2)
                e = round(min(duration, s + win), 2)
                if e - s >= 1.0:
                    candidates.append((round(0.6 - i * 0.03, 3), s, e, 'evenly spaced segment (no audio track)', ''))
    else:
        n_bins = len(curve)
        silence_thr = 0.14
        active_mask = curve >= silence_thr
        # Find contiguous non-silent speech/action islands (bridging brief < 0.75s gaps)
        islands = []
        i = 0
        while i < n_bins:
            if not active_mask[i]:
                i += 1
                continue
            j = i
            while j < n_bins:
                if active_mask[j]:
                    j += 1
                else:
                    # Look ahead up to 3 bins (0.75s) for continuation
                    look = j
                    while look < min(n_bins, j + 3) and not active_mask[look]:
                        look += 1
                    if look < n_bins and active_mask[look]:
                        j = look
                    else:
                        break
            islands.append((i, j))
            i = j

        # Build candidate windows from active islands AND sliding windows
        raw_windows = []
        for a, b in islands:
            s = max(0.0, a * step - 0.15)
            e = min(duration, b * step + 0.2)
            span = e - s
            if span < min_d:
                pad = (min_d - span) / 2
                s = max(0.0, s - pad)
                e = min(duration, s + min_d)
                raw_windows.append((s, e))
            elif span <= max_d:
                raw_windows.append((s, e))
            else:
                # Slide inside long speech island
                win = min(max_d, max(min_d, 6.0))
                pos = s
                while pos + min_d <= e:
                    raw_windows.append((pos, min(e, pos + win)))
                    pos += max(1.5, win * 0.5)

        if not raw_windows:
            win = min(max_d, max(min_d, duration * 0.4))
            pos = 0.0
            while pos + min_d <= duration + 0.01:
                raw_windows.append((pos, min(duration, pos + win)))
                pos += max(1.0, win * 0.5)

        candidates = []
        for s, e in raw_windows:
            bi0 = max(0, min(n_bins - 1, int(s / step)))
            bi1 = max(bi0 + 1, min(n_bins, int(math.ceil(e / step))))
            seg = curve[bi0:bi1]
            mean_e = float(np.mean(seg))
            dyn_e = float(np.std(seg))
            active_ratio = float(np.mean(seg >= silence_thr))
            audio_score = 0.52 * mean_e + 0.28 * active_ratio + 0.20 * min(1.0, dyn_e * 2.5)

            excerpt_parts = [ch['text'] for ch in chunks if ch['end'] > s + 0.2 and ch['start'] < e - 0.2]
            excerpt = ' '.join(excerpt_parts).strip()[:200]
            t_score = _transcript_hook_score(excerpt) if excerpt else 0.0
            final_score = (0.68 * audio_score + 0.32 * t_score) if chunks else audio_score

            reasons = []
            if mean_e >= 0.45:
                reasons.append('high audio energy')
            if active_ratio >= 0.75:
                reasons.append('minimal silence')
            if t_score >= 0.4:
                reasons.append('strong transcript hook')
            if not reasons:
                reasons.append('active segment')
            candidates.append((round(final_score, 3), round(s, 2), round(e, 2), ' + '.join(reasons), excerpt))

    # Non-max suppression: keep top non-overlapping highlights
    candidates.sort(key=lambda c: c[0], reverse=True)
    picked = []
    for cand in candidates:
        score, s, e, reason, excerpt = cand
        overlap = any(min(e, p[2]) - max(s, p[1]) > 0.35 * min(e - s, p[2] - p[1]) for p in picked)
        if overlap:
            continue
        picked.append(cand)
        if len(picked) >= count:
            break

    highlights = []
    for rank, (score, s, e, reason, excerpt) in enumerate(picked, start=1):
        entry = {
            'rank': rank,
            'start': s,
            'end': e,
            'duration': round(e - s, 2),
            'trim': [s, e],
            'score': score,
            'reason': reason,
        }
        if excerpt:
            entry['excerpt'] = excerpt
        highlights.append(entry)

    return {
        'clip': str(src),
        'duration': round(duration, 2),
        'has_audio': curve is not None,
        'highlights': highlights,
    }


# ---------------------------------------------------------------------------
# 3. Trend research capture (`ideacut_trend_capture`)
# ---------------------------------------------------------------------------

TREND_EXTRACT_JS = r"""
() => {
  const clean = s => String(s || '').replace(/\s+/g, ' ').trim()
  const meta = name => {
    const el = document.querySelector(`meta[property="${name}"], meta[name="${name}"]`)
    return clean(el && el.content)
  }
  const h1 = document.querySelector('article h1, main h1, h1')
  const headline = clean((h1 && h1.innerText) || meta('og:title') || meta('twitter:title') || document.title).slice(0, 180)
  const paras = Array.from(document.querySelectorAll('article p, main p, [role=article] p, .markdown-body p, p'))
    .map(p => clean(p.innerText))
    .filter(t => t.length >= 45 && t.length <= 600)
  const excerpt = (meta('og:description') || meta('description') || paras[0] || '').slice(0, 320)
  const timeEl = document.querySelector('time[datetime], time')
  const rawDate = meta('article:published_time') || (timeEl && (timeEl.getAttribute('datetime') || clean(timeEl.innerText))) || ''
  const siteName = meta('og:site_name') || ''
  // Pick a clean hero crop box around the primary article/card container
  let box = null
  for (const sel of ['article', 'main', '[role=article]', '.repository-content', '.markdown-body']) {
    const el = document.querySelector(sel)
    if (!el) continue
    const r = el.getBoundingClientRect()
    if (r.width >= 320 && r.height >= 180) {
      box = { x: Math.max(0, r.left), y: Math.max(0, r.top), width: Math.min(window.innerWidth - Math.max(0, r.left), r.width), height: Math.min(780, Math.max(360, r.height)) }
      break
    }
  }
  return { headline, excerpt, raw_date: clean(rawDate).slice(0, 40), site_name: siteName.slice(0, 60), crop_box: box }
}
"""


def infer_badge(url):
    host = (urlparse(str(url)).hostname or '').lower()
    path = (urlparse(str(url)).path or '').lower()
    if 'github.com' in host:
        return 'RELEASE' if '/releases' in path else 'GITHUB'
    if any(h in host for h in ('x.com', 'twitter.com', 'threads.net', 'bsky.app', 'reddit.com')):
        return 'THREAD'
    if 'docs.' in host or '/docs' in path:
        return 'DOCS'
    if 'news.' in host or 'blog' in host or '/blog' in path:
        return 'NEWS'
    return 'TREND'


def extract_highlight_phrase(excerpt, headline=''):
    """Pick a concise punchy phrase from excerpt for news_card's marker sweep."""
    text = str(excerpt or '').strip()
    if not text:
        return ''
    # Prefer a clause with a number/metric or the strongest first clause (3-9 words)
    clauses = [c.strip(' ,;:-') for c in re.split(r'(?<=[.!?])\s+|[,;—–]\s+', text) if len(c.strip()) >= 12]
    for c in clauses:
        if re.search(r'\d', c) and len(c) <= 95:
            return c
    if clauses:
        words = clauses[0].split()
        return ' '.join(words[:9])[:95]
    return ' '.join(text.split()[:8])[:95]


def format_date_short(raw_date):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(raw_date or '').strip())
    if m:
        months = ('', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
        mon = int(m.group(2))
        if 1 <= mon <= 12:
            return f'{months[mon]} {int(m.group(3))}, {m.group(1)}'
    return str(raw_date or '').strip()[:30]


def build_news_card_scene(item):
    """Build a ready-to-drop `news_card` scene dict from a trend capture item."""
    scene = {
        'type': 'news_card',
        'source': item.get('source') or '',
        'badge': item.get('badge') or 'TREND',
        'headline': item.get('headline') or '',
        'excerpt': item.get('excerpt') or '',
        'url': item.get('url') or '',
    }
    if item.get('highlight'):
        scene['highlight'] = item['highlight']
    if item.get('date'):
        scene['date'] = item['date']
    if item.get('image'):
        scene['image'] = item['image']
    return {k: v for k, v in scene.items() if v}


def trend_capture(urls, out_dir, mobile=False):
    """Capture clean cropped screenshots + structured metadata for one or more public URLs."""
    if isinstance(urls, str):
        url_list = [urls]
    elif isinstance(urls, list):
        url_list = [str(u).strip() for u in urls if isinstance(u, str) and u.strip()]
    else:
        raise ValueError('urls must be a URL string or a non-empty list of public URLs')
    if not url_list:
        raise ValueError('urls must contain at least one http:// or https:// URL')
    url_list = url_list[:6]

    # Validate every URL upfront before launching Chromium
    for url in url_list:
        parsed = urlparse(url)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            raise ValueError(f'url must start with http:// or https://: {url}')
        if not render._reachable(url):
            raise ValueError('that address cannot be captured: localhost, private networks and cloud-metadata addresses are blocked')

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    viewport = {'width': 430, 'height': 900} if mobile else {'width': 1360, 'height': 900}
    results = []
    errors = []

    with render._PinnedProxy() as proxy, render.chromium(proxy=proxy) as browser:
        context = browser.new_context(
            viewport=viewport, device_scale_factor=2 if mobile else 1.5,
            is_mobile=mobile, has_touch=mobile, reduced_motion='reduce',
            accept_downloads=False, service_workers='block',
        )
        try:
            context.route('**/*', lambda route: route.continue_() if render._reachable(route.request.url) else route.abort())
            context.route_web_socket('**/*', lambda ws: ws.close())
            page = context.new_page()
            page.set_default_timeout(25000)

            for idx, url in enumerate(url_list):
                try:
                    page.goto(url, wait_until='domcontentloaded')
                    try:
                        page.wait_for_load_state('networkidle', timeout=6000)
                    except Exception:
                        pass
                    check = re.compile(r'checking your browser|just a moment|verify you are human|attention required|access denied', re.I)
                    if check.search(page.title() or ''):
                        raise RuntimeError('Site shows a bot check and cannot be captured automatically.')
                    page.wait_for_timeout(700)
                    info = page.evaluate(TREND_EXTRACT_JS)
                    final_url = page.url
                    domain = re.sub(r'^www\.', '', urlparse(final_url).hostname or urlparse(url).hostname or 'web')
                    source = info.get('site_name') or domain
                    headline = info.get('headline') or domain
                    excerpt = info.get('excerpt') or ''
                    highlight = extract_highlight_phrase(excerpt, headline)
                    date_str = format_date_short(info.get('raw_date'))
                    badge = infer_badge(final_url)

                    fname = f'trend-{_slug(domain, 28)}-{idx + 1}-{time.strftime("%H%M%S")}.png'
                    shot_path = out_dir / fname
                    crop_box = info.get('crop_box')
                    shot_ok = False
                    if isinstance(crop_box, dict):
                        cx = max(0.0, min(float(viewport['width']) - 1.0, float(crop_box.get('x') or 0)))
                        cy = max(0.0, min(float(viewport['height']) - 1.0, float(crop_box.get('y') or 0)))
                        cw = min(float(viewport['width']) - cx, float(crop_box.get('width') or 0))
                        ch = min(float(viewport['height']) - cy, float(crop_box.get('height') or 0))
                        if cw >= 320 and ch >= 180:
                            try:
                                page.screenshot(path=str(shot_path), clip={'x': cx, 'y': cy, 'width': cw, 'height': ch})
                                shot_ok = True
                            except Exception:
                                shot_ok = False
                    if not shot_ok:
                        page.screenshot(path=str(shot_path), full_page=False)

                    item = {
                        'url': final_url,
                        'source': source,
                        'domain': domain,
                        'badge': badge,
                        'date': date_str,
                        'headline': headline,
                        'excerpt': excerpt,
                        'highlight': highlight,
                        'image': str(shot_path),
                    }
                    item['scene'] = build_news_card_scene(item)
                    results.append(item)
                except Exception as exc:
                    errors.append({'url': url, 'error': str(exc)[:240]})
        finally:
            context.close()

    return {
        'count': len(results),
        'items': results,
        **({'errors': errors} if errors else {}),
    }
