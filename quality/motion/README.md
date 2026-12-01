# Motion quality checkpoint

`baseline-9/` is the immutable reference for the reviewed workflow family. Its exact production MP4 scored9.0 in independent visual review. That score does not certify arbitrary prompts or human audio quality. The Persian audio report is a separate reliability regression example, not a9.0 visual claim.

Recovery source: Git tag `motion-quality-9-20261026`, release `1affc6368c25d547ea100433043915d332b0dfc8`. The tag preserves the working generator, refresh recovery and Persian caption repair. The checkpoint commit preserves the MP4, captions, recipe, critic, metadata and SHA-256 integrity. On the VPS use the protected source/env/database backup and `art-proxy:quality-9-20261026` image before changing production.

Run `PYTHONPATH=proxy python3 -m pytest proxy/tests/test_motion_checkpoint.py -q`. CI must pass this gate. Changing the recipe digest or baseline media to silence a failure is not acceptance. Preserve this baseline; add a versioned candidate with fresh independent review, media hashes and score scope. A visual release requires mean>=9.0, each category>=9 and no hard failure. A9.5 upgrade requires mean>=9.5, each category>=9 and no hard failure. Do not round scores up. Include Persian and English, caption collisions, active/final reload, voice-required output, target aspect ratios and duration checks in release evidence.

This is a recoverable release checkpoint and regression floor for tested cases, not a mathematical guarantee of subjective quality for every generated video. Each new composition family needs its own reviewed examples. Keep all hard voice, quote, subtitle and file checks enabled.

The release gate is `python scripts/check-motion-release.py`; CI runs it before the backend suite. It verifies every accepted media/review hash, source and vendored runtime asset hashes, and unrounded score floors. A source change invalidates the acceptance snapshot until new evidence is reviewed. `release.json` records the current accepted families and never upgrades the baseline score by assertion.

`candidates/produce-v5/` is the independently reviewed15-second Persian illustrated farm-to-doorstep candidate at9.5. It is a shared subject renderer selected by explicit produce+packing/delivery intent in either language, not a patch to one job or brand. Other composition families keep their current behavior. The baseline9 workflow HTML is unchanged byte for byte. Local visuals alone do not certify provider-written narration or the generated production film; keep those production checks in release evidence.

The normal `proxy/deploy/update-vps.sh` path runs the same source/media gate before SSH or provider-key handling. GitHub branch protection is unavailable on the current private-repository plan (API403); CI reports alone cannot force every maintainer to wait. The deployment guard supplies a fail-closed check for the normal release path. Deliberately bypassing the script or changing its policy still requires maintainer discipline. Never make the repository public or change account billing to enable a check without an explicit user request.

## 2026-12-01 regression repair

`candidates/release-20261201/` adds two freshly rendered, independently inspected,
provider-free visual proofs. The original baseline and produce-v5 media, critics,
score floors and composition digest remain unchanged. The new workflow proof scored
9.375; the new Persian produce proof scored exactly 9.5, with every category at least
9 and no hard failures. These are separate reviews of exact new MP4 bytes, not
rescoring of the old candidates.

The default workflow now uses the preserved abstract choreography when neither task
names nor team members were supplied. Its generated HTML again matches the original
baseline digest byte for byte. Explicit task/team details retain their existing path.
The optional vision-review client now follows the configured Jarvis motion provider;
previously it silently skipped review while looking for an unavailable Sarovi client.

Each new candidate includes the exact plan, raw and captioned compositions, captions,
probe, contact/temporal sheets, unmodified critic JSON, research/reference records,
clean browser-check result and source/runtime provenance. The source snapshot is
bound to these two exact fictional fixtures. It does not certify every prompt,
explicit-detail workflow, other format/duration, production provider, voice quality,
or human audio listening. Videos are silent technical proofs at 1080×1920, 15s.

The local reproduction uses `compose_storyboard`, the production sanitizer and
transition injector, `caption_layer`/`inject_captions`, and
`HyperframesRenderer.check`/`render`. Both accepted captioned documents passed the
full browser check without scaling. This matches the first attempt in
`MotionStore._burn_captions`; `reserve_caption_space` is only a fallback after a
caption-layout error. An initial local harness mistakenly scaled every scene; its
rejected reviews were retained in scratch evidence and were not accepted into the
release. The new Persian captions use the existing produce-v5 fixture's exact copy
and timing, rather than duplicating scene headings.

## Jarvis schema correction — 2026-12-01

Two real five-second square jobs submitted through the public tool failed at planning:
Opus returned a field shape rejected at `concept.beats`; the fallback omitted required
storyboard fields. No generated film came from either attempt. The new planner repair
permits one schema-correction call per `_run` fallback chain for Jarvis, at the existing
3,000 output-token bound. It still rejects invalid plans before composition, then runs
all normal sanitizer/render/media checks. Transport-level network retries are unchanged.
Production factories remain Jarvis-only and do not fall back to a legacy Sarovi key.

`candidates/release-20261201-schema-repair/` contains fresh independent source-compatibility
attestations for the exact existing media. The critic verified all media/recipe bytes,
the one-file source delta, unchanged output from both fixture plans and the new bounded
repair tests. Scores are retained from the same previously inspected films; none were
increased and no new five-second output or production success is claimed. Historical
critics remain unchanged. No fresh render is asserted or needed for this exact-media
compatibility review. Production deployment and real post-repair acceptance are pending.
