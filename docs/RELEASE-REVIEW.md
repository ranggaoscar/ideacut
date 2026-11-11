# IDEA CUT — release review

> **v1.1 update (branch `release/v1.1`): CONDITIONAL GO.** The v1.0 audit below is kept as
> history. Capture is restored with real transport pinning, the creative engine and the
> Composition editor are implemented, 29 tests pass, and a real 1080p export was produced
> and reopened. The remaining gate is Desktop click-through plus a real sub-90-second demo.
> Details in **v1.1 status** at the end of this file.

## v1.0 audit (historical)

**Decision at that time: NO-GO for public release / hackathon submission of this build.**

This is a bounded review of the existing rebuild, not a new architecture. Local source fixes remain uncommitted and are NOT loaded by the active native host. No public repository, push, PR, upload or submission was performed. The older sealed review package was not changed.

## 1. Build identity and comparison

- Source branch `main`, starting HEAD `c9e08530af4c1e8a5b5228ab42438dab3742127a`, version 1.0.0.
- Previous source checkpoint `888ae7a`; rebuild `6f6983a` replaces layer/timeline engine with typed scenes and a browser player. Old runtime evidence is not acceptance evidence for v1.
- Six current tools: create, edit, get, capture, preview, export. Manual editing RPCs and undo/redo remain in source; registered-route tests cover shared state and history.
- Earlier source included local video import, source trim/split, per-layer/multitrack editing, proposal/expected-revision gates, conversation workspace identity, media ownership registry and Windows secure-file lifetime mechanisms. Those modules are absent from the rebuilt tree. Do not claim v0.3.1 security hardening is preserved merely because the new suite passes.
- Chat-authored storyboards and direct chat revisions remain; old proposal/approval interaction is not equivalent to the new direct-edit tool.
- New preview is silent. Visual renderer is shared but narration can change timing during export; native preview/export parity is not signed off. No screen recorder or true 3D editor exists; CSS perspective is presentation, not a 3D editing system.

## 2. Native Hermes acceptance

QA-only project: `qa-release-review-art-rent-car-i-da09`.

| Gate | Result |
|---|---|
| Real registered tool create/read | PASS in active Hermes |
| Tool revision + persisted read-back | PASS, r3 scene1 and scene6 match requested changes |
| Export and re-export | PASS: r2 and r3, 1920x1080, H.264/AAC, 30fps, 1557 frames, 51.9s; jobs report done/errors=[] |
| Artifact independent decoding | PASS for both exports, FFmpeg decode exit 0 |
| Project visible in Desktop library | Observed earlier in native Desktop |
| Native capture ART domain | FAIL in active build: Playwright Sync API in an active asyncio loop |
| Source async dispatch regression | PASS, handler moves to worker thread when a loop is active; not installed in host |
| Manual editor edit, preview playback, reopen | NOT VERIFIED; ambiguous/stale UI targeting was stopped rather than clicking unrelated tabs |
| Full natural capture → create → manual edit → chat revision → preview → re-export → reopen | NOT PASSED |

The screenshots used by the QA video came from a separate authorized browser visit, NOT a successful ideacut_capture call. The fleet screenshot attempt duplicated the hero and was not treated as fleet evidence. The natural website-capture journey must not be inferred from the partial result.

## 3. Original English and Indonesian videos

Actual output metadata and contact sheets were inspected independently:

| Video | Container facts | Visual-only reviewer score |
|---|---|---|
| English | 54.0s, 1920x1080, H.264 30fps, AAC; decode exit 0 | 7/10 |
| Indonesian | 61.1s, 1920x1080, H.264 30fps, AAC; decode exit 0 | 7/10 |

Scores are subjective still-frame/product presentation judgments, not an audio or continuous-motion certification. Both look coherent and usable: dark burgundy/charcoal, orange emphasis, restrained headlines, floating browser/phone framing, website fleet and booking content. They are competent product explainers, not yet a compelling proof of the native AI editing workflow.

Main weakness: dense website body copy/pricing/footer details become too small inside mockups. Large headlines and primary CTAs read better. Sparse samples show transient partial text/empty transition moments; those are NOT proof of persistent clipping or missing third steps. Do not alter transition timing solely from contact sheets.

Audio streams exist; full decodes pass. Earlier volume analysis reports English mean -23.2 dB / peak -4.3 dB, Indonesian mean -22.9 dB / peak -5.1 dB. These measurements do not establish natural voice delivery or music balance. Repeated video-model responses described wrong brands/footage or contradictory audio; their subjective audio/motion conclusions were rejected. **Voice naturalness, music balance and continuous motion remain unverified by reliable playback review.** No speculative re-render or destructive overwrite of the original demos was performed.

Both output videos are under the official 90-second cap, but neither alone demonstrates native prompt/edit/reopen; a product-output clip is not a complete plugin-working walkthrough.

## 4. Security and reliability

### Source changes verified by tests

- Capture fails closed for domain names, localhost/LAN, metadata/non-global IP destinations. Current preflight accepts only globally routable IP literals. This closes the simple hostname/rebinding path by disabling the feature; it is NOT DNS-pinned domain capture.
- Request routing applies destination guards; service workers and WebSockets are blocked. Redirect/subresource network adversarial tests have not been run end to end. Routing is not an OS egress sandbox; proxy/transport behavior is not comprehensively verified.
- Chromium sandbox enabled; real source render test succeeds with it.
- Encoder watchdog at 600 seconds, frame-loop deadline, early-exit checks and a polled 2 GiB video staging cap. Frames stream to FFmpeg instead of accumulating on disk. This is not a hard total-disk/process-tree bound across Chromium, TTS and audio mixing.
- Export writes a private sibling staging path and publishes with an atomic no-replace hard link; tests preserve existing output and exercise failure cleanup.
- JSON writes use unique same-directory temporary files, fsync and atomic replacement (individual-file atomicity, not multi-file or cross-process transactional storage).
- Image dimensions are rejected before decode; size/path/traversal regressions included.
- Narration completion now validates the expected revision and applies timing/audio under one store lock. Intervening edits abort before stale timing/audio attachment; normal save/reopen also tested. This does not solve every concurrent audio-file or cross-process race.

### Remaining release blockers / limits

1. Domain capture must be safely restored and network tested, or explicitly removed from release promises with an approved narrower screenshot-first scope. Do not reopen localhost/LAN to make the demo work.
2. Media import still validates/reads/reopens source paths separately; source/symlink/ancestor replacement races are not comprehensively closed. Old ownership/snapshot protections are not present in v1.
3. Audio/TTS pipeline lacks a verified whole-job disk quota/process-tree cleanup guarantee. Concurrent same-project audio mix paths remain a risk. The 155 GB incident class is not proven eliminated end to end.
4. Optional TTS relies on undocumented `tools.tts_tool` imports; validator emits a catalog rule 9 warning. No compatibility floor has been proven for a public release.
5. Bounded current-tree/history scans found no matching credential literals or obvious secret paths. This is not a full secret-history clearance; previous tracked evidence/history also needs a privacy review before publication.
6. MIT source license is present. Pillow/numpy/Playwright have bounded manifest ranges. Chrome/Edge, FFmpeg, fonts, imported media and provider-output terms remain separate; no bundled executable license/provenance claim is made.

## 5. Gates actually run

- `python -m unittest discover -s tests -t . -v`: **23 passed**, no skips reported; includes real Chromium contact-sheet rendering and a real 720p H.264/AAC export.
- `node tests/desktop.mjs </dev/null`: **PASS** (registration/model parity/timeline contract).
- `git diff --check`: **PASS** (line-ending conversion warnings only).
- Source `hermes plugins doctor . --ci`: **PASS**, six tools.
- Source `hermes plugins validate . --json`: **ok true**, warning for private TTS imports; not warning-free catalog approval.
- Official clean Git install at committed c9e08530 into fresh `HERMES_HOME=D:/ICQA/v1c`, dependencies enabled: succeeded. Fresh-home doctor and validator passed with the same TTS warning. This does NOT test the uncommitted fixes as an immutable installed build.
- Native QA export jobs and exact project state read back again at final review; both jobs report complete.

## 6. Official rules / release readiness

Official announcement: https://x.com/NousResearch/status/2118094256438936062
Catalog guide: https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/catalog-submission
Form: https://form.typeform.com/to/FwJLvOln

Announcement deadline: Nov 11, 2026, 5 PM EST = Nov 12, 2026, 5 AM WIB. Demo must be **under** 90 seconds and show the plugin working. Entry requires a catalog PR, X demo tagging @NousResearch and both links submitted through the form; announcement says form may be submitted as soon as PR is open, without waiting for merge. Detailed form fields were not verified.

No remote/public URL or immutable approved release pin exists. Public availability requires ROCK's GO; absence of publication is intentional, not permission to publish. Catalog YAML needs real public HTTPS URL and full 40-character release SHA. Local draft placeholders are explicitly invalid/not submittable. README/install wording was corrected to distinguish unsupported domain capture, silent preview, source tests and native acceptance. Native screenshot gallery, reproducible final-pin install, reviewed dependencies/security, exact catalog entry and a truthful plugin-working walkthrough remain incomplete.

## 7. Mandatory before submission

1. Resolve capture/security scope without a major rewrite or weakened internal-network protections.
2. Preserve/re-establish media safety required by the v0.3.1 hardening constraint; verify audio/process/disk cleanup and concurrent jobs.
3. Activate an exact reviewed candidate through the official lifecycle in isolation, not by patching the operational Gateway. Repeat real native editor edit, chat read/revise, preview, export and reopen.
4. Playback-review both language outputs; produce a private-data-free native workflow demo under 90 seconds, with real screenshots for README.
5. Review tracked history/privacy and third-party terms; establish release compatibility and TTS warning disposition.
6. Prepare an immutable reviewed commit and clean-install its exact SHA. Only after explicit GO: public repo/push, catalog PR, X post and form submission.

**Conclusion at v1.0:** the rebuild had a useful typed-scene renderer and a working native tool/export slice, but was not yet the fully proven, safely distributable “give an idea → AI video → still editable” product requested.

## v1.1 status

| Area | State |
|---|---|
| Capture security | Every browser connection goes through a loopback-only proxy that resolves each name once, refuses private/loopback/link-local/metadata answers and dials the validated address; redirects, subresources and WebSocket upgrades included. Public sites work again. |
| Creative engine | Optional per-scene `design`: x/y shift, scale, rotate, entrance motion, easing, per-scene accent, crop (a screenshot crop becomes the camera focus). Validated in the model, applied by the one renderer. |
| Manual editing | Composition panel in the editor (move, size, tilt, entrance, easing, scene colour) plus text, image replacement, length, transition, order, undo/redo and export. Same edit operations as the agent. |
| Export/audio | Narration + timing applied atomically against the expected revision; soundtrack size cap; encoder watchdog, 2 GiB video cap, no-overwrite publication. |
| Page UX (gallery-first) | Home is a gallery of real project frames with title, scenes, running time, format and a status read from the store and the project's export folder (`draft` / `edited` / `exported` / `rendering`). No prompt box on the page. **Create with Hermes** opens a chat draft; **Edit with Hermes** seats the exact project, revision and scene in the composer, unsent; **Library** returns to the gallery. |

Verified: 29 Python tests and the Desktop contract pass; real capture of artrentcar.com through the proxy (6.1 s, headings + buttons + 1.2 MB screenshot); real handler run create → edit → preview → **1080p 1920×1080, 735 frames, 24.5 s, H.264/AAC, decode exit 0** → reopen with edits, accent and crop-as-focus persisted; isolated clean install, doctor and validator pass at the release commit.

Still open: Desktop click-through (manual edit, preview playback, reopen with a real pointer), a real screen-recorded demo, the internal `tools.tts_tool` import warning, and the media-import swap window that the removed v0.3 secure-file layer used to cover.

Page UX evidence (this pass): 35 Python tests and the Desktop contract pass. The built page bundle was mounted in a **fixture harness** (stubbed `@hermes/plugin-sdk`, five fixture projects, real player) at 1440×900 and 1024×760: no horizontal overflow, correct pillarboxing per format, status captured from the RPC (`exported` / `edited` / `draft` / `rendering`), the gallery → studio → **Library** → second project switch worked, and **Edit with Hermes** produced a composer draft naming project `art-rent-car-launch-3f21`, revision 4, scene 1 while the fail-closed `insertText(null, …)` path fell through to `host.newChat()` + `setDraft('new', …)`. This is layout and handoff logic evidence, **not** native-app acceptance: no running Desktop session was exercised in this pass.

Handoff contract used: `host.newChat()` (the app's own new-chat door) and `host.composer.insertText/setDraft/focus`. Desktop exposes **no** plugin `@mention` contract, so `@ideacut` is deliberately not used.

**Decision:** CONDITIONAL GO for hackathon submission once the Desktop click-through and a real sub-90-second demo exist. Engine, security and artifact work is done.
