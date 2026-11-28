# Image and speech generation proxy

## Current Playground API release path

The live site is served by Nginx on `naderico.pro`. Its existing `/api/` route
already reaches the art and speech FastAPI service. Media Downloader (`/api/dl/`)
and the general AI Chatbot (`/api/chat`) extend that same app. No new DNS record is
needed. The older `art.example.com` instructions below describe an alternative
standalone deployment and are not the live layout.

`docker-compose.yml` stages a replacement app on loopback port `8788`, alongside the
existing systemd app on `8787`. It gives the API a dedicated SQLite volume and an
Xray sidecar on a private Compose network. Only YouTube/Instagram traffic uses
`DL_PROXY_URL`; Sarovi calls stay direct. The VLESS URI and API key are read from the
gitignored `proxy/.env`; Xray writes its parsed config to a private tmpfs. The SOCKS
port is not published on the VPS. The [Nginx location snippet](deploy/nginx-api-location.conf)
switches `/api/` to the container after local VPS acceptance, leaving the old service
available as a rollback target.

Set `DL_IP_SALT` and `CHAT_IP_SALT` to independent random values. `CHAT_DB_PATH`,
`DL_DB_PATH`, and the art/speech databases are separate files in the Docker volume.
The chat DB stores content chunks and anonymous usage counters only; it never stores
message text. Download files expire after one hour. `YTDLP_COOKIES_FILE` and
`IG_SESSION_FILE` remain optional paths for throwaway-account files if the platform
requires login; do not use a personal account.

The site build uses `VITE_PLAYGROUND_API_URL=https://naderico.pro/api`. The older
`VITE_ART_API_URL` remains a fallback. Both values are public URLs, never keys.

After the VPS address and SSH/DNS/push confirmation requested in the task, stage
the code and private `.env`, back up the existing Nginx/systemd configuration, then
start Compose and test `http://127.0.0.1:8788/health`, `/dl/info`, `/dl/jobs`, and
`/chat` from the VPS. Verify the Xray container is healthy and the YouTube and
Instagram jobs actually complete. Then update the existing HTTPS server's `/api/`
location to port 8788, run `nginx -t`, reload Nginx, and smoke-test both browser
pages in English and Persian. The old `portfolew-proxy` systemd service stays on
8787 until the new release is accepted.

The live site's `public/playground/` images create a real directory at that path.
Nginx therefore needs the exact `/playground` and `/playground/` locations in the
snippet above so both URLs serve the React entry point. Keep the existing server's
20 MB request limit for speech uploads. On VPS hosts where the Python wheel host is
unreachable during image builds, download the pinned requirements as Linux wheels
on a connected machine and install them offline in a temporary Docker build; the
running Compose network and Xray sidecar remain the same.

A small FastAPI service that generates a real PNG from a visitor's description. It holds
the Sarovi API key so the static site never has to. The older abstract-art director
route remains available for compatibility but is no longer used by the playground UI.

The Audio Visualizer uses the same proxy URL for `POST /speech/synthesize` and
`POST /speech/transcribe`. The former takes `{"text":"...","voice":"Sulafat"}` and
returns `audioBase64` and `mediaType`; the latter takes Base64 audio, `mediaType`, and
`language` (`auto`, `fa`, or `en`) and returns `text`. Both routes require the proxy's
server-side `SAROVI_API_KEY` with `studio:write` and `audio:write` scopes respectively.
The browser never receives the key. Speech text and audio are not saved by this service.

```
browser (GitHub Pages)  --POST /image-->  Nginx (HTTPS)  -->  proxy (127.0.0.1:8787)  -->  api.jarvis.you/v1/images/generations (fallback: api.sarovi.ir/v1/studio/image)
```

## What it does

`POST /image` takes `{"prompt": "..."}` and returns `image/png` bytes. The
model receives the visitor's prompt as written. A failed request returns an error;
the site does not show an unrelated offline picture.

- The proxy asks Jarvis (`JARVIS_IMAGE_MODEL`, GPT Image 2.5 Sunburst by default) for one
  1536x1024 PNG. If that fails it tries `JARVIS_IMAGE_FALLBACK_MODEL`, then Sarovi Studio
  Image with `SAROVI_IMAGE_MODEL`. Without `JARVIS_API_KEY` only Sarovi is used.
- It checks the returned Base64, media type, PNG signature, and maximum size before
  sending bytes to the browser.
- The API key, upstream error body, and provider request id never reach the browser.
- Image requests have their own SQLite rate limiter because each generation uses
  provider credits.

`POST /art` still returns validated flow-field parameters for older clients. It
does not generate an image and is not called by the current site.

The image request and response format follow the [Sarovi Studio Image documentation](https://api.sarovi.ir/developers/docs/images).

## Protections

| Control                              | Default                                      | Env var                       |
| ------------------------------------ | -------------------------------------------- | ----------------------------- |
| CORS: site origin and localhost only | `amirnaderi1997.github.io`, `localhost:5173` | `ART_ALLOWED_ORIGINS`         |
| Max prompt length                    | 300 characters                               | `ART_MAX_PROMPT_CHARS`        |
| Per-IP rate limit, minute            | 5                                            | `ART_RATE_PER_MINUTE`         |
| Per-IP rate limit, day               | 30                                           | `ART_RATE_PER_DAY`            |
| Global daily cap (all clients)       | 300                                          | `ART_GLOBAL_DAILY_CAP`        |
| Client IP from `X-Forwarded-For`     | off                                          | `ART_TRUST_FORWARDED_FOR`     |
| Upstream timeout                     | 45 s                                         | `ART_UPSTREAM_TIMEOUT`        |
| Image model (Jarvis)                 | `GPT_IMAGE_2_5_SUNBURST`                     | `JARVIS_IMAGE_MODEL`          |
| Image fallback model (Jarvis)        | `GPT_IMAGE_2_5_FLARE`                        | `JARVIS_IMAGE_FALLBACK_MODEL` |
| Image last-resort model (Sarovi)     | `google/gemini-2.5-flash-image`              | `SAROVI_IMAGE_MODEL`          |
| Image upstream timeout               | 180 s                                        | `IMAGE_UPSTREAM_TIMEOUT`      |
| Image per-IP limit, minute           | 2                                            | `IMAGE_RATE_PER_MINUTE`       |
| Image per-IP limit, day              | 10                                           | `IMAGE_RATE_PER_DAY`          |
| Image global daily cap               | 50                                           | `IMAGE_GLOBAL_DAILY_CAP`      |

Limits are stored in the proxy's own SQLite databases (`ART_DB_PATH` and `IMAGE_DB_PATH`
inside the container). They live on the proxy's Docker volume and hold only rate-limit
counters, separate from every other database. Counters survive restarts.
Speech has its own `SPEECH_DB_PATH` SQLite database on the same proxy volume. It
stores only rate-limit counters, with independent minute, day, and global daily caps.
Each request is checked and counted in one transaction, so concurrent requests cannot slip past a
limit. Requests rejected by a limit are not counted. Upstream failures cannot be used to bypass the
limits, because the request is counted before the upstream call.

Back up the database by copying the volume while the container is stopped, or with
`docker run --rm -v art_proxy_data:/data -v "$PWD":/backup alpine cp /data/art_proxy.sqlite3 /backup/`.
Run a single container: all counters live in one file on one volume, so replicas would need to share it.

Keep `ART_TRUST_FORWARDED_FOR=1` only when the port is reachable exclusively through Nginx.
Otherwise anyone could spoof the header and bypass the per-IP limit.

## Run locally

Requirements: Python 3.12+.

```bash
cd proxy
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# Tests use a mock transport, so no key and no network are needed.
pytest

# Run the service. Provide the key via the environment, never in a file you commit.
export SAROVI_API_KEY=...            # or: cp .env.example .env and edit it
export ART_ALLOWED_ORIGINS=http://localhost:5173
uvicorn asgi:app --reload --port 8787

curl -s -X POST http://127.0.0.1:8787/image \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"A storm over a salt lake"}' \
  -o generated-image.png
```

To point the local site at the proxy, add this to the repo's `.env.local` (gitignored):

```
VITE_ART_API_URL=http://127.0.0.1:8787
```

Then run `npm run dev` in the repo root.
Use the same URL for the Audio Visualizer; no separate Vite speech server is needed.

## Deploy on the VPS (Docker + Nginx + HTTPS)

These steps assume Ubuntu 22.04/24.04, a DNS `A` record for `art.example.com` pointing at the
VPS, and root or sudo access. Replace `art.example.com` throughout.

### 1. Install Docker and Nginx

```bash
sudo apt update && sudo apt install -y nginx certbot python3-certbot-nginx git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # log out and back in once
```

### 2. Get the code and create the env file

```bash
sudo mkdir -p /opt/art-proxy && sudo chown "$USER" /opt/art-proxy
git clone https://github.com/AmirNaderi1997/portfolew.git /opt/art-proxy/src
cd /opt/art-proxy/src/proxy

cp .env.example .env
nano .env       # set SAROVI_API_KEY=...   and keep the rest as you like
chmod 600 .env  # only your user can read the key
```

Do not commit `.env`. The root `.gitignore` already excludes it.

### 3. Build and start the container

```bash
docker compose up -d --build
docker compose ps                       # state should be "running" / "healthy"
curl -s http://127.0.0.1:8787/health    # {"status":"ok"}
```

The compose file binds the service to `127.0.0.1:8787` only, so it is not reachable from the
internet directly.

### 4. Nginx reverse proxy

Create `/etc/nginx/sites-available/art-proxy`:

```nginx
server {
    listen 80;
    server_name art.example.com;

    client_max_body_size 4k;

    location / {
        proxy_pass http://127.0.0.1:8787;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        # $proxy_add_x_forwarded_for appends the real client address, which the app trusts.
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 210s;
    }
}
```

Enable it and check the config:

```bash
sudo ln -s /etc/nginx/sites-available/art-proxy /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

### 5. HTTPS with Let's Encrypt

```bash
sudo certbot --nginx -d art.example.com --redirect -m you@example.com --agree-tos -n
sudo certbot renew --dry-run
```

Certbot adds the TLS block and HTTP-to-HTTPS redirect. Confirm:

```bash
curl -s https://art.example.com/health
```

### 6. Point the site at the proxy

`.github/workflows/deploy.yml` already passes a repository variable into the build:
`VITE_ART_API_URL: ${{ vars.VITE_ART_API_URL }}`. Set that variable once in
Settings → Secrets and variables → Actions → **Variables** (not Secrets) to
`https://art.example.com`, then re-run the Pages deploy.

The value is a public URL and is compiled into the site, which is intended. The key is never
part of the build. If the variable is empty or the proxy is down, the page shows an
image-generation error. It never substitutes unrelated abstract art.

### Updating

```bash
cd /opt/art-proxy/src && git pull
cd proxy && docker compose up -d --build
```

### Logs and troubleshooting

```bash
docker compose logs -f art-proxy       # status codes and error codes only, never the key
sudo journalctl -u nginx -n 50
```

- `503` from `/art`: the upstream failed or returned output that didn't validate. Check the logs.
- `429`: a limit was hit. The `Retry-After` header says how long to wait.
- Every request from one address shows the proxy's IP: `ART_TRUST_FORWARDED_FOR` is `0`, or
  Nginx is not setting `X-Forwarded-For`.

### Rotating the key

Edit `.env`, then `docker compose up -d` (it recreates the container with the new value).
Revoke the old key in the Sarovi dashboard.

## Motion video generator

The existing image studio also offers Motion video. `POST /motion` accepts `prompt`,
`lang` (`en`/`fa`), `format` (`reel`, `story`, `post`, `square`), optional `duration`,
`style` and `category`. `category=auto` first asks the configured Claude model to
classify the communication purpose, then injects the corresponding motion recipe
into the director request. Categories are `product_promo`, `educational`, `quote`,
`event`, `data`, `brand`, `typography`, `general`. An explicit category skips that
classification call. Style is independent of category. Invalid classifications
try the configured fallback; they never silently become a guessed category.

The API returns 202 with a job ID. Poll `GET /motion/{id}` for status, progress,
category, confidence and explanation. Finished MP4 and PNG files are served at
`/motion/{id}/video.mp4` and `/motion/{id}/poster.png`, with byte-range support.
Files expire after 24 hours. Jobs and daily usage persist in their own SQLite DB;
interrupted jobs fail on restart. No user prompt or provider key is returned in status.

Reel: 1080×1920, 10s default, 30s maximum. Story: 1080×1920, 8s default,
15s maximum. Post: 1080×1350; square: 1080×1080, both 8s default and 30s
maximum. Minimum duration is 3s. Output is H.264/yuv420p at 30fps with faststart,
under 30MB, with an AAC 48 kHz stereo track (the soundtrack, or silence).
Safe-area and Persian typography instructions guide the model; these are not a
substitute for reviewing the generated frames.

### Soundtrack: voice-over or song, subtitles and quality gates

`POST /motion` also takes `audio_mode` (`auto`, `speech`, `song`, `none`), `voice`
(`auto` or one of the audio visualizer's voices), `language` (`auto`, `fa`, `en`) and
`subtitles` (`auto`, `none`, `original`, `translation`, `both`). Each defaults to `auto`;
requests without them keep working. The same Opus 5.5 classification call that picks the
category also returns an audio plan (mode, spoken language, voice gender and tone, subtitle
languages, reason). The user's explicit choices override each field separately.

1. **Script.** The director writes the voice-over script (or lyrics) with the storyboard,
   one line per scene, within about 2.5 words/s (English) or 2.2 words/s (Persian) of the
   available time (songs: 1.8 / 1.6). Numbers, names and offers must match the on-screen
   text; a script that is too long or names an off-screen number is revised once.
2. **Voice / song.** Speech uses `SaroviSpeechClient.synthesize` (`SAROVI_TTS_MODEL`,
   `google/gemini-3.8-flash-lite-tts` by default) with the planned voice. Song first looks for a real music model in Sarovi's `GET /models`
   (Jarvis lists none); `google/lyria-3-clip-preview` sings the lyrics. Without one, a sung
   TTS take is mixed over an ffmpeg chord-pad and beat bed. A song that fails its gate falls
   back to a voice-over and the job says so (`audio.note = song_fell_back_to_speech`).
3. **Scene placement, fit and mix.** The whole script is read in one TTS call (Sarovi
   charges a base fee per call) with a ~1.5 s pause asked for at every line break, then cut
   into one clip per line at the middle of each line-break pause: at least 0.6 s and 0.15 s
   longer than every other pause (real takes leave 0.8–1.3 s at line breaks). If the take does
   not have exactly one such pause per line break, or a clip's length is far from its line's
   share of the letters, each line is voiced on its own instead; either way every line gets its own
   clip and the same sync checks. Lines already voiced in the job (same text, voice and tone)
   are reused when the director shortens or rewrites the script, so only the changed lines
   are paid for; a gate repair after a take that sounded wrong (transcript, language, silence
   or clipping) voices every line afresh. A take counts as one TTS call against the speech
   limits, however many requests it needs. Each clip starts 0.15 s after its scene
   appears. The scenes are the composition's timed `<section class='clip'>` children of the
   root, or the storyboard if the composition has none; with neither, the lines are laid back
   to back and the reason is logged per job (`audio.timing_method` is `scene` or `continuous`;
   the `subtitles` note says where the windows came from). A line that overruns its scene: the
   director shortens the script once, then at most a 1.1× `atempo` for that scene; a take that
   covers less than 60% of the video is lengthened once instead. A song that falls back to a
   voice-over is first rewritten as a spoken script sized to its scenes. Sarovi's start rate
   limit (429) and server errors (5xx, e.g. a music model's `INVALID_OUTPUT`) are retried
   after 3, 8 and 15 s (or `Retry-After`); other errors fail at once. Two-pass `loudnorm` to
   −14 LUFS, 48 kHz stereo, fade out, padded to the exact video length.
4. **Transcript.** Whisper (`SAROVI_STT_MODEL`) transcribes the lines (back to back) in their
   own language; the transcript is the subtitle text and the voice check. Cues take the
   voice's timing, so voice and subtitles change with the scenes.
5. **Translation.** Opus translates the subtitle lines one-for-one (EN↔FA), then
   back-translates and scores the meaning.
6. **Burned-in subtitles** are a timed caption layer in the HyperFrames composition (Chrome
   shapes Persian right to left with Vazirmatn), inside the safe area, and pass the same
   sanitizer and lint/browser layout check.

Quality gates (one repair each, then a generic `quality` error):

| Section       | Checks                                                                                                                                                                                                                                                                                                                                                                             |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `voice`       | CER < 10% (en) / 15% (fa), language, no silence > 1.5s inside a line, no clipping (flat tops of ≥ 3 full-scale samples; peaks that only touch 0 dBFS are fine), fits, numbers on screen; scene sync: every line and its cue start ≥ scene start − 0.2s and end ≤ next scene start + 0.3s (`voice_sync_*`, `subtitle_sync_*`), speech covers ≥ 60% of the video (`speech_coverage`) |
| `song`        | CER < 30% (ad-libs around the lyrics are free), language, fits; loudness in `file`                                                                                                                                                                                                                                                                                                 |
| `translation` | same line count and numbers, Latin names/codes kept, back-translation meaning ≥ 0.85                                                                                                                                                                                                                                                                                               |
| `subtitles`   | ≤ 42 chars/line, ≤ 2 lines, ≥ 1s on screen, no overlaps, inside the video, both tracks in sync with their scenes                                                                                                                                                                                                                                                                   |
| `captions`    | burned-in layer passes lint and the browser layout check                                                                                                                                                                                                                                                                                                                           |
| `file`        | H.264/yuv420p + AAC 48 kHz stereo, size, 30 fps, faststart, < 30 MB, A/V within 0.2s, −14 ± 1.5 LUFS                                                                                                                                                                                                                                                                               |

`GET /motion/{id}` adds `stage`, `audio` (the plan and what was delivered), `quality` and
`files` (relative URLs). Extra downloads: `/motion/{id}/subtitles.{fa|en}.{srt|vtt}` and
`/motion/{id}/transcript.txt`. Every TTS, STT and music call counts against the speech
limits (`SPEECH_RATE_*`, keyed by the caller's address, kept only in memory for the job).
The speech limiter defaults to 150 calls per caller per UTC day and 500 calls globally;
`SPEECH_RATE_PER_MINUTE` remains 3. The production Compose environment may override
these values. A clean voice take with at least 50% speech coverage is delivered with
a visible quality warning below the preferred 60%, rather than spending another TTS
call just to fill a short intentional pause.
When the daily speech limit is used up, an auto soundtrack becomes a silent video
(`audio.note = speech_limit`); an explicit `audio_mode` fails with `rate_limited`.

#### Which provider writes the text

Jarvis and Sarovi both serve the same Anthropic models over the same OpenAI-compatible
`/chat/completions`, under their own model ids, so `MOTION_TEXT_PROVIDER` (`jarvis`, the
default, or `sarovi`) says whose key is spent first. By default both chains are built: when
the first provider answers HTTP 402 — out of credits, or a spent key binding — its remaining
models share that key and would refuse too, so they are skipped and the other provider
answers the same call. Set `MOTION_TEXT_FALLBACK=off` to isolate motion planning to the
selected provider without removing a shared key used by another route. Any other failure
still falls through to the next model of the selected provider. A provider with no key
configured is left out of the chain.

Sarovi serves the director one tier down, at `anthropic/claude-sonnet-5` with reasoning
switched off (`reasoning_effort: none`), falling back to `anthropic/claude-haiku-5.5`. Opus is
refused there whatever `SAROVI_MOTION_MODEL` says: its reasoning cannot be disabled on Sarovi
and one 10 s video cost about 1700 credits, where Sonnet writes the same plan for a fraction.
Jarvis keeps Opus 5.5, which is unaffected.

For motion planning, Jarvis Opus can supply a bounded visual direction; both Jarvis and
Sarovi composition models supply a compact storyboard. The proxy validates the storyboard,
builds the HTML/GSAP composition locally, and applies the normal sanitizer, creative,
HyperFrames lint, and browser gates. Repair and quote retiming requests carry the storyboard
without sending the generated HTML back to the provider.
This avoids requesting a whole HTML/CSS/GSAP document embedded in one large JSON answer:
the exact 20-second English brief caused the full-document Jarvis route to time out, and
repeated full-document Sarovi repairs exhausted a production video's credit allowance.

The compact storyboard can now select a bounded `visual_action` per scene and, for
abstract/data/product/editorial compositions, a `visual_symbol` from the built-in
pictogram set. The local composer animates these inside one persistent visual world;
it uses camera/object motion and clean copy handoffs instead of full-frame slide
wipes. Older storyboards without either field still validate and use the safe
fallback motion. `visual_symbol` names are validated before any SVG is emitted,
and neither field lets a model supply executable HTML or a remote asset.

Auto style also selects a bounded **motion mechanism**, surface, spatial topology,
graphic language, camera grammar and transition grammar. The mechanism is structural,
not a colour preset: `spatial_journey` follows a route, `object_transformation` keeps one
changing focal object, `assembly` consumes parts into a persistent completed system,
`editorial_choreography` composes type/rules/blocks in space, and `data_causality` makes
each plotted change cause the next. Recent successful style fingerprints are stored with
jobs and rotated out of later Auto directions when the category permits it, so repeated
briefs do not collapse into one house template. Explicit user styles remain stable.
`product_interaction` is never selected automatically and falls back to assembly unless
the plan declares supplied authentic product assets; generated fake dashboards are not a
product demo. Run `PYTHONPATH=proxy python3 proxy/tools/motion_style_matrix.py` to render
all five deterministic, provider-free visual-regression samples before a motion release.

For ordinary spoken videos, the storyboard also has a coarse scene-duration gate
before TTS: 15 seconds allows at most four scenes, each with enough time for a
natural line. An exact-quote video keeps its own protected timing. The measured
voice take and subtitle checks remain the final delivery gates.

On Sarovi the two short, closely specified JSON jobs run on smaller models again, with the
director's own behind them in the same chain. Each was measured against its own gate on real
calls, and they did not come out the same:

- **Classification** (`SAROVI_MOTION_CLASSIFIER_MODEL`, `anthropic/claude-haiku-5.5`) agreed
  with Opus 5.5 exactly on the sample briefs (`product_promo` at 0.93, same audio plan), so it
  keeps that job. Haiku writes long `reason` fields, so the classifier's token cap is 2000
  (`CLASSIFIER_MAX_TOKENS`): a truncated answer is a parse failure, not a cheaper call, since
  output is billed by what the model actually writes.
- **Translation review** (`SAROVI_MOTION_REVIEWER_MODEL`, `anthropic/claude-sonnet-5`) stays on
  Sonnet. On the lines sample 2 shipped, Haiku scored `translation_meaning` 0.80 with
  `terms_preserved: false` where Opus scored 0.97 and Sonnet 0.90 — below the 0.85 the gate
  requires, so Haiku there would fail good translations.

Set either variable empty to put that role back on the director's own models.

#### What one video may spend

`MOTION_MAX_CREDITS_PER_VIDEO` (500) caps a single job's provider spend. This default leaves room
for current Sarovi planning plus voice and one bounded repair: production observed a completed
planning phase at 292 credits before its first voice call. The job reads Sarovi's
credit balance when it starts and again before each paid call — text, speech, transcription and
music all draw on it — and fails with `credit_limit` once the difference reaches the cap,
rather than spending more. A call's cost is only known once it returns, so the cap stops the
next call rather than the one in flight: leave room for one call. The balance is shared with
the rest of the proxy, so anything else spending at the same time counts against the video too,
which errs towards failing early. `0` turns the cap off, as does a balance the proxy cannot
read (no Sarovi key, or a provider that does not report one). A capped job gives the caller's
daily slot back, like any other failure that is not their fault.

Configuration (defaults unless specified):

| Variable                         | Default / purpose                                                       |
| -------------------------------- | ----------------------------------------------------------------------- |
| `MOTION_TEXT_PROVIDER`           | `jarvis`; `sarovi` asks Sarovi first                                    |
| `MOTION_TEXT_FALLBACK`           | `on`; `off` isolates motion planning to the selected provider           |
| `JARVIS_MOTION_MODEL`            | `CLAUDE_OPUS_5_5`                                                       |
| `JARVIS_MOTION_FALLBACK_MODEL`   | `CLAUDE_SONNET_5_5`                                                     |
| `SAROVI_MOTION_MODEL`            | `anthropic/claude-sonnet-5`; Opus is refused on Sarovi                  |
| `SAROVI_MOTION_FALLBACK_MODEL`   | `anthropic/claude-sonnet-5`                                             |
| `SAROVI_MOTION_CLASSIFIER_MODEL` | `anthropic/claude-haiku-5.5`                                            |
| `SAROVI_MOTION_REVIEWER_MODEL`   | `anthropic/claude-sonnet-5`                                             |
| `MOTION_DIRECTOR_TIMEOUT_S`      | 300 seconds per provider call                                           |
| `MOTION_DIRECTOR_MAX_TOKENS`     | 16000 for composition; classification uses 2000                         |
| `MOTION_RATE_PER_DAY`            | 3 per hashed IP                                                         |
| `MOTION_GLOBAL_DAILY_CAP`        | 30                                                                      |
| `MOTION_MAX_CONCURRENT`          | 1 render                                                                |
| `MOTION_MAX_QUEUED`              | 5 active jobs                                                           |
| `MOTION_IP_SALT`                 | Set a random persistent production value                                |
| `MOTION_MAX_PROMPT_CHARS`        | 400                                                                     |
| `MOTION_RENDER_TIMEOUT_S`        | 180 per HyperFrames render                                              |
| `MOTION_RENDER_WORKERS`          | 1                                                                       |
| `MOTION_FILE_TTL_S`              | 86400                                                                   |
| `MOTION_CLEANUP_INTERVAL_S`      | 600                                                                     |
| `MOTION_MAX_VIDEO_BYTES`         | 30000000                                                                |
| `MOTION_DB_PATH`                 | Docker: `/data/motion.sqlite3`                                          |
| `MOTION_DIR`                     | Docker: `/data/motion`                                                  |
| `MOTION_WORK_DIR`                | Docker: `/data/motion-work`                                             |
| `MOTION_HYPERFRAMES_CMD`         | Docker: `hyperframes`; local: `npx -y hyperframes@0.8.181`              |
| `MOTION_CHROME_PATH`             | Docker: `/usr/bin/chromium`; local: cached headless Chrome              |
| `MOTION_AUDIO_ENABLED`           | `1`; `0` makes every video silent (needs `SAROVI_API_KEY`)              |
| `MOTION_SONG_MAX_CER`            | `0.40`; song transcript CER must be below this limit (speech unchanged) |
| `MOTION_MUSIC_MODEL`             | `auto` (discover via `/models`), `none`, or a model id                  |
| `MOTION_BACKGROUND_IMAGE`        | `auto` or `off`; unset: off for voice-overs, auto otherwise (see below) |

Keep `MOTION_WORK_DIR` on the disk-backed `/data` volume. Docker mounts `/tmp` as a
small tmpfs, which fails HyperFrames' disk-space preflight before rendering. The
per-job scratch directory is removed after the job finishes.

The director may ask for a painted background (`background_image_prompt`). Painting it is
one Jarvis image generation (about 100k pool tokens, more than all the Opus calls of a job),
so `MOTION_BACKGROUND_IMAGE` decides: `auto` paints it whenever the director asks, `off`
always uses a flat colour from the palette, and unset (the default) is off for voice-over
videos and auto for songs and silent videos. The composition is unchanged either way:
`background.png` is the flat colour when nothing is painted.

The single proxy image includes pinned HyperFrames 0.8.181, Node 22, Chromium and
FFmpeg. This keeps the existing SQLite/worker/TTL ownership together; Compose
allocates 2GB memory and 256MB shared memory. Generated code receives no provider
environment. Static validation rejects remote assets, network APIs and unsafe
markup; an injected CSP denies connections and restricts assets to the local
render origin. The browser wrapper blackholes remote traffic. These controls are
defence in depth, not a general-purpose JavaScript security sandbox. Never expose
untrusted composition HTML as a web page. Lint errors, browser runtime/layout errors or missing reports stop
rendering. All subprocesses have bounded timeouts and process-group termination.

For local provider acceptance (costs real Jarvis and Sarovi credits):

```sh
python3 tools/motion_e2e.py --env /path/to/private.env --list-audio-models
python3 tools/motion_e2e.py --env /path/to/private.env --out /path/to/evidence --samples \
  --samples-dir ../docs/motion-samples
python3 tools/motion_e2e.py --env /path/to/private.env --out /path/to/evidence \
  'reel@10=Your supplied brief' '{"label": "x", "format": "post", "audio_mode": "song", "prompt": "..."}'
```

`deploy/update-vps.sh` copies the Docker runtime and app, preserves configured
motion settings, creates a salt if absent, and performs a read-only health check.
Run it only with deployment authorization. Install the nginx snippet separately
within the existing HTTPS server after staging acceptance. Rebuild the frontend
with the existing `VITE_ART_API_URL` (e.g. `/api`); no provider key belongs in Vite.
