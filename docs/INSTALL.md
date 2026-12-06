# Installing IDEA CUT v2.0

## 1. Prerequisites

| Need | Check |
|---|---|
| Google Chrome or Microsoft Edge | Already on Windows and most Macs. Set `IDEACUT_BROWSER` to a Chromium executable to use another one. |
| FFmpeg & ffprobe on `PATH` | `ffmpeg -version` |
| Python packages | `Pillow`, `numpy`, `playwright` (declared in `plugin.yaml`), plus optional `edge-tts` for built-in free EN/ID narration |

## 2. Optional BYOK Environment Variables

IDEA CUT works completely out of the box with zero API keys (Edge TTS, offline music/SFX, Wikimedia Commons & Internet Archive). Add any of these environment variables to unlock additional studio providers:

- **Voice-Over (TTS):**
  - `ELEVENLABS_API_KEY` — ElevenLabs multilingual voices + timestamp alignment
  - `GEMINI_API_KEY` — Gemini TTS voices
  - `GOOGLE_TTS_API_KEY` — Google Cloud TTS voices
  - `IDEACUT_TTS_PROVIDER` — Force default provider (`auto`, `edge`, `elevenlabs`, `gemini`, `google`, `kokoro`, `hermes`)
- **Stock B-Roll & Photos (`ideacut_fetch_media`):**
  - `PEXELS_API_KEY` — Pexels HD stock video & photo search
  - `PIXABAY_API_KEY` — Pixabay stock video & photo search

## 3. Install the plugin

```sh
hermes plugins install <public-https-git-url> --ref <full-40-character-SHA> --yes-deps --enable
hermes plugins doctor ideacut --ci
hermes plugins validate <installed-plugin-directory> --install-deps
```

`IDEA CUT` uses the Chrome or Edge browser already installed on your machine, so `playwright install` is **not** needed.

## 4. Enable both halves

- **Agent half** — add `ideacut` to `plugins.enabled` in the Hermes config (or enable it in Capabilities → Plugins), then start a **new** chat session so all 10 `ideacut_*` tools are loaded.
- **Desktop half** — Capabilities → Plugins → enable **IDEA CUT**. A sidebar entry "IDEA CUT" appears. If it does not, use **Rescan**.

## 5. Custom Music Tracks

Drop any `.mp3`, `.wav`, `.ogg`, `.m4a`, `.aac`, or `.flac` track into:

```text
<hermes home>/plugin-data/ideacut/music/<mood>/
```

Valid mood folders: `tech-launch`, `lofi-tutorial`, `hype-trend`, `cinematic`, `upbeat-short`, `minimal-corp`. User tracks are automatically preferred over built-in beds for that mood.

## 6. Where things are

`<hermes home>/plugin-data/ideacut/projects/<id>/` holds `project.json`, `assets/` (including `assets/sourced/` with `.license.json`), `audio/` (including `<scene>_words.json` word timestamps), `previews/`, and `exports/`. Removing the plugin does not delete your projects.
