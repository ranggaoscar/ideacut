# Installing IDEA CUT

## 1. Prerequisites

| Need | Check |
|---|---|
| Google Chrome or Microsoft Edge | Already on Windows and most Macs. Set `IDEACUT_BROWSER` to a Chromium executable to use another one. |
| FFmpeg on `PATH` | `ffmpeg -version` |

## 2. Install the plugin

```sh
hermes plugins install <public-https-git-url> --ref <full-40-character-SHA> --yes-deps --enable
hermes plugins doctor ideacut --ci
hermes plugins validate <installed-plugin-directory> --install-deps
```

Replace `<public-https-git-url>` with this repository's URL and `<full-40-character-SHA>` with the release commit. A local Git `file://` URL with an exact SHA is how the candidate was tested in a fresh `HERMES_HOME`; a bare directory path is not a verified install route.

`--yes-deps` consents to declared dependencies during installation. Validator `--install-deps` also installs dependencies; use it in an isolated home for preflight. IDEA CUT uses the browser you already have, so `playwright install` is **not** needed.

Catalog-managed updates use `hermes plugins update ideacut`. A custom `--ref` pin does not automatically move; follow the supported reinstall workflow at a reviewed commit, with a project-data backup. Do not overwrite an active install as a shortcut.

## 3. Enable both halves

- **Agent half** — add `ideacut` to `plugins.enabled` in the Hermes config (or enable it in Capabilities → Plugins), then start a **new** chat session so the six `ideacut_*` tools are loaded.
- **Desktop half** — Capabilities → Plugins → enable **IDEA CUT**. A sidebar entry "IDEA CUT" appears. If it does not, use **Rescan**.

## 4. First video

In any Hermes chat:

> Make a 45-second video presenting https://your-site.com — capture it first, keep it editable, export Full HD.

Capture refuses localhost, private networks and cloud-metadata addresses. Pages behind a login need your own screenshots.

Open **IDEA CUT** in the sidebar to watch, edit and export.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Page says the agent half is not running | Enable `ideacut` for this profile and restart the gateway |
| "needs Google Chrome or Microsoft Edge" | Install one, or set `IDEACUT_BROWSER` |
| "needs FFmpeg on PATH" | Install FFmpeg and restart Hermes so it sees the new `PATH` |
| A site cannot be captured (bot check, login) | Give Hermes your own screenshots; any image path works as a scene image |
| Exported without voice-over | Configure a text-to-speech provider in Hermes; the export result says why it was skipped |

## Where things are

`<hermes home>/plugin-data/ideacut/projects/<id>/` holds `project.json`, `assets/`, `audio/` and `exports/`. Removing the plugin does not delete your projects.
