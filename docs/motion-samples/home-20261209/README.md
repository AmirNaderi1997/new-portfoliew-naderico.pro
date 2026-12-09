# Home motion gallery: three more studies (2026-12-09)

The home page now has a "More motion studies" gallery under the bento grid with three
8-second square films:

| File stem           | Title on the page        | Mechanism                         |
| ------------------- | ------------------------ | --------------------------------- |
| `route-dawn`        | Sketch to launch at dawn | landscape `spatial_journey`, warm |
| `route-night`       | Dream to ship by night   | landscape `spatial_journey`, dark |
| `think-design-ship` | Think, design, ship      | `editorial_choreography`          |

## How they were made

Each film went through the real motion service end to end: `POST /motion` on the FastAPI
app, `MotionManager`, `MotionDirector`, `compose_storyboard`, the production sanitizer and
transition injector, HyperFrames `lint` and the browser `check`, then HyperFrames `render`
(pinned `hyperframes@0.8.181`, headless Chrome). See `harness.py`.

The one difference from a production job is the storyboard answer. The build environment
could not reach AvalAI, Jarvis or the VPS, so a scripted text client returned a storyboard
written by Claude in the exact `STORYBOARD_PROMPT` JSON contract (`*.brief.json` holds the
request and that storyboard). Everything after that answer is the production code path.
The films are silent (`audio_mode: none`). No independent quality review was run, and no
score is claimed.

The web files follow the `data` study: the 1080x1080 render is centred in a 1440x1080 frame
of its own background colour, the audio track is dropped, and H.264 is re-encoded at CRF 26
with faststart. The WebP poster is the final frame. Hashes are in `web-media.sha256`;
contact sheets are `*-contact.png`.

## AvalAI switch: composer output unchanged

The same change replaces Sarovi with AvalAI as the first motion text gateway. It only
touches provider wiring. `composition-digests-*.txt` hash the sanitized, transition-injected
composition of every accepted fixture plan (baseline-9, release-20261201 workflow and
produce, produce-v5) in reel and square, 8 s and 15 s, EN and FA: the 32 digests from commit
470f143 and from this change are byte-identical.

On the owner's decision, `quality/motion/release.json` was re-pinned to the new motion
source hashes; provenance is in `quality/motion/candidates/release-20261209-avalai/`.
