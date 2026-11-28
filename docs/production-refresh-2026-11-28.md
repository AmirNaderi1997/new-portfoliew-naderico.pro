# Online production refresh — 2026-11-28

Production: https://naderico.pro. Replacement repository:
https://github.com/AmirNaderi1997/new-portfoliew-naderico.pro.

Changes were developed and built on the production VPS in
`/opt/portfolew-online/project`, using the existing live backend and portfolio
content as the baseline. This repository is a fresh source snapshot; it does not
publish the old private repository history.

## Runtime

- Nginx serves `/opt/portfolew-online/current-web`, a symlink to an immutable web
  release under `/opt/portfolew-online/releases`.
- The application remains the `art-proxy` Compose service in
  `/opt/portfolew-playground/proxy`, bound to loopback port 8788. Existing databases
  and output volumes are preserved.
- The downloader uses the private sing-box SOCKS endpoint, `sing-box:1080`.
  There is no public SOCKS listener. The official sing-box image is pinned by digest.
- Generate `.private/sing-box.json` with `proxy/singbox_config.py` from the
  server-only `VLESS_URI` environment variable before starting Compose. The
  generated configuration keeps the connection host, TLS SNI, WebSocket Host and
  path separate, and rejects disabled TLS verification.
- Jarvis powers art, images, chat, motion planning, classification, review, HTML,
  speech transcription and (until Arvan is validated) synthesis. Sarovi is not
  configured in the active deployment.
- Jarvis has no dedicated music endpoint in its available catalog. Song mode uses
  the existing voice-over-local-instrumental-bed implementation.
- Native Jarvis footage uses `/videos`, authenticated polling and same-origin MP4
  download. An authenticated fixed-price quote must fit
  `JARVIS_FOOTAGE_MAX_TOKENS` (260000 tokens per clip); unpriced or more expensive
  requests fail before submission. Existing one-shot and daily limits remain.
- Instagram's old metadata query can fail for public content. The new fallback
  reads the current public metadata through the installed yt-dlp extractor and
  converts it to the existing bounded Instaloader download pipeline.

## Providers and private configuration

Copy `proxy/.env.example` to a private server `.env`, then provide real credentials
on the server. The repository contains neither credentials nor the live VLESS URI.
Arvan credentials may be provisioned in `/opt/portfolew-online/private/arvan-api-key`.
The selected gateway is `https://api.arvancloudai.ir/v1`. Set `SPEECH_PROVIDER=arvan`
only after its speech-generation endpoint, model, voices and output format are
verified. The supplied key authenticated, but the 90-model catalog contains no TTS
model and `POST /audio/speech` returns 404. The owner chose to retain working Jarvis
voices for this release; the Arvan adapter remains inactive. Configure `ARVAN_API_KEY`, `ARVAN_BASE_URL`, `ARVAN_TTS_MODEL` and the
six `ARVAN_VOICE_*` mappings. Arvan synthesis and Jarvis transcription are routed
separately. Missing voices fail safely; no model or voice IDs are guessed.

## Interface

The studio redesign adds a pointer-responsive Three.js sculpture, project-specific
illustrations, a light default theme, a matching dark theme and shared playground
styling. English and Persian, keyboard focus, reduced motion and WebGL fallback
remain supported. The production domain defaults to same-origin `/api`, so an
accidentally missing build variable cannot disconnect the playground.

## Verification

- Frontend lint, TypeScript and production build.
- 195 frontend tests passed.
- Real YouTube metadata, queued MP4 generation and file retrieval passed.
- Real public Instagram metadata, queued JPEG generation and file retrieval passed.
- Real Jarvis art parameters and short Persian MP3 synthesis passed.
- Production `/health` and `/ready` passed after the API switch.
- Browser checks cover desktop, mobile, Persian, theme switching and the real
  downloader form. The observed mobile overflow was corrected.

No paid video-generation benchmark was run. Mocked native video contract tests
exercise fixed-price refusal, idempotency and authenticated same-origin downloads.
Backend suite results and any inherited motion-checkpoint differences are recorded
in the final verification note below; checkpoint digests are never refreshed just
to make a test pass.

## Build and rollback

The standard source build is `npm ci && npm run build`; the API uses `proxy/Dockerfile`.
The online API release reused the existing dependency image and copied the updated
application into `art-proxy:studio-20261128`. The previous image is retained as
`art-proxy:before-studio-20261128`. Private backups of the old source, environment,
webroot and Nginx configuration are in
`/opt/portfolew-backups/online-refresh-20261128`. Rollback requires restoring the
matching environment and source/image; preserve the current data volumes.

GitHub Pages publication is manual-only. Pushing this snapshot does not deploy
another copy or alter production automatically.

## Final backend verification

The complete offline run exercised 503 tests: 497 passed and six failed. Three
stale expectations were corrected to the current production contracts (Jarvis
model naming, independent speech quota namespaces and caption-space reservation)
and passed their focused reruns, yielding 500 passing cases across these runs.
Three inherited motion checks remain failing:

- `test_motion_checkpoint.py::test_approved_workflow_composition_has_not_changed`
- `test_motion_creative.py::test_unsupported_images_skip_revision_and_one_review_only`
- `test_motion_creative.py::test_critique_has_at_most_one_revision`

All three failures were independently reproduced against the backed-up production
application from before this work. Their rendering recipe, review behavior and
approved checkpoint digests were preserved. No claim of a fully green backend
suite is made. The final source passes Prettier, ESLint, TypeScript and the Vite
production build. The browser accessibility audit reported no automatic
violations; contrast items requiring visual judgment were reviewed in the rendered
light and dark themes.

The final frontend release is `web-studio-verified-20261128`. Both production health
and provider authentication are ready. The owner explicitly selected working
Jarvis voices after the Arvan gateway's missing speech API was confirmed.

## Repository CI and source handoff

The initial public repository CI run passed the lint/test/build job and all 104
browser smoke tests across desktop and mobile. Its motion quality job is blocked
with `Motion source changed since visual acceptance`; this gate remains enabled.
Run: https://github.com/AmirNaderi1997/new-portfoliew-naderico.pro/actions/runs/46140043013.
The CI backend install now uses the pinned development requirements, including
pytest-asyncio, so future validation has the required async test runner.

After publication, `/opt/portfolew-online/project` tracks the new public repository
and its committed source. The original online development checkout, with its old
private repository history and preserved edits, is retained separately as
`/opt/portfolew-online/development-source-20261128`.
