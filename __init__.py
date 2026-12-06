"""IDEA CUT — full agentic video production engine inside Hermes.

Hermes integration only: ten agent tools and the RPCs the Desktop page uses.
Nothing runs at import or registration time.
"""
import base64
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import mimetypes
import sys
import threading
import time
import uuid
from pathlib import Path

from . import model
from .store import Store

VERSION = '2.0.0'

GUIDE = (
    'You are the creative director. Write a storyboard of typed scenes; IDEA CUT owns layout, typography, camera and motion, '
    'so never describe positions or animation. Aim for 6-10 scenes and 30-75 seconds unless asked otherwise. '
    'Open with a title, end with an outro, and vary scene types in between. Keep headlines short (2-7 words); wrap one or two '
    'key words in *asterisks* to colour them. Use only facts the user gave you or that ideacut_capture found: never invent '
    'numbers, customers or quotes. '
    'SCENE TYPES — title{headline, kicker?, text?, align?: center|left} · statement{headline, kicker?, text?} · '
    'showcase{image, headline?, text?, step?, url?, frame?: browser|phone|none, layout?: left|right|center, '
    'focus?: {x,y,w,h}, cursor?: {x,y}, label?, scroll?: 0..1} · features{headline?, text?, items:[{title, text?, icon?}] (2-6)} · '
    'steps{headline?, kicker?, text?, items:[{title, text?}] (2-6)} · stats{headline?, kicker?, items:[{value, label}] (1-4)} · '
    'quote{quote, author?, role?} · code{code, headline?, text?, title?} (lines starting with "$ " are typed like a terminal) · '
    'photo{image, kicker?, headline?, text?} (full-bleed picture) · gallery{images:[2-8], kicker?, headline?, text?} · '
    'outro{headline, text?, cta?, url?} · '
    'screen{clip, headline?, text?, step?, url?, frame?: browser|phone|none, trim?: {start, end} (seconds of the clip), '
    'speed?: 0.25..4, zoom?: auto|off|1..3 (auto = the camera pushes in on every click/typing and pulls back for scrolls '
    'and new pages; a number caps how far it zooms), cursor?: true|false, crop?: {x,y,w,h}} · '
    'broll{clip?|image?, kicker?, headline?, text?, motion?: ken-burns|zoom-in|zoom-out|drift-left|drift-right|still, scrim?: dark|subtle|none, trim?, speed?} (full-bleed footage or still with cinematic drift and captions) · '
    'news_card{headline?, excerpt?, highlight?, source?, badge?, date?, url?, image?, kicker?} (article/social card with animated highlighter sweep across key text) · '
    'split{headline?, kicker?, divider?, ratio?: 0.3..0.7, left:{label?, title?, text?, image?, clip?, items?}, right:{label?, title?, text?, image?, clip?, items?}} (side-by-side in 16:9, stacked in 9:16 for before/after or comparisons). '
    'A screen scene plays a real video: clip is the "clip" path from ideacut_record (a recording Hermes made by driving a '
    'browser) or any MP4/WebM/MOV the user gave you. For desktop software, IDE/terminal tutorials, or Android/iOS, '
    'use a host recording/control tool only if it is actually available and authorized; otherwise ask for an existing recording. '
    'IDEA CUT does not itself provide native desktop or mobile control. Imported clips without an interaction log have no automatic cursor tracking. '
    'Its duration follows the clip (after trim and speed) unless set. '
    'Recordings from ideacut_record are directed automatically: smooth pointer, click ripples, labels and camera moves. '
    'Mix screen scenes with design scenes (title, features, stats, outro) so the video tells a story, not just a capture. '
    'DESIGN (optional, every scene) changes the composition without changing the template: {x, y} shift it (-0.4..0.4 of the '
    'frame), scale 0.7..1.5, rotate -8..8 degrees, motion auto|rise|fade|zoom|drift|still, easing smooth|snappy|linear, '
    'accent "#rrggbb" to give this scene its own colour, and crop {x,y,w,h} to zoom into a screenshot. Omit it for the '
    'designed default; use it when scenes would otherwise look alike. '
    'Every scene also takes narration? (one spoken sentence), duration? (seconds; omit to let it be timed automatically) and '
    'transition?: fade|slide|zoom|wipe|none. '
    'IMAGES are absolute file paths (a screenshot from ideacut_capture, or any image the user gave you). A tall full-page '
    'screenshot scrolls by itself inside the browser frame. focus zooms the camera into an area and cursor moves a pointer '
    'there and clicks; both are fractions (0..1) of the image, and ideacut_capture returns ready-made boxes for headings and buttons. '
    'For a tutorial, use one showcase per step with step:"1", cursor and focus. '
    'PROJECT: ratio 16:9 | 9:16 | 1:1 | 4:5 · theme midnight | noir | aurora | ember (dark) | paper | cloud (light) · '
    'accent "#rrggbb" (use the product\'s brand colour) · brand (small name in the corner) · '
    'music ambient | pulse | tech-launch | lofi-tutorial | hype-trend | cinematic | upbeat-short | minimal-corp | none · '
    'sfx true|false (automatic transition whooshes, cursor clicks and stat dings) · '
    'language en | id (write ALL on-screen text and narration in it) · '
    'voice true | "id-female-natural" | "id-male-casual" | "id-pro-narrator" | "id-energetic" | "en-founder" | "en-energetic" | "en-studio-female" | "en-casual-female" | {enabled, preset?, provider?, rate?, pitch?} · '
    'captions off | clean | bold-pop | karaoke (synced word-level captions with safe-zone positioning).'
)

ITEM = {'type': 'object', 'properties': {'title': {'type': 'string'}, 'text': {'type': 'string'}, 'icon': {'type': 'string'},
                                         'value': {'type': 'string'}, 'label': {'type': 'string'}}}
SCENE = {'type': 'object', 'required': ['type'], 'properties': {
    'type': {'enum': list(model.SCENES)}, 'headline': {'type': 'string'}, 'kicker': {'type': 'string'}, 'text': {'type': 'string'},
    'image': {'type': 'string'}, 'images': {'type': 'array', 'items': {'type': 'string'}}, 'items': {'type': 'array', 'items': ITEM},
    'quote': {'type': 'string'}, 'author': {'type': 'string'}, 'role': {'type': 'string'}, 'code': {'type': 'string'},
    'title': {'type': 'string'}, 'step': {'type': 'string'}, 'clip': {'type': 'string'},
    'trim': {'type': 'object', 'properties': {'start': {'type': 'number'}, 'end': {'type': 'number'}}},
    'speed': {'type': 'number'}, 'zoom': {}, 'crop': {'type': 'object', 'properties': {k: {'type': 'number'} for k in 'xywh'}}, 'url': {'type': 'string'}, 'label': {'type': 'string'}, 'cta': {'type': 'string'},
    'frame': {'enum': ['browser', 'macos', 'phone', 'none']}, 'backdrop': {'enum': list(model.BACKDROPS)}, 'layout': {'enum': ['left', 'right', 'center']}, 'align': {'enum': ['center', 'left']},
    'focus': {'type': 'object', 'properties': {k: {'type': 'number'} for k in 'xywh'}},
    'cursor': {}, 'scroll': {'type': 'number'},
    'motion': {'enum': list(model.BROLL_MOTIONS)}, 'scrim': {'enum': list(model.SCRIM_MODES)}, 'position': {'type': 'string'},
    'excerpt': {'type': 'string'}, 'highlight': {'type': 'string'}, 'source': {'type': 'string'}, 'date': {'type': 'string'}, 'badge': {'type': 'string'},
    'left': {'type': 'object'}, 'right': {'type': 'object'}, 'divider': {'type': 'string'}, 'ratio': {'type': 'number'},
    'narration': {'type': 'string'}, 'duration': {'type': 'number'}, 'transition': {'enum': list(model.TRANSITIONS)}}}
PROJECT_PROPS = {
    'title': {'type': 'string'}, 'ratio': {'enum': list(model.RATIOS)}, 'theme': {'enum': list(model.THEMES)},
    'accent': {'type': 'string'}, 'brand': {'type': 'string'}, 'url': {'type': 'string'},
    'music': {'description': 'Music style/mood (ambient, pulse, tech-launch, lofi-tutorial, hype-trend, cinematic, upbeat-short, minimal-corp, none) or {style, volume, track?, file?}.'},
    'sfx': {'type': 'boolean', 'description': 'Enable automatic transition, click, and stat-reveal sound effects.'},
    'language': {'enum': ['en', 'id']},
    'voice': {'description': 'true/false, a voice preset id (id-female-natural, id-male-casual, id-pro-narrator, id-energetic, en-founder, en-energetic, en-studio-female, en-casual-female), or {enabled, preset?, provider?, name?, rate?, pitch?}.'},
    'captions': {'description': 'Caption style: off | clean | bold-pop | karaoke (boolean true/false also accepted).'}}
PID = {'type': 'string', 'description': 'Project id. Omit to use the most recently edited project.'}

TOOLS = {
    'ideacut_create': {
        'description': 'Create an IDEA CUT video project from a storyboard. It appears immediately in the IDEA CUT page of Hermes Desktop, '
                       'where the user can watch and edit it. ' + GUIDE,
        'parameters': {'type': 'object', 'required': ['title', 'scenes'],
                       'properties': {**PROJECT_PROPS, 'scenes': {'type': 'array', 'items': SCENE}}}},
    'ideacut_edit': {
        'description': 'Revise an IDEA CUT project. The user may also edit it by hand, so read it with ideacut_get first when unsure. '
                       'ops is a list; scenes are referenced by number (1-based). '
                       '{"op":"update","scene":2,"fields":{"headline":"New words"}} (a field set to null is removed) · '
                       '{"op":"add","scene":{...},"at":3} · {"op":"remove","scene":4} · {"op":"move","scene":5,"to":2} · '
                       '{"op":"set","fields":{"theme":"paper","ratio":"9:16","music":"pulse"}} · {"op":"replace","scenes":[...]}. '
                       'Scene and project fields are the same as in ideacut_create.',
        'parameters': {'type': 'object', 'required': ['ops'],
                       'properties': {'project_id': PID, 'ops': {'type': 'array', 'items': {'type': 'object'}}}}},
    'ideacut_get': {
        'description': 'Read an IDEA CUT project as it is now (including the user\'s manual edits), or list all projects with list:true.',
        'parameters': {'type': 'object', 'properties': {'project_id': PID, 'list': {'type': 'boolean'}}}},
    'ideacut_capture': {
        'description': 'Look at a live web page before writing a storyboard: opens the URL in a headless browser and saves screenshots '
                       '(the first screen and the full page), then returns the page title, description, headings, buttons and links. '
                       'Each heading/button has a box {x,y,w,h} in fractions of the FULL-PAGE image, usable directly as a showcase focus, '
                       'and its centre as a cursor. Use the returned "full" or "top" path as a scene image. mobile:true captures the phone '
                       'layout. actions can click through the product first: [{"click":"Pricing"}]. Only capture pages the user asked '
                       'about; pages behind a login need the user\'s own screenshots instead. Every browser connection '
                       'goes through a local proxy that resolves the name, refuses private/loopback/LAN/metadata '
                       'answers and connects only to the address it just validated; WebSockets are closed.',
        'parameters': {'type': 'object', 'required': ['url'], 'properties': {
            'url': {'type': 'string'}, 'mobile': {'type': 'boolean'}, 'full_page': {'type': 'boolean'},
            'actions': {'type': 'array', 'items': {'type': 'object'}}}}},
    'ideacut_record': {
        'description': 'Film a live website by driving a real browser yourself: IDEA CUT opens the URL in headless Chrome, plays '
                       'your steps at a human pace (smooth scrolling, a gliding pointer, real clicks and typing, following links '
                       'to new pages) and records it as a HiDPI 30 fps clip plus an interaction log. Use the returned "clip" path '
                       'in a screen scene; the camera, pointer and click effects are added automatically from the log. '
                       'Look at the returned "strip" image to check what was filmed before using it. '
                       'steps (in order, max 40): {"scroll":"down"|"up"|"top"|"bottom"|pixels|"text of a section"} · '
                       '{"click":"visible text, label or CSS selector"} · {"hover":"..."} · {"type":"words","into":"field label, '
                       'placeholder or selector","submit":true?} · {"press":"Enter"} · {"wait":seconds} · {"back":true} · '
                       '{"goto":"https://..."}. Any step can add "label":"short caption" (shown beside the click), '
                       '"zoom":false (do not push in on it), "optional":true (skip it if the element is missing) and '
                       '"hold":seconds (pause after it). '
                       'AUTHENTICATED DEMOS: pass storage_state_path (a Playwright storage state JSON with cookies/localStorage) '
                       'and/or pre_steps (setup/login/cookie-dismiss steps executed BEFORE filming begins). include_auth defaults to '
                       'false so credentials and setup steps never appear in the exported video or event log. '
                       'HIGHLIGHT PACING: set auto_trim_idle:true to automatically compress dead-air stretches (> 2.0s with no '
                       'pointer, scroll or DOM change) into crisp pacing. '
                       'Plan the route first with ideacut_capture so you click real text. '
                       'Only record sites the user asked about. mobile:true films the phone layout. '
                       'Every connection goes through the same validating proxy as ideacut_capture.',
        'parameters': {'type': 'object', 'required': ['url', 'steps'], 'properties': {
            'url': {'type': 'string'}, 'steps': {'type': 'array', 'items': {'type': 'object'}},
            'mobile': {'type': 'boolean'}, 'name': {'type': 'string'},
            'storage_state_path': {'type': 'string', 'description': 'Optional path to a Playwright storage_state JSON file for authenticated demos.'},
            'pre_steps': {'type': 'array', 'items': {'type': 'object'}, 'description': 'Optional setup/login steps run before video capture starts.'},
            'include_auth': {'type': 'boolean', 'description': 'Default false: keep pre_steps out of the filmed video and telemetry.'},
            'auto_trim_idle': {'type': 'boolean', 'description': 'Compress long idle stretches (> 2.0s without pointer/scroll/DOM activity).'}}}},
    'ideacut_fetch_media': {
        'description': 'Search and download royalty-free B-roll video clips and photos directly into the project asset folder (or captures/media '
                       'when no project_id is provided) with saved license and attribution metadata. Uses keyless open sources first '
                       '(Wikimedia Commons, Internet Archive) plus optional Pexels (PEXELS_API_KEY) and Pixabay (PIXABAY_API_KEY). '
                       'All remote requests and downloads pass through the SSRF-safe DNS-pinned validator with strict MIME and size checks. '
                       'Drop returned item "path" directly into broll, photo, or split scenes.',
        'parameters': {'type': 'object', 'required': ['query'], 'properties': {
            'query': {'type': 'string', 'description': 'Search keywords for B-roll clips or photos.'},
            'project_id': PID,
            'kind': {'enum': ['video', 'photo', 'both'], 'description': 'Media type to search (default both).'},
            'count': {'type': 'integer', 'description': 'Number of files to download (1-8, default 3).'},
            'source': {'enum': ['auto', 'wikimedia', 'archive', 'pexels', 'pixabay'], 'description': 'Media source (default auto: keyless open sources first).'},
            'orientation': {'enum': ['landscape', 'portrait', 'square'], 'description': 'Optional preferred orientation for supported sources.'}}}},
    'ideacut_clip_highlights': {
        'description': 'Analyze a local video file (screen recording, podcast, demo, or downloaded clip) using FFmpeg audio energy/silence '
                       'detection and optional transcript chunks, returning ranked highlight time ranges (trim: [start, end]) ready to drop '
                       'directly into broll or screen scenes.',
        'parameters': {'type': 'object', 'required': ['video_path'], 'properties': {
            'video_path': {'type': 'string', 'description': 'Absolute path to a local MP4/WebM/MOV/MKV video file.'},
            'count': {'type': 'integer', 'description': 'Maximum highlights to return (1-12, default 5).'},
            'min_duration': {'type': 'number', 'description': 'Minimum highlight length in seconds (default 3.0).'},
            'max_duration': {'type': 'number', 'description': 'Maximum highlight length in seconds (default 12.0).'},
            'transcript': {'description': 'Optional transcript string or list of {start, end, text} chunks to boost hook scoring.'}}}},
    'ideacut_trend_capture': {
        'description': 'Capture clean cropped screenshots and structured metadata (headline, source domain, excerpt, highlight phrase, date, badge) '
                       'from one or more public URLs (articles, release notes, GitHub repos, social threads) through the SSRF-safe validating proxy. '
                       'Each returned item includes a ready-to-use "scene" object for news_card scenes.',
        'parameters': {'type': 'object', 'required': ['urls'], 'properties': {
            'urls': {'description': 'One public http(s) URL or a list of up to 6 public URLs.'},
            'mobile': {'type': 'boolean', 'description': 'Capture mobile layout when true.'}}}},
    'ideacut_preview': {
        'description': 'Render still frames of the project into one contact-sheet image (one frame per scene, or at the given times in '
                       'seconds) and return its path. Look at it to check your own work before telling the user it is ready.',
        'parameters': {'type': 'object', 'properties': {'project_id': PID, 'times': {'type': 'array', 'items': {'type': 'number'}}}}},
    'ideacut_export': {
        'description': 'Render the project to an MP4 (H.264, 30 fps) with its music and voice-over. quality: 720p | 1080p (default) | 4k. '
                       'Rendering takes roughly as long as the video itself; if it is still running you get a job id — call again with '
                       '{"job": id} to check. When it finishes, show the video by writing the returned "media" line on its own line. '
                       'Never say a video is exported before this tool returns a path.',
        'parameters': {'type': 'object', 'properties': {'project_id': PID, 'quality': {'enum': ['720p', '1080p', '4k']},
                                                         'job': {'type': 'string'}}}},
}


def register(ctx):
    jobs = {}
    lock = threading.Lock()

    def root():
        from plugins.plugin_storage import plugin_data_dir
        return Path(plugin_data_dir('ideacut'))

    def store():
        return Store(root())

    def notify(pid):
        # Only when the gateway is already live in this process: outside it the
        # event has nowhere to go, and importing the gateway there is not free.
        if 'tui_gateway.server' not in sys.modules:
            return
        try:
            from hermes_cli.plugin_events import broadcast_plugin_event
            broadcast_plugin_event('ideacut', 'changed', {'project_id': pid})
        except Exception:
            pass

    def brief(project, warnings=()):
        out = {'project_id': project['id'], 'revision': project['revision'], 'summary': model.summary(project),
               'open_in': 'Hermes Desktop → IDEA CUT'}
        if warnings:
            out['warnings'] = list(warnings)
        return out

    # ---- background work (exports)
    def start(kind, pid, work):
        with lock:
            if sum(1 for j in jobs.values() if j['state'] == 'running') >= 2:
                raise ValueError('Two renders are already running; wait for one to finish.')
            for old in [k for k, v in jobs.items() if v['state'] != 'running' and time.time() - v['started'] > 3600]:
                del jobs[old]
            jid = uuid.uuid4().hex[:10]
            jobs[jid] = {'id': jid, 'kind': kind, 'project_id': pid, 'state': 'running', 'message': 'Starting…', 'progress': 0.0, 'started': time.time()}

        def progress(message=None, fraction=None):
            with lock:
                if message is not None:
                    jobs[jid]['message'] = message
                if fraction is not None:
                    jobs[jid]['progress'] = round(fraction, 3)

        def run():
            try:
                result = work(progress)
                with lock:
                    jobs[jid].update(state='done', result=result, progress=1.0, message='Done')
            except Exception as exc:
                with lock:
                    jobs[jid].update(state='error', error=str(exc)[:600])
        threading.Thread(target=run, name='ideacut-' + kind, daemon=True).start()
        return jid

    def job_view(jid):
        with lock:
            if jid not in jobs:
                raise ValueError('Unknown job (jobs do not survive a restart). Start the export again.')
            return dict(jobs[jid])

    def run_export(project, quality, progress):
        from . import render, sound
        s = store()
        folder = s.dir(project['id'])
        notes = []
        clips = None
        if (project.get('voice') or {}).get('enabled') and any(sc.get('narration') for sc in project['scenes']):
            progress('Recording voice-over…', 0.01)
            try:
                clips = sound.narrate(project, folder / 'audio', progress)
            except RuntimeError as exc:
                # a missing TTS provider should cost the voice, not the whole video
                notes.append(f'{exc}. The video was exported without voice-over.')
        if clips:
            # a scene never ends before its sentence does
            ops = [{'op': 'update', 'scene': sc['id'], 'fields': {'duration': round(clips[sc['id']]['seconds'] + 1.0, 1)}}
                   for sc in project['scenes'] if sc['id'] in clips and sc['duration'] < clips[sc['id']]['seconds'] + 0.9]
            project = s.remember_audio(project['id'], clips,
                                       expected_revision=project['revision'], ops=ops)
            notify(project['id'])
        progress('Mixing sound…', 0.03)
        audio = sound.track(project, folder / 'audio', folder / 'audio' / 'mix.wav', user_music_dir=root() / 'music')
        name = f'{project["id"]}-r{project["revision"]}-{quality}-{time.strftime("%H%M%S")}.mp4'
        out = folder / 'exports' / name
        progress('Rendering frames…', 0.05)
        meta = render.export(project, folder / 'assets', out, quality, audio,
                             lambda done, total: progress(f'Rendering frame {done}/{total}…', 0.05 + 0.95 * done / max(1, total)))
        return {**meta, 'revision': project['revision'], 'media': 'MEDIA:' + meta['path'], **({'warnings': notes} if notes else {})}

    # ---- agent tools
    def t_create(args):
        project, warnings = store().create(args)
        notify(project['id'])
        return {**brief(project, warnings), 'next': 'Call ideacut_preview to check the frames, then ideacut_export when the user is happy.'}

    def t_edit(args):
        s = store()
        current = s.resolve(args.get('project_id'))
        project, warnings = s.edit(current['id'], args.get('ops'))
        notify(project['id'])
        return brief(project, warnings)

    def t_get(args):
        s = store()
        if args.get('list'):
            return {'projects': [{'project_id': p['id'], 'title': p['title'], 'scenes': len(p['scenes']),
                                  'seconds': round(sum(sc['duration'] for sc in p['scenes']), 1)} for p in s.list()]}
        project = s.resolve(args.get('project_id'))
        folder = s.dir(project['id'])
        exports = sorted((folder / 'exports').glob('*.mp4'), key=lambda p: p.stat().st_mtime) if (folder / 'exports').is_dir() else []
        view = {k: v for k, v in project.items() if k not in ('assets', 'narration_audio', 'created', 'updated')}
        return {'project': view, 'summary': model.summary(project), 'last_export': str(exports[-1]) if exports else None}

    def t_capture(args):
        from . import render
        s = store()
        from urllib.parse import urlparse
        import re
        host = re.sub(r'[^A-Za-z0-9.-]', '-', urlparse(str(args.get('url', ''))).hostname or 'page')[:60].strip('.-') or 'page'
        name = f'{host}-{"m-" if args.get("mobile") else ""}{time.strftime("%H%M%S")}'
        return render.capture(str(args.get('url', '')), s.captures, name, full_page=args.get('full_page', True) is not False,
                              mobile=bool(args.get('mobile')), actions=args.get('actions'))

    def t_record(args):
        from . import recorder
        from urllib.parse import urlparse
        import re
        s = store()
        host = re.sub(r'[^A-Za-z0-9.-]', '-', urlparse(str(args.get('url', ''))).hostname or 'page')[:50].strip('.-') or 'page'
        label = re.sub(r'[^a-z0-9-]+', '-', str(args.get('name') or '').lower()).strip('-')[:30]
        name = f'rec-{host}-{label + "-" if label else ""}{"m-" if args.get("mobile") else ""}{time.strftime("%H%M%S")}'
        result = recorder.record(
            str(args.get('url', '')),
            args.get('steps') or [],
            s.captures,
            name,
            mobile=bool(args.get('mobile')),
            storage_state_path=args.get('storage_state_path'),
            pre_steps=args.get('pre_steps'),
            include_auth=bool(args.get('include_auth', False)),
            auto_trim_idle=bool(args.get('auto_trim_idle', False)),
        )
        return {**result, 'next': 'Check the strip image, then use {"type":"screen","clip": <clip>} in ideacut_create or ideacut_edit.'}

    def t_fetch_media(args):
        from . import media
        s = store()
        pid = args.get('project_id')
        if pid:
            dest = s.dir(pid) / 'assets' / 'sourced'
        else:
            dest = s.captures / 'media'
        result = media.fetch_media(
            str(args.get('query') or ''),
            dest,
            kind=args.get('kind') or 'both',
            count=args.get('count') or 3,
            source=args.get('source') or 'auto',
            orientation=args.get('orientation'),
        )
        return {**result, 'next': 'Use returned item "path" values in broll, photo, or split scenes.'}

    def t_clip_highlights(args):
        from . import media
        result = media.clip_highlights(
            str(args.get('video_path') or ''),
            count=args.get('count') or 5,
            min_duration=args.get('min_duration') or 3.0,
            max_duration=args.get('max_duration') or 12.0,
            transcript=args.get('transcript'),
        )
        return {**result, 'next': 'Drop any highlight "trim": [start, end] straight into a broll or screen scene.'}

    def t_trend_capture(args):
        from . import media
        s = store()
        urls = args.get('urls') if 'urls' in args else args.get('url')
        result = media.trend_capture(urls, s.captures / 'trends', mobile=bool(args.get('mobile')))
        return {**result, 'next': 'Use each returned item "scene" object directly as a news_card scene in ideacut_create or ideacut_edit.'}

    def t_preview(args):
        from . import render
        s = store()
        project = s.resolve(args.get('project_id'))
        folder = s.dir(project['id'])
        out = folder / 'previews' / f'sheet-r{project["revision"]}-{time.strftime("%H%M%S")}.png'
        times = args.get('times') if isinstance(args.get('times'), list) and args.get('times') else None
        result = render.contact_sheet(project, folder / 'assets', out, times[:16] if times else None)
        return {**result, 'summary': model.summary(project), 'hint': 'Open the image to inspect the frames.'}

    def t_export(args):
        if args.get('job'):
            jid = str(args['job'])
        else:
            project = store().resolve(args.get('project_id'))
            quality = args.get('quality') or '1080p'
            if quality not in ('720p', '1080p', '4k'):
                raise ValueError('quality must be 720p, 1080p or 4k')
            jid = start('export', project['id'], lambda progress: run_export(project, quality, progress))
        deadline = time.time() + 50
        while time.time() < deadline:
            view = job_view(jid)
            if view['state'] != 'running':
                break
            time.sleep(0.5)
        view = job_view(jid)
        if view['state'] == 'done':
            return {'done': True, **view['result'], 'say': 'Put the "media" value on its own line in your reply so the video plays in chat.'}
        if view['state'] == 'error':
            raise RuntimeError(view['error'])
        return {'done': False, 'job': jid, 'message': view['message'], 'progress': view['progress'],
                'next': 'Still rendering. Call ideacut_export again with {"job": "%s"} to check.' % jid}

    def tool(handler):
        def call(args, **kwargs):
            try:
                # Native host dispatch can already own an asyncio event loop.
                # Playwright's sync API must execute on a fresh worker thread.
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    result = handler(dict(args or {}))
                else:
                    with ThreadPoolExecutor(max_workers=1, thread_name_prefix='ideacut-tool') as worker:
                        result = worker.submit(handler, dict(args or {})).result()
                return json.dumps(result, ensure_ascii=False)
            except (model.StoryboardError, ValueError, KeyError, RuntimeError) as exc:
                return json.dumps({'error': str(exc).strip('\'"')}, ensure_ascii=False)
            except Exception as exc:
                return json.dumps({'error': f'{type(exc).__name__}: {exc}'[:600]}, ensure_ascii=False)
        return call

    handlers = {'ideacut_create': t_create, 'ideacut_edit': t_edit, 'ideacut_get': t_get, 'ideacut_capture': t_capture,
                'ideacut_record': t_record, 'ideacut_fetch_media': t_fetch_media, 'ideacut_clip_highlights': t_clip_highlights,
                'ideacut_trend_capture': t_trend_capture, 'ideacut_preview': t_preview, 'ideacut_export': t_export}
    for name, schema in TOOLS.items():
        ctx.register_tool(name=name, toolset='ideacut', schema={'name': name, **schema}, handler=tool(handlers[name]))

    # ---- Desktop page RPCs
    def r_projects(params, **kwargs):
        import re
        s = store()
        with lock:
            active = {j['project_id'] for j in jobs.values() if j['state'] == 'running'}
        items = []
        for p in s.list():
            revisions = []
            for path in (s.dir(p['id']) / 'exports').glob('*.mp4'):
                match = re.fullmatch(re.escape(p['id']) + r'-r(\d+)-(?:720p|1080p|4k)-\d{6}\.mp4', path.name)
                try:
                    if match and path.is_file() and path.stat().st_size:
                        revisions.append(int(match[1]))
                except OSError:
                    continue
            status = ('rendering' if p['id'] in active else 'exported' if p['revision'] in revisions
                      else 'modified' if revisions else 'draft')
            items.append({'id': p['id'], 'title': p['title'], 'ratio': p['ratio'], 'theme': p['theme'],
                          'revision': p['revision'], 'status': status, 'updated': p.get('updated'),
                          'scenes': len(p['scenes']), 'seconds': round(sum(sc['duration'] for sc in p['scenes']), 1)})
        return items

    def r_project(params, **kwargs):
        s = store()
        project = s.get(params['project_id'])
        return {'project': project, 'history': s.can(project['id'])}

    def r_edit(params, **kwargs):
        s = store()
        action = params.get('action', 'edit')
        if action in ('undo', 'redo'):
            project, warnings = s.step(params['project_id'], action), []
        else:
            project, warnings = s.edit(params['project_id'], params['ops'])
        return {'project': project, 'warnings': warnings, 'history': s.can(project['id'])}

    def r_create(params, **kwargs):
        project, warnings = store().create(params['storyboard'])
        return {'project': project, 'warnings': warnings}

    def r_delete(params, **kwargs):
        # Nothing in the page uses this, and a stray call must never destroy a project.
        raise ValueError('deleting a project from the page is disabled in this build; project folders stay in the plugin data folder')

    def r_asset(params, **kwargs):
        path = store().asset_path(params['project_id'], params['name'])
        kind = mimetypes.guess_type(path.name)[0] or ('video/mp4' if path.suffix == '.mp4' else 'image/png')
        return {'name': path.name, 'url': f'data:{kind};base64,' + base64.b64encode(path.read_bytes()).decode()}

    def r_export(params, **kwargs):
        project = store().get(params['project_id'])
        quality = params.get('quality') or '1080p'
        if quality not in ('720p', '1080p', '4k'):
            raise ValueError('quality must be 720p, 1080p or 4k')
        return {'job': start('export', project['id'], lambda progress: run_export(project, quality, progress))}

    def r_job(params, **kwargs):
        return job_view(params.get('job'))

    def r_info(params, **kwargs):
        from . import render
        problems = []
        for check in (render.browser_path, render.ffmpeg_path):
            try:
                check()
            except RuntimeError as exc:
                problems.append(str(exc))
        return {'version': VERSION, 'data': str(root()), 'problems': problems}

    for name, handler in (('projects', r_projects), ('project', r_project), ('edit', r_edit), ('create', r_create),
                          ('delete', r_delete), ('asset', r_asset), ('export', r_export), ('job', r_job), ('info', r_info)):
        ctx.register_rpc(name, handler)
