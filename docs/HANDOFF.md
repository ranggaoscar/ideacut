# IDEA CUT 1.0 — handoff

> Historical rebuild handoff below. The later [release review](RELEASE-REVIEW.md)
> supersedes its test counts, capture-security claims and readiness statements.
> Current WIP rejects all capture hostnames; native acceptance remains partial.

Written 2026-11-10 for the next agent (Rock Design / Hermes) or person picking this up.

## State

- `main` = `rebuild/v1` = IDEA CUT **1.0.0**. The previous 0.3.x work is preserved in commit `888ae7a`.
- Installed in Hermes at `%LOCALAPPDATA%/hermes/plugins/ideacut`, pinned to a commit of this repo. Python dependencies are installed. The gateway reported: *plugins reloaded, tools available from the next session*.
- Tests: `python -m unittest discover -s tests -t .` (33 pass, includes a real MP4 export) and `node tests/desktop.mjs`. `hermes plugins validate . --json` is clean apart from the internal TTS import warning.

## Verified

| What | How |
|---|---|
| capture → create → preview → export through the six agent tools | driven through the registered tool handlers with the Hermes Python |
| Voice-over in Indonesian and English, music, ducking | two exported demos in `exports/` (`demo-art-rent-car-id.mp4`, `-en.mp4`) |
| Desktop page: library, live preview, theme change, export panel | browser harness running the real `plugin.js` against the real RPCs |

## NOT verified — do these first

1. **The page inside real Hermes Desktop.** Capabilities → Plugins → enable **IDEA CUT** (Rescan if the sidebar entry is missing) → open it. Watch for: styling against the app theme, `ctx.os.pickOpenPath`, `host.composer.insertText`.
2. **A real chat run.** New session → "Make a 45-second video presenting https://www.artrentcar.com, capture it first, English text and English voice-over." Confirm the model calls `ideacut_capture` → `ideacut_create` → `ideacut_preview` → `ideacut_export` and that the `MEDIA:` line plays in chat.
3. **Tool timeout.** `ideacut_export` waits up to 50 s, then returns a job id to poll. If the host's tool timeout is shorter, lower the wait in `t_export` (`__init__.py`).
4. **Live refresh.** Edits made by the agent should appear in an open editor within ~1.5 s (polling) or instantly (the `plugin.ideacut.changed` event).

## How to update the installed copy

The install is pinned, so `hermes plugins update` refuses. After committing:

```sh
python scripts/build.py     # only if desktop/player.js or desktop/page.js changed
hermes plugins install "file://D:/HERMES%20DESIGN%20AGENT/PROJECT%20BOARD/IDEA%20CUT" --force --ref <40-char SHA> --yes-deps --enable
```

Then start a new chat session; Rescan in Capabilities → Plugins if the page looks stale.

## Language

`language: "en" | "id"` on the project. It tells the agent which language to write the on-screen text and narration in, and picks a matching voice when Hermes' TTS provider is Edge (`en-US-AriaNeural`, `id-ID-GadisNeural`; a full Edge voice name in `voice.name` overrides it). Other providers keep the user's configured voice. The picker is in the page under Look & sound → Voice language. Translating existing on-screen text is the agent's job ("translate this video to English").

## Design rules to keep

- A storyboard says what a scene **is**, never where pixels go. No x/y layers, no approval tokens.
- One renderer: `desktop/player.js`. `desktop/plugin.js` is generated — never edit it by hand.
- Adding a scene type = a builder in `player.js` + an entry in `model.SCENES` + a row in `FIELDS` in `page.js`; `tests/desktop.mjs` fails if they disagree.

## Known gaps, in priority order

1. Screen **recordings** (video clips) as scene media — today only still images with animated cursor/zoom.
2. Sound in the live preview.
3. Faster export (parallel pages), about 2× realtime at 1080p now.
4. Capture cannot pass bot checks (magrade.co.id) and does not log in — by design; users supply screenshots.
5. Capture policy has changed during final review: localhost/LAN, metadata and all domain names are now blocked. Only globally routable IP literals pass the preflight. This is a fail-closed stopgap, not working DNS-pinned website capture.

## Operational warning

After any hung render or audio command on Windows, check `tasklist | findstr ffmpeg`. An orphaned FFmpeg once kept writing a temp file to 155 GB. Every FFmpeg call now has a hard `-t` and a timeout.
