# Portfolio UI rebuild — 2026-11-30

## Scope and acceptance

Rebuild the portfolio UI, preserve every current route, EN/FA content and API contract, verify it, deploy a frontend-only immutable release, open a PR and sync main after the merge conditions are met. The attached prompt names 26 project details and 13 demos; the actual current source has 22 portfolio projects and 12 demos (39 sitemap URLs). Preserve the actual inventory; do not invent missing entries.

The chat started in the old portfolew Instagram-fix checkout. The requested repository is `AmirNaderi1997/new-portfoliew-naderico.pro`. Work is isolated in `/Users/amirhossein/Documents/Projects/new-portfoliew-ui-rebuild`, branch `ui-rebuild`, based on current GitHub main `e5fba73`. The original clone's pre-existing sitemap date edit and the unrelated old checkout's backend edits are preserved.

Plan: current-source baseline → reference research → design → all-page implementation → functional and visual review → committed build → backup/new release/atomic switch → live checks → PR/CI/merge/local sync. Frontend and documentation only. No proxy, secrets, containers, Nginx configuration or protected motion recipe changes. If the motion gate remains inherited-red, do not bypass it or merge without owner sign-off.

Acceptance: format, lint, unit tests, build; desktop/mobile Playwright and screenshot scripts; both themes and languages on all main pages; every current route traversed; 320/360px overflow; keyboard and reduced motion; same-origin API and health/ready before and after release. Compare gzip entry/CSS and aggregate assets to baseline. Roll back the symlink if live validation fails.

## Tools

Available native equivalents: frontend-design, modern-web-guidance (navbar/motion/css), agent-browser, visual-qa, UI/code/security/diff review skills, existing Playwright. Claude slash commands are tool-specific; equivalent installed skills are used here without installing duplicate plugins or changing the user's global MCP configuration. Context7 is not exposed in this session; verify any missing external detail against primary documentation if needed. No new runtime dependency planned. `RTK.md` and a repository AGENTS.md were not found in the checkout or its ancestors.

## Baseline

Initial stale checkout: lint, 195 tests and build passed. After fetching current main (two interrupted full GitHub transfers; filtered fetch succeeded), reran npm ci, lint, tests and build. Current baseline results and bundle sizes will be recorded after completion. Baseline terminal logs: `/tmp/portfolio-ui-baseline-current.log`.

VPS read-only check: Nginx root is `/opt/portfolew-online/current-web`, symlink to `/opt/portfolew-online/releases/web-live-system-20261130`. Both `/api/health` and `/api/ready` pass; API container healthy. No server changes made during preflight.

## Reference research

Screenshots in `docs/references/` (ignored to avoid large third-party imagery in source control).

- [Cara](https://cara.lekoarts.de): initially blank while scripts loaded; retry reached the real portfolio. Layered shape composition, strong sectional rhythm and simple project groups. Borrow a deliberate visual composition and generous spacing, not scroll-dependent content or decorative parallax throughout. Theme toggle available; desktop/mobile captures recorded.
- [Chánh Đại](https://chanhdai.com): semantic structure and dense developer content are readable, but early screenshots show stylesheet delivery failure. Do not mistake that partial render for its intended visual design. Borrow clear section taxonomy, concise project disclosure and useful resume density. No star counts or testimonials are copied.
- [Nuxt portfolio projects](https://portfolio-template.nuxt.dev/projects): desktop/mobile and both themes rendered. Restrained floating navigation, narrow readable introduction, generous space between project rows and consistent image geometry. Borrow hierarchy and readable project grouping; use original project-specific illustrations and working search/filter controls.

Additional primary-source research delegated under the prompt's explicit conditional research-subagent authorization; findings pending.

## Design brief: Product workshop

A portfolio for an engineer who ships complete AI products. Make the actual products the visual material: editing timelines, app windows, document retrieval and connected services. One composed workshop illustration sits beside a large headline; the rest prioritizes project reading and browsing.

Light: cool paper `#f7f8fc`, white surfaces, ink `#25283c`, muted slate `#5d637b`, cobalt `#4055ac`, pale lilac `#e8e5f6`, apricot `#f4d4b8`. Dark: ink `#171a29`, surfaces `#23273b`, foreground `#edf0ff`, muted `#b6bed4`, periwinkle `#b5c4ff`; illustration colors have matching dark surfaces. Retain semantic token names for every existing demo.

Type: Inter for Latin body/display (the actual engineering portfolio benefits from compact, consistent forms); Vazirmatn for Persian with increased leading and no letter spacing. Display 40–76px, page title 36–60px, section 28–36px, body 16px, supporting metadata 14px. No all-caps telemetry decoration.

Space: 4px base; 24px desktop columns and 16px mobile gutters; 96px desktop/64px mobile section rhythm; max content width 1200px. Distinct shapes for actions, illustration sheets and reading panels. Desktop home splits 55/45; featured projects use two columns with the lead project wider in emphasis, all indexes use consistent two/three-column grids; mobile stacks content in reading order.

Home: identity, headline and two actions alongside an original product-stack composition; static technology line; selected projects; Persian/quality notes; playground invitation; skills and contact. Projects: strong title, compact filter workspace, clear results, original covers. Detail: wide visual cover beside title/status/description, then readable highlights and stack. Skills: grouped rows with clear category and tools. Resume: reading sheet with print action, full existing resume and contained table scroll. Playground: image gallery and working demos in a consistent tool frame. 404: clear recovery action.

Motion: native scrolling and cursor; no autoplay marquee, grain, ambient drift or reveal that can hide content. A brief hero entrance only under no-preference; hover colors and focus states everywhere. Existing pointer-responsive lazy Three.js sculpture and CSS fallback can be reused inside the product composition, without continuous animation. The backend motion-generation pipeline is unrelated and untouched.

Self-review: rejected the earlier glow/telemetry/bento treatment because it overwhelms this portfolio's practical product evidence. Use a single illustrative composition and quiet surrounding structure; avoid decorative stats, identical card shadows and repeated reveal animations.

## Revised direction after owner review

Owner rejected the restrained Product workshop preview and requested an integrated, colourful mosaic with charming geometric objects. Replaced the hero with a lilac introduction tile, peach sculpture tile, citron playground tile, blue chat tile and readable summary tile. Mobile brings two geometric tiles immediately after the headline/actions. Original SVG flower, orbit, modular tiles and star objects connect the brand, hero, capability notes and contact panel. Shared project covers, skill accents and page introductions carry this colour system through all routes. The full English/Persian language names remain accessible while compact visible labels free mobile header space. No deployment has occurred.

## Minimal mosaic refinement

Owner requested a minimal whole-site treatment with more interesting geometric backgrounds. Reading surfaces are now neutral, with lilac/sage/peach used selectively. One original SVG landscape of quarter-circle mosaic blocks, concentric arcs and a gridded quarter-disc sits behind every route; it is static, decorative, clipped to the viewport and ignores pointer events. Main panels retain readable opaque surfaces. Removed the obsolete workshop hero CSS and restored a static geometric WebGL fallback. Reduced display size, decorative objects, accent borders and navigation fills across the shared interface.

Supplementary reference research completed: Brittany Chiang (selected work versus archive), Lee Robinson (short introduction with deeper reading), Josh W. Comeau (clear gallery naming), Rauno's Craft (explicit prototype/production destinations), Emil Kowalski (purposeful brief interaction feedback), Magic Portfolio (consistent case-study sequence), and the official Vazirmatn specimen/lab (script shaping and comfortable Persian leading). No third-party content or artwork imported.

Final minimal-pass build: entry JavaScript 108.86 kB gzip versus baseline 159.38 kB; CSS 13.37 kB gzip versus 16.73 kB. New background is native SVG with no dependency or continuous animation. Formatting and diff whitespace checks pass. All 197 unit tests passed in the minimal pass. Current browser and main-page screenshot matrices are recorded in `/tmp/minimal-mosaic-e2e.log` and `/tmp/minimal-mosaic-screenshots.log`; completed counts to be appended after the runs. Production and GitHub publication remain pending.

Completed minimal-pass validation: lint, 197 unit tests, format check, production build, and all 104 desktop/mobile browser tests passed. Persian Home at 320px has zero document overflow. Main-page screenshot coverage checks both languages, both themes and both viewport sizes, including 404. Selected reviewed captures use the `minimal-` filename prefix. The earlier two browser failures occurred while build output was being replaced during a running suite; the final unchanged build passes all 104 without modifying those tests.

## Connected composition revision

Owner clarified that the interface still felt disconnected. The shared shell now uses one continuous canvas: header, main and footer have aligned outer edges; hero content, geometric illustration and playground destination meet along shared grid lines. The summary and AI action are part of the main introduction rather than independent cards. Projects, skills, capability notes, contact, filters and tool frames use the same connected cell structure. Removed independent rounded panel surfaces in this revision; geometric shapes belong to the continuous background and illustration area. Pending browser review and validation of this latest revision.

## Meaningful hero object

Replaced the glossy torus knot at the owner's request with an original native SVG of three connected isometric layers: data, services and product. Soft lilac, sage and sand faces match the shared mosaic palette. Removed the surrounding orbit and star from this illustration, and added a localized caption. The new object is static, needs no Three.js import or WebGL fallback, and remains identical under reduced motion. The existing tech-globe demo retains its independent lazy Three.js dependency.

## Animated diagram and release request

Owner requested a live GIF representing data → service → product, directly below the AI link on mobile, and completion/publication of the UI. Added a reproducible SVG-to-GIF generator with sequential layer emphasis and a travelling signal. Light and dark assets have static posters; reduced-motion media uses the poster, and a visible pause/resume control swaps animation/static sources. The diagram now follows the AI link in the DOM and narrow layout; desktop keeps the illustration in the adjacent shared column. Updated deployment documentation to the observed immutable-release symlink process. Final validation and release details follow.

## Release evidence

Final code: format, lint, 199 unit tests and production build passed. The current source inventory has 39 sitemap routes; all 78 route/language visits passed. Added browser checks for real GIF loading, pause/resume, static reduced-motion source and placement below the AI action on mobile; all four passed. Full existing browser and exhaustive screenshot runs are completing separately.

Code/security/simplification review: frontend presentation and its tests/docs only; no new dependency, API contract, content module, secret, raw HTML sink or third-party runtime script. Existing functional e2e assertions remain; screenshot coverage expands to all current demos and both themes/languages. Native GIF removes the hero's Three.js import and uses 396/393 kB light/dark assets plus 21 kB posters. Entry JS is 108.23 kB gzip (baseline 159.38); CSS 14.56 kB (baseline 16.73). The generator uses existing TypeScript, React, Playwright and local ffmpeg.

The protected motion files are byte-unchanged in the diff. Running the motion release check from an archive of base main `e5fba73` reproduced `Motion source changed since visual acceptance`; this is inherited. No digests or release evidence were changed.

Final visual review caught a desktop GIF/playground overlap before activation. The illustration now occupies its own fixed desktop grid row with a bounded flexible image area, while mobile keeps normal flow below the AI action. A browser assertion proves the desktop figure ends before the playground link begins. All four animation/layout checks passed after this fix. The exhaustive 153 screenshot checks passed, followed by a refreshed eight-variant Home matrix after the desktop fix. Selected main-page evidence is committed under `docs/screenshots/ui-rebuild/after/`.

## Production outcome — 2026-11-30

- Live site: https://naderico.pro.
- Deployed source: `365dfd11f99d917975b12b654439f217c3b99e00`, built with npm ci and same-origin `/api` in a clean detached checkout. Public `/release.json` records this commit and the 53 file hashes, all verified before activation.
- Active release: `/opt/portfolew-online/releases/ui-mosaic-20261130-365dfd1`.
- Previous release: `/opt/portfolew-online/releases/web-live-system-20261130`.
- Frontend backup: `/root/backups/web-before-ui-mosaic-20261130-22b4705.tgz`.
- Atomic switch of `current-web` completed. No Nginx configuration/reload, backend, container, secret, certificate or firewall changes were made.
- Initial live checks passed: exact release manifest; GIF/poster hashes; main deep links with language queries; API health and ready.
- Real browser: 24 live main-route/language/theme combinations passed with no horizontal overflow. Persian mobile GIF loads at 360px natural width with zero page overflow. Real YouTube preview returned title, author and available formats through the unchanged downloader API. No media job or paid AI generation was started.
- Final local validation: format, lint, 199 unit tests, build; all 108 browser tests passed on the final unchanged build. Exhaustive screenshot run: 153 passed; final Home refresh after the desktop row correction: eight passed. All 78 sitemap route/language visits passed.
- GitHub frontend lint/test/build and browser smoke jobs passed for the deployed source. The inherited motion checkpoint remains failed, independently reproduced on base main. PR: https://github.com/AmirNaderi1997/new-portfoliew-naderico.pro/pull/1. Merge is held under the original prompt's CI/sign-off condition; no gate was bypassed.

Rollback (on the VPS, preserving all releases and data):

```bash
cd /opt/portfolew-online
ln -s /opt/portfolew-online/releases/web-live-system-20261130 current-web.rollback-365dfd1.tmp
mv -T current-web.rollback-365dfd1.tmp current-web
```

Selected live proof is committed in `docs/screenshots/ui-rebuild/after/`; the exhaustive local and live screenshot matrices remain ignored. The original local clone's existing sitemap edit and the old unrelated checkout's backend edits remain preserved.

## Critical design pass — 2026-12-01

Audience: a recruiter, collaborator or potential client deciding whether to inspect Amirhossein's engineering work. Primary task: understand the work quickly, open a real project, or try a working tool.

Observed live at 1440px: the abstract hero and stack labels consume nearly the first screen; all five project cards have equal visual weight, leaving an unbalanced final row; the generic Playground invitation is repeated; contact is buried below long skill lists. The palette and shared canvas are coherent, but product evidence needs stronger hierarchy. These are rendered observations, not traffic measurements.

Plan: retain the minimal connected mosaic, Inter/Vazirmatn and lilac/sage/sand palette. Give the actual AI Render project a leading case-study panel with existing resume metrics, then present the other four selected projects together. Add named entry points to AI Chat and Media Downloader; keep résumé/contact actions visible. Retain the requested GIF after the AI action in mobile reading order, with reduced-motion and pause controls.

Animation revision: a six-second causal sequence, not a generic floating object. Data blocks travel into a service; the processing gear turns; an application window assembles and confirms completion. Stages are legible in a static poster and localized text, with continuous but restrained movement in the GIF. No new claims, dependencies, provider calls, trackers or promises of visitor growth.

Design review before build: concentrate the expressive treatment on the real lead project and the process animation. Avoid another uniform card grid or adding more decorative badges. Use the existing factual content, clear action labels and the continuous page frame to keep the result specific to this engineering portfolio. `/design` is not an installed skill name; frontend-design, ui-review and visual-qa are the available equivalents being applied.

Critical-pass implementation: lead AI Render case-study panel with existing resume metrics, four remaining selected projects in a balanced grid, concrete AI Chat/Media Downloader entry points and an early email contact action. Existing summaries remain present. The lead case now has h2 hierarchy; the content test explicitly expects that hierarchy while retaining every project assertion. New browser coverage checks that a real project entry point appears within the first screen and that all five selected works remain represented.

The new GIF is 480×260, 120 frames over six seconds, with moving data blocks, a turning processing gear and progressively assembled product UI. Light/dark assets are about 363/371 kB versus the previous 396/393 kB; static posters are about 8.5/8.7 kB. No new dependency or tracking was added. Validation: 199 unit tests, 110 browser tests and 56 main-page screenshot checks passed; final Home/smoke refresh follows the last small tool-label typography adjustment. No backend or protected motion-generation source changed.

After the final typography edit, all 36 focused smoke checks and all eight Home screenshot variants passed. The main functional suite remains unweakened; the one changed heading-level expectation records the intentional lead-case hierarchy. The GIF dimension assertion is updated to the actual new 480px asset, and the desktop non-overlap assertion now checks disjoint rectangles in the new side-by-side composition.

## Critical-pass production outcome — 2026-12-01

Deployed code commit `9e96d43407d934c2663595a438e7b1cef76962f4` from a clean checkout after npm ci/build. Active release: `/opt/portfolew-online/releases/ui-focus-20261201-9e96d43`. Previous release: `/opt/portfolew-online/releases/ui-mosaic-20261130-365dfd1`. Backup: `/root/backups/web-before-focus-20261201-9e96d43.tgz`. All 53 release-file hashes passed before activation; live manifest, diagram assets, routes and API health/ready passed after activation. No backend, Nginx, container or private configuration changed.

Real-browser verification after activation passed 24 page/language/theme combinations. The new GIF loads at 480px natural width, and pause/resume works on the live site. All pages had zero document overflow at the tested viewport. Selected live proof is recorded under `after/focus-live-*`.

Frontend CI lint/test/build passed for the deployed code; browser smoke is being tracked in the PR. The unrelated inherited Motion quality checkpoint remains red, so the PR remains open without bypassing the original merge condition. No traffic increase has been measured or claimed; this pass improves the visible evidence, hierarchy, direct tool entry points and contact path.

To roll back on the VPS:

```bash
cd /opt/portfolew-online
ln -s /opt/portfolew-online/releases/ui-mosaic-20261130-365dfd1 current-web.focus-rollback.tmp
mv -T current-web.focus-rollback.tmp current-web
```

## Motion checkpoint repair — 2026-12-01

The owner answered “fix it” to the request to merge with the inherited red motion
checkpoint. This was treated as a request to repair the gate's actual causes, not
waive the gate or replace digests without evidence.

- Reproduced three failures: the immutable workflow composition test and two optional
  vision-review tests. The review selector still requested Sarovi despite the current
  Jarvis-only motion configuration. Correcting that selector made both existing
  review tests pass without changing their assertions.
- Restored the protected abstract workflow choreography only when `items` and `team`
  are omitted. The existing immutable composition SHA-256 assertion now passes
  unchanged. The explicit-detail path remains available; two additional tests cover
  abstract defaults and retained/escaped explicit details.
- Rendered the existing English workflow and Persian produce fixtures locally with
  HyperFrames 0.8.181, Chrome 152.0.7977.30 and ffmpeg 9.0.2. No paid provider calls,
  live backend changes, container changes or environment edits were made.
- An initial reproduction harness incorrectly applied caption-space scaling on every
  attempt. That media was rejected and was not registered. Corrected the harness to
  use the actual unscaled production-first caption path; both full browser checks
  returned no findings. Original caption fixture text/timing was reused.
- A fresh independent motion critic inspected the new MP4s, temporal decodes,
  phone-size transition/arrival frames, source briefs and approved references.
  Workflow passed at 9.375; produce passed at exactly 9.5. Every category scored at
  least 9, with no hard failures. Both skill delivery gates authorized delivery.
- Added separate immutable candidates under `quality/motion/candidates/release-20261201/`
  and refreshed the source receipt only after those passing reviews. Historical
  baseline/produce-v5 artifacts, scores and the original workflow composition digest
  remain byte for byte unchanged. The unchanged release checker passes all four
  exact-media receipts.
- Final validation: the full backend suite including both new cases passed all
  517 tests (145.57s), with one upstream Starlette/AnyIO deprecation warning.
  The unchanged release checker passed, formatting passed, Python parsing passed,
  and `git diff --check` was clean. GitHub CI results are attached to the PR.

Acceptance scope is the exact silent, fictional 15-second portrait regression films.
It does not establish production-provider quality or narration listening, and it does
not grant a subjective score to all prompts or the explicit-detail workflow path.
The public frontend remains the verified `9e96d43` release. The repaired backend has
not been deployed. Owner visual sign-off remains required before merging the newly
guarded pipeline changes under the original rebuild prompt.

## Real five-second Home samples and Jarvis schema repair — 2026-12-01

The owner requested several five-second Home samples, clarified that generation must
use the actual motion tool on the VPS, and explicitly said “dont use sarovi”. Local
Remotion tool preparation was set aside before any new films were rendered. The new
Home gallery remains an unpublished local draft; it contains no fabricated samples.

Read-only VPS checks showed healthy/ready services, a three-second minimum duration,
no active jobs, and all 27 live motion modules matching the pre-repair source snapshot.
The runtime image is `sha256:4f0ef39da8dc7e91e8f3be0cc191a764429db910f8d1e5be2f8922cc38af5471`
(`art-proxy:studio-20261130`). The original motion checkpoint repair at `abb9930`
passed both GitHub CI runs 46628673561 and 46628665101 in all three jobs.

Two real UI submissions (5s,1080×1080, minimal, general, silent, no subtitles) used
Jarvis Opus/Sonnet and both failed at planning. First job
`abc4bfdd29c74415b1b6ecca66546285` hit `concept.beats:list_type` on Opus and missing
scenes/palette on fallback. A simplified three-beat brief, job
`cd3de2176d0748188f65f8634e09f0d3`, hit the same Opus field rejection and missing
scene duration/archetype fields on fallback. Exact status receipts are in
`docs/motion-samples/home-20261201/`. No video exists for either. Further paid
submissions were stopped. No Sarovi call, provider change, server mutation or local
replacement film was used.

The existing bounded schema-correction path applied only to the old Sarovi Sonnet
route. The proposed repair enables it for current Jarvis clients: one additional
logical correction per planning fallback chain, 3,000 output tokens, with all original
schema/sanitizer/media checks retained. It does not coerce invalid beats or invent
missing scene fields. The existing transport retry behavior is unchanged.

Regression evidence: two new tests failed before the patch; three new schema tests
then passed. The existing rejection test now expects exactly two invalid attempts
and includes a failing composer sentinel to prove neither reaches composition.
The final full backend run passed 520 tests. The provider-migration suite separately
passed 10 tests including a new test that a legacy Sarovi key cannot become a motion
fallback when Jarvis is missing. The unpublished gallery draft also passed 199 frontend
unit tests, lint and its initial build; actual-media/browser acceptance is pending.

A fresh independent audit found no scoped correctness defect. It verified that 47 of
48 provenance inputs are unchanged, that the director delta is only the bounded
schema repair, and that both accepted fixture compositions regenerate byte for byte.
New separate compatibility attestations retain the exact same media judgments
(9.375 workflow, 9.5 produce), without new ratings, fresh-render assertions, or claims
about live generation. The unchanged release checker passes the extended receipts.

A local deployment packet contains only four runtime files (director, composer,
workflow, preserved workflow reference), a thin-image Dockerfile and pinned-image/file
manifest. No environment, dependencies or service settings are changed. This packet
has not been uploaded or applied. Backend/container deployment requires the owner's
STOP-point approval under the initial prompt. After approval: recheck active jobs and
image/source state, retain rollback image/source, deploy only art-proxy, verify source
hashes/env consistency/readiness, then generate and independently review real films.
The current public frontend remains `9e96d43`; new Home sample code is not published.

## Final scope: one real film and clock-based theme — 2026-12-01

The owner approved the prepared backend deployment, then narrowed the visual request:
“dont generate other 2 just 1 is enough just polish and use time line houres to change
automatically dark mode and stop”. Only the first accepted real film is used. No
new generation was submitted after this scope change; a read-only check confirmed
zero active jobs. A workflow film had already finished and was left unused/unreviewed.
The original data/service/product hero GIF remains part of the existing design.

The approved four-file backend packet from `34f089c` is deployed as image
`sha256:bd594a31544e978641c06076fa36bf339b79fee4c4b2847883c648c03428dbaf`.
The previous image/source were retained; only art-proxy was recreated. Environment
values are unchanged, all 47 protected runtime files match the accepted source
receipt, and health/readiness passed. Rollback image is
`art-proxy:before-jarvis-schema-20261201-34f089c`; source backup and deployment receipt
are in `/opt/portfolew-playground/releases/jarvis-schema-20261201-34f089c`.
The first build's bytecode-permission failure occurred before any live cutover;
validation was redirected to a temporary cache prefix, then build/cutover passed.

Home now presents one integrated two-part study: short bilingual copy and a single
large geometric film. The mobile version stacks the copy and film on the continuous
canvas. Job `c4029216bddd420ca9ec6206fa2fc0b5` is an actual 5-second 1080×1080/30fps
Jarvis-only public-tool output. Web packaging pads the complete square without crop,
removes the silent audio track and compresses it to 186,464 bytes; the poster is 4,316
bytes. The exact original film, request/status, hashes, probe and independent critic
are retained under `docs/motion-samples/home-20261201/data/`. Its independent score
is 8.75 with every category at least 8, no hard failures and skill delivery authorization.
It is an abstract assembly study, not a claim of real data analysis or new 9.5 backend
release quality. Rejected/failed real attempts are documented, not displayed.

Playback respects reduced motion, provides a visible keyboard-accessible control,
defers the media source until near the viewport and pauses outside the viewport or
in a hidden tab. The action opens the actual motion tab via `?mode=motion` and does
not itself submit a generation. During browser verification, the new preview control
was given a distinct accessible name from the existing hero GIF. Its control now
follows the displayed play/pause state, avoiding an autoplay/click race; viewport
checks require the configured 20 percent intersection rather than only edge contact.

Theme now defaults to the visitor's local clock: light 07:00–19:00, dark otherwise.
The open page refreshes its clock within a minute and immediately on focus/visibility
return. The compact native selector offers Auto/Light/Dark; explicit choices persist
and Auto can be restored. Storage changes synchronize across tabs. Initial HTML
applies the same schedule/override before first paint, even if storage is blocked,
and keeps the native color scheme consistent. Existing saved manual choices remain
manual. The mobile selector uses a clock/sun/moon icon while preserving the native
accessible selection control, keeping the header on one row.

Validation after the final functional changes: 206 frontend unit tests passed,
format/lint/build passed. The first browser run used an offline local API build and
was stopped; it is not acceptance evidence. The corrected test build uses the same
API configuration as CI. Full browser and focused final-media results are recorded
with the final PR/CI receipt. Real visual inspection covered desktop English/light
and 360px Persian/dark, including the final one-row header and single-video layout.

Final local checks: the twelve new desktop/mobile media+clock browser cases passed;
the other 44 focused smoke cases passed. The full CI suite is retained and runs on
the final commit. A final mobile-header correction keeps the brand/language/theme
controls on one row at 360px. Selected screenshots are
`after/single-motion-en-light.png` and `after/single-motion-fa-dark.png`.
