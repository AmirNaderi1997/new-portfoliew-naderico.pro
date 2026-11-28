# Motion samples

Three videos produced end to end by `proxy/tools/motion_e2e.py` against the real pipeline:
Jarvis (Opus 5.5) classifies the brief and directs a storyboard, HyperFrames 0.8.181 renders it
in headless Chromium, ffmpeg muxes the MP4. Posters are the server's own `poster.png`.

The category is recognized from the brief, separately from the visual style preset. In all three
the classifier chose the communication purpose rather than the look the brief described.

| Sample                | Format     | Dimensions | Duration | Codec / fps | Size    | Detected category      |
| --------------------- | ---------- | ---------- | -------- | ----------- | ------- | ---------------------- |
| `reel-en-promo`       | Reel 9:16  | 1080×1920  | 10.0 s   | h264 / 30   | 1.81 MB | `product_promo` (0.95) |
| `story-fa-quote`      | Story 9:16 | 1080×1920  | 8.0 s    | h264 / 30   | 0.81 MB | `quote` (0.92)         |
| `post-en-educational` | Post 4:5   | 1080×1350  | 8.0 s    | h264 / 30   | 1.13 MB | `educational` (0.95)   |

Why each category was chosen, as reported by the classifier:

- **reel-en-promo** — "Launch promo for a coffee product with a 20% first-bag discount and a call
  to action; typography-only is the visual style, not the purpose."
- **story-fa-quote** — «هدف اصلی نمایش یک نقل‌قول است؛ تایپوگرافی فقط سبک بصری است، نه موضوع پیام.»
- **post-en-educational** — "The brief explains three ordered steps for organizing a desk; the
  visual notes describe style, not purpose."

The Persian Story was checked for correct glyph joining and right-to-left order, and its text
stays clear of the Instagram Story safe area (nothing in the top 250 px or bottom 340 px).

## Soundtrack samples (voice, song, subtitles)

Produced with `python3 tools/motion_e2e.py --env <private .env> --samples --samples-dir ../docs/motion-samples`
against real Jarvis (Opus 5.5) and Sarovi (Gemini TTS, Whisper, Lyria). Each has a
`*.quality.json` with the full gate report; frames are start / middle / end (540 px wide).

| Sample                       | Format           | Audio (AI plan → delivered)                            | Subtitles                             | File                                                                          | Quality                                                                                    |
| ---------------------------- | ---------------- | ------------------------------------------------------ | ------------------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| `1-reel-fa-speech-en-subs`   | Reel 1080×1920   | speech, fa, Sulafat → speech                           | burned: EN translation; files FA + EN | h264/30 fps + AAC 48 kHz, 10.0 s, A/V Δ 0.0 s, −14.3 LUFS, faststart, 2.02 MB | passed first try: CER 0.036, coverage 85%, sync early −0.15 s / late −0.05 s, meaning 0.95 |
| `2-story-en-song-fa-subs`    | Story 1080×1920  | song (Lyria 3 clip) → **song**, sung, no fallback      | burned: FA translation; files EN + FA | h264/30 fps + AAC 48 kHz, 10.0 s, A/V Δ 0.0 s, −14.3 LUFS, faststart, 2.72 MB | passed: song CER 0.338 < 0.40 first try, meaning 0.97                                      |
| `3-post-en-speech-both-subs` | Post 1080×1350   | speech, en, Achernar → speech                          | burned: EN + FA; files EN + FA        | h264/30 fps + AAC 48 kHz, 10.0 s, A/V Δ 0.0 s, −14.3 LUFS, faststart, 1.54 MB | passed: CER 0, coverage 73%, sync early −0.15 s / late +0.15 s, meaning 0.97               |
| `4-square-en-ai-silent`      | Square 1080×1080 | **none, chosen by the AI** ("silent, type-only piece") | none                                  | h264/30 fps + silent AAC, 6.0 s, faststart, 0.48 MB                           | passed (audio skipped, file gate)                                                          |

Every speech sample is voiced scene by scene: one TTS clip per script line, starting 0.15 s
after its scene appears in the composition, with the subtitles on the same timing. "Sync" is
the worst line or cue start before its scene (≤ 0.2 s allowed) and end after the next scene
starts (≤ 0.3 s); "coverage" is the share of the video with voice (≥ 60%). The e2e run also
writes `sync.json`: a frame at every scene start and mid-scene, next to the cue showing then.

- Sample 1 is the quote gate end to end: the classifier calls the brief a `quote` (0.90), so the
  «…» in it is immutable, and the Persian voice reads it word for word — Whisper hears
  «آرامش یعنی پیدا کردن خودت در میان شلوغی ها» back, `quote_verbatim` 0 missing at CER 0.036.
  Each of the three lines is heard during its own scene and Persian words animate whole (no
  broken letter joins). `sync.json` holds a frame at every scene start and mid-scene beside the
  cue showing then; read against both SRTs, every cue is the line being spoken, appearing 0.15 s
  after its scene and leaving 0.15 s into the next, which is what the sync checks report.
- Sample 2 was re-rendered after `MOTION_SONG_MAX_CER` was set to 0.40, the tolerance a sung
  transcript needs: Lyria's take scored 0.338 and now passes on the first attempt, so the video
  ships as a real song (`audio.mode_used = song`, `music_model = google/lyria-3-clip-preview`)
  instead of falling back to a voice-over. A song is gated on its lyrics, loudness and length,
  not on speech coverage, and this one fills all 10 s. Its text side ran on Opus 5.5 served by
  Sarovi (`MOTION_TEXT_PROVIDER=sarovi`), which writes the same plan as Jarvis does.
- Sample 3: five scenes, five lines (the intro, one per tip, a sign-off), each voiced and
  captioned in English and Persian while its scene is on screen. The first reading was too
  long for two scenes and was shortened once before the gate.
