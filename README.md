![IDEA CUT — Turn conversations into cinematic videos](assets/brand/covers/readme-hero.png)

# IDEA CUT

**The agentic video production studio inside Hermes.**

Turn conversations into cinematic product demos, tutorials, and trend-driven social videos — with real browser recordings, royalty-free B-roll, EN/ID voice-overs, word-level kinetic captions, mood music, SFX, and a live Desktop editor.

Created by **ROCK** · MIT · **v2.0.0**

## A look inside

![Gallery](assets/brand/screenshots/01-gallery.png)
![Studio](assets/brand/screenshots/02-studio.png)
*Gallery home and Studio workspace inside Hermes Desktop.*

![Real screen recording output](assets/brand/screenshots/03-export.png)
*Real screen-recorded walkthrough exported directly to MP4.*

![v2.0 macOS product demo](assets/brand/screenshots/04-v2-macos-demo.png)
*v2.0 16:9 product demo export: `macos` browser chrome, warm `gradient` backdrop, synthetic cursor, and synced `clean` captions.*

![v2.0 9:16 trend and social showcase](assets/brand/screenshots/05-v2-trend-showcase.png)
*v2.0 9:16 vertical trend export: `news_card` highlight sweep, `broll` with `bold-pop` word-level captions, and `split` comparison.*

[Brand assets](assets/brand/) · [v2.0 Workflows](docs/V2.0-WORKFLOWS.md) · [Installation](docs/INSTALL.md)

**Status: v2.0.0 — Full agentic video studio for product demos & social content.** Ten agent tools, 15 typed scenes, zero-API-key EN/ID voice-over with word timestamps, mood music + CC0 SFX with FFmpeg auto-ducking, word-level kinetic captions, Smart Recorder v2, and local 720p / 1080p / 4K MP4 export — 100% backward compatible with v1.2 projects. Read [Known limits](#known-limits) before relying on it.

You describe the video in chat. Hermes researches, captures, writes a storyboard, previews frames, and renders the video. It appears in the IDEA CUT gallery; you open it, tweak anything by hand or by asking, and export an MP4.

**Hermes is the AI. IDEA CUT is the creative workspace.** There is one place to talk: Hermes Chat. The IDEA CUT page is a gallery and an editor — it has no chat box of its own, and nothing in it is sent anywhere without you pressing send in the real chat.

## What's new in v2.0

- **Multi-provider EN & ID voice-over bank:** `edge` zero-API-key default (`edge-tts`) plus BYOK `elevenlabs`, `gemini`, `google`, and optional local CPU `kokoro`, with 8 curated voice presets (`id-female-natural`, `id-male-casual`, `id-pro-narrator`, `id-energetic`, `en-founder`, `en-energetic`, `en-studio-female`, `en-casual-female`) and per-word timestamps (`<scene>_words.json`).
- **Music mood catalog, CC0 SFX & auto-ducking:** Structured `assets/audio/catalog.json` with 6 moods (`tech-launch`, `lofi-tutorial`, `hype-trend`, `cinematic`, `upbeat-short`, `minimal-corp`), local user drop-in tracks, offline procedural fallback (`ambient`, `pulse`), 5 bundled CC0 SFX (`whoosh`, `click`, `pop`, `ding`, `rise`), and FFmpeg `sidechaincompress` auto-ducking under narration.
- **Word-level kinetic captions:** Project-level `captions` (`off`, `clean`, `bold-pop`, `karaoke`) rendered directly inside `desktop/player.js` with safe-zone positioning across `9:16`, `4:5`, `1:1`, and `16:9`.
- **3 new typed scenes + Studio controls:** `broll` (Ken Burns/drift full-bleed clip or photo with scrim), `news_card` (article/repo card with source badge and animated highlighter sweep), and `split` (side-by-side or stacked comparison), all editable from the Studio sidebar.
- **Smart Recorder v2:** Authenticated recording support via `storage_state_path` and `pre_steps` (with `include_auth: false` default so setup/login is never filmed or logged), telemetry-based `auto_trim_idle`, `macos` window chrome, and `gradient` studio backdrops.
- **3 new content-creation tools:** `ideacut_fetch_media` (keyless Wikimedia Commons & Internet Archive + optional Pexels/Pixabay B-roll with saved license JSON), `ideacut_clip_highlights` (FFmpeg audio-energy + transcript highlight ranking), and `ideacut_trend_capture` (clean URL screenshot + structured headline/excerpt extraction for `news_card`).

See [docs/V2.0-WORKFLOWS.md](docs/V2.0-WORKFLOWS.md) for full end-to-end SaaS Product Launch (16:9 EN) and Vertical Trend Breakdown (9:16 ID) workflows.

## How it works

### Capture or source from what fits the story

- **Website / web app demos:** `ideacut_record` drives headless Chromium at HiDPI 30 fps with click, scroll, hover, typing, and navigation steps, optional `storage_state_path` / `pre_steps`, and `auto_trim_idle: true`. Real footage and its interaction log drive automatic camera push-ins and cursor ripples.
- **Trend & social breakdowns:** `ideacut_trend_capture` extracts clean cropped article/repo screenshots + structured metadata for `news_card`, while `ideacut_fetch_media` downloads royalty-free B-roll with attribution JSON for `broll` and `split` scenes.
- **Existing footage & highlights:** Import local MP4/WebM/MOV clips into `screen` or `broll`, or run `ideacut_clip_highlights` to find top `trim: [start, end]` segments by audio energy and transcript markers.
- **Desktop software & mobile:** Use an authorized host recording tool or device recording and import the footage into `screen` scenes; IDEA CUT does not control native desktop or mobile OS UIs.

1. **Describe** — say what the video is about in Hermes Chat. In the IDEA CUT page, **Create with Hermes** opens a chat and places the caret in the composer.
2. **Capture & source** — Hermes records web flows, captures trend pages, or fetches royalty-free B-roll through validated public-IP network connections.
3. **Create** — Hermes writes a storyboard of typed scenes. The project appears in the IDEA CUT gallery immediately.
4. **Collaborate** — play the live preview, edit copy, timing, captions, voice preset, music mood, SFX, and scene framing in Studio, or press **Edit with Hermes** (shared undo/redo across Chat and Desktop).
5. **Export** — render frame-accurate H.264/AAC MP4 (720p, 1080p, or 4K) in `16:9`, `9:16`, `1:1`, or `4:5` with narration, auto-ducked music, SFX, and synced captions.

## Agent tools (10)

| Tool | Does |
|---|---|
| `ideacut_capture` | Screenshot a public web page (desktop or mobile) and return headings, buttons, and normalized focus/cursor boxes |
| `ideacut_record` | Record HiDPI 30 fps browser walkthrough + interaction log (`storage_state_path`, `pre_steps`, `include_auth: false` default, `auto_trim_idle`) |
| `ideacut_fetch_media` | Search & download royalty-free B-roll video clips and photos (Wikimedia Commons & Internet Archive keyless; optional Pexels/Pixabay) with saved license JSON |
| `ideacut_clip_highlights` | Analyze a local video via FFmpeg audio energy/silence + optional transcript chunks to return ranked `trim: [start, end]` highlights |
| `ideacut_trend_capture` | Capture clean cropped screenshot + headline, source domain, date, badge, and excerpt from a public URL for `news_card` scenes |
| `ideacut_create` | Create a project from a typed storyboard (appears immediately in Hermes Desktop) |
| `ideacut_edit` | Revise scenes or project settings (shared undo/redo with Desktop Studio edits) |
| `ideacut_get` | Read the current project state (including manual edits) or list all projects |
| `ideacut_preview` | Render a contact sheet so the agent can visually verify framing and safe zones before export |
| `ideacut_export` | Render the final H.264/AAC MP4 (720p, 1080p, or 4K) with narration, auto-ducked music, SFX, and word-level captions |

## Scene types (15)

A storyboard only describes what each scene **is** and what it **says** — layout, typography, camera motion, safe zones, and transitions are handled inside the single visual renderer (`desktop/player.js`):

| Scene | Purpose |
|---|---|
| `title` / `outro` | Animated headline, kicker, logo, call-to-action pill |
| `showcase` | Screenshot in `browser`, `macos`, `phone`, or `none` frame with optional `gradient` backdrop, auto-scroll, `focus` zoom, and synthetic `cursor` click |
| `screen` | Real browser recording or imported MP4/WebM/MOV clip with automatic camera push-ins, cursor ripples, URL tracking, `trim`, `speed`, `crop`, `zoom`, `macos` chrome, and `gradient` backdrop |
| `broll` | Full-bleed video clip or photo with Ken Burns / zoom / drift motion, dark or subtle scrim, optional kicker/headline, and synced captions |
| `news_card` | Captured article, release note, GitHub repo, or social post card with source badge and an animated highlighter sweep across key text |
| `split` | Two-panel comparison layout (side-by-side in `16:9`/`1:1`, stacked in `9:16`/`4:5`) supporting visual vs visual or visual vs key metrics |
| `features` · `steps` · `stats` | Feature cards, numbered walkthrough rail, animated counting stats |
| `statement` · `quote` | Bold thesis line; customer testimonial |
| `code` | Typing terminal or syntax-highlighted editor window |
| `photo` · `gallery` | Full-bleed picture; 3D isometric screenshot wall |

Six themes (`midnight`, `noir`, `aurora`, `ember`, `paper`, `cloud`), optional per-scene `design` art direction (`x`, `y`, `scale`, `rotate`, `motion`, `easing`, `accent`, `crop`), and four aspect ratios (`16:9`, `9:16`, `1:1`, `4:5`).

## Optional environment variables (BYOK)

None are required — Edge TTS, offline music/SFX, Wikimedia Commons, and Internet Archive work out of the box with zero API keys:

| Variable | Optional capability |
|---|---|
| `ELEVENLABS_API_KEY` | Studio narration via ElevenLabs (`voice.provider: "elevenlabs"`) with word timestamp alignment |
| `GEMINI_API_KEY` | Studio narration via Gemini TTS (`voice.provider: "gemini"`) |
| `GOOGLE_TTS_API_KEY` | Narration via Google Cloud Text-to-Speech (`voice.provider: "google"`) |
| `IDEACUT_TTS_PROVIDER` | Override default TTS provider (`auto`, `edge`, `elevenlabs`, `gemini`, `google`, `kokoro`, `hermes`) |
| `PEXELS_API_KEY` | Additional stock B-roll videos & photos in `ideacut_fetch_media` |
| `PIXABAY_API_KEY` | Additional stock B-roll videos & photos in `ideacut_fetch_media` |
| `IDEACUT_BROWSER` | Custom Chromium, Google Chrome, or Microsoft Edge executable path |

Drop custom `.mp3`, `.wav`, `.ogg`, or `.m4a` tracks into `<plugin-data>/ideacut/music/<mood>/` to expand or override any music mood locally.

## Requirements

- Hermes Agent (`>=0.23.0`) with Hermes Desktop
- Google Chrome or Microsoft Edge (already installed on most machines)
- [FFmpeg](https://ffmpeg.org/download.html) (`ffmpeg` and `ffprobe`) on `PATH`
- Python packages `Pillow`, `numpy`, `playwright` (declared in `plugin.yaml`); optional `edge-tts` for zero-API-key neural voice-over

See [docs/INSTALL.md](docs/INSTALL.md).

## Privacy & security

- Everything renders locally. No cloud video service, no telemetry, no uploads.
- `ideacut_capture`, `ideacut_record`, and `ideacut_trend_capture` run headless Chromium through a loopback-only validating proxy: every hostname is resolved once, private/loopback/LAN/cloud-metadata addresses are refused per connection (including redirects and subresources), and WebSockets and service workers are blocked. This is an in-process network boundary, not an OS sandbox.
- Authenticated recordings (`storage_state_path`, `pre_steps`) default to `include_auth: false` so login steps are excluded from video frames and telemetry logs. Recording does not bypass bot checks or CAPTCHAs.
- `ideacut_fetch_media` searches Wikimedia Commons / Internet Archive (or optional Pexels / Pixabay if keys are set) and downloads assets via DNS-pinned public-IP connections into `<plugin-data>/ideacut/projects/<id>/assets/` with attribution metadata.
- Voice-over is optional and off by default. When enabled, narration text is sent only to the selected TTS provider (`edge-tts` by default, or optional BYOK ElevenLabs / Gemini / Google Cloud, or local CPU `kokoro`).
- Built-in procedural music and bundled SFX (`assets/audio/sfx/*.wav`) are CC0/locally synthesized. Imported assets, fetched stock media, fonts, TTS output, and separately installed browser/FFmpeg builds retain their own licenses.
- Projects live in Hermes plugin data (`plugin-data/ideacut/projects/<id>/`) as plain JSON and copied local assets.

## Development

```sh
python scripts/build.py                      # rebuild desktop/plugin.js after editing player.js or page.js
python -m unittest discover -s tests -t .    # full model, sound, captions, recorder, media & security suite
node tests/desktop.mjs                       # Desktop module contract and Python/JS model parity
hermes plugins validate . --json             # Hermes plugin manifest, tool & security preflight
```

| File | Role |
|---|---|
| `model.py` | Storyboard schema (15 scenes), captions/voice/SFX config, forgiving validation |
| `store.py` | Projects on disk, asset import, word-timestamp persistence, undo history |
| `render.py` | Headless-Chrome frames, MP4 export, contact sheets, SSRF-safe capture & HTTP helpers |
| `recorder.py` | Smart Recorder v2 (authenticated setup, interaction telemetry, `auto_trim_idle`) |
| `sound.py` | Multi-provider EN/ID TTS + word timestamps, music catalog, CC0 SFX, auto-ducking |
| `media.py` | Royalty-free B-roll sourcing, FFmpeg highlight detection, trend URL capture |
| `__init__.py` | 10 Hermes agent tools and Desktop RPCs |
| `desktop/player.js` | Single visual renderer (15 scenes, kinetic captions, macOS chrome, backdrops) |
| `desktop/page.js` | Desktop UI: gallery home, Studio sidebar controls, chat handoff |
| `desktop/plugin.js` | Generated bundle (`player.js` + `page.js`) loaded by Hermes Desktop |

## Known limits

- Original clip audio is discarded on import; narration, music, and SFX are mixed separately. Native desktop/mobile OS control requires external host tools or user-supplied recordings. Recording does not bypass bot checks or CAPTCHAs.
- The live preview in Desktop Studio is silent; music, SFX, and narration are mixed into the exported MP4 (and voice-over can extend scene durations to fit spoken lines).
- Render speed depends on the host device and scene complexity. Encoding enforces a 10-minute watchdog, a 2 GiB video-output limit, and a 256 MB soundtrack limit; these are safety guards rather than an OS disk quota.
- Text looks best with Inter or Segoe UI Variable installed; other systems fall back to their system sans-serif font.
- The Desktop page layout, card status, and chat handoff are verified in a stubbed fixture harness; treat live Desktop Studio click-through as beta.
- Deleting a project from the Desktop page is disabled on purpose; projects stay in the plugin data folder.

Independent software for Hermes Agent. Hermes/Nous is the host platform, not IDEA CUT's author or endorser.
