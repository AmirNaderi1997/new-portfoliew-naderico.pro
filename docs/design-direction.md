# Design direction — "Live System"

Status: historical direction, superseded by the [connected mosaic rebuild](ui-rebuild-2026-12.md). Owner: Amirhossein Naderi. Applies to every page, EN + FA, dark + light.

## 1. Research: five reference portfolios

| Site                                                        | Why it is legendary                                                                                    | What we take                                                                         | What we leave                                             |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------ | --------------------------------------------------------- |
| **Bruno Simon** — bruno-simon.com (Awwwards SOTM, Jan 2026) | The portfolio _is_ a playable Three.js world. Concept and craft are one thing.                         | A hero you can touch: the 3D responds to the pointer, not just autoplay.             | A whole game world. Recruiters need content in under 5 s. |
| **Stas Bondar ’25** — Codrops case study, Mar 2025          | GSAP + Three.js + physics, with very tight typography and motion timing. Every interaction has weight. | One easing curve and one stagger rhythm across the site; motion that feels physical. | Physics-heavy scenes that need a strong GPU.              |
| **Killian Herzer** — Awwwards, 2026                         | A "dual experience": a crisp, readable UI layered over a live WebGL layer.                             | UI-first glass panels floating over a living background; WebGL never blocks reading. | —                                                         |
| **Aurel's Grand Theater** — Codrops, May 2025               | A single strong concept (a theatre) carried through every page; narrative over decoration.             | One concept, "Live System", carried into copy, icons, labels and motion.             | Blender-authored assets (asset weight, maintenance).      |
| **Robert Borghesi** — Awwwards SOTD                         | A creative coder's portfolio where shaders and particles _are_ the brand, with fast loads.             | Particle field as identity; GPU work kept small and lazy.                            | Full-screen shader takeovers on every route.              |

Sources: [Awwwards portfolio honors](https://www.awwwards.com/inspiration_search/winner_category_portfolio/), [Killian Herzer](https://www.awwwards.com/sites/killian-herzer), [Robert Borghesi](https://www.awwwards.com/sites/robert-borghesi-portfolio), [Stas Bondar ’25 on Codrops](https://tympanus.net/codrops/2025/03/25/stas-bondar-25-the-code-techniques-behind-a-next-level-portfolio/), [Codrops 2025 review](https://tympanus.net/codrops/2025/12/29/2025-a-very-special-year-in-review/).

## 2. Concept: "Live System"

Amir builds systems that run: APIs, workers, models, deployments. The site should feel like the control surface of a
live system. Requests flow in, a core processes them, results ship out.

- **Hero:** an interactive react-three-fiber "signal core". A Fibonacci sphere of instanced particles with a breathing
  mint glow. The pointer bends the field and the core rotates toward it. Bloom gives it light, not glitter.
- **Everything else** is calm, legible glass over that system: a bento grid of real facts from the resume (560+
  tests, ~180 modules, 1080×1920 reels, RTL ASR to PDF). No invented numbers.
- **Voice:** short, active, concrete. Labels read like system telemetry (`status: shipping`, `stack`, `latency`)
  in a mono face. Headlines stay human.

Kept from the previous design: the content layer and all copy, the mint accent and dark-first token system,
logical-property RTL, the SystemSculpture's CSS fallback idea, every route, test hook and playground.

## 3. Tokens

### Color (semantic, dark default, `[data-theme='light']` overrides)

| Token                                 | Dark                              | Light                             | Use                                                                              |
| ------------------------------------- | --------------------------------- | --------------------------------- | -------------------------------------------------------------------------------- |
| `--bg`                                | `#05090c`                         | `#f3f7f5`                         | page                                                                             |
| `--bg-elevated`                       | `#0a1116`                         | `#fbfdfc`                         | header, sheets                                                                   |
| `--surface`                           | `#0f1a20`                         | `#ffffff`                         | solid cards                                                                      |
| `--glass`                             | `rgb(16 28 34 / 55%)`             | `rgb(255 255 255 / 62%)`          | glass panels (with 18px blur)                                                    |
| `--glass-edge`                        | `rgb(255 255 255 / 8%)`           | `rgb(16 35 29 / 8%)`              | 1px inner highlight                                                              |
| `--border` / `--border-strong`        | `#1f3038` / `#36505a`             | `#d8e5de` / `#b4cbbf`             | dividers                                                                         |
| `--fg` / `--fg-muted` / `--fg-subtle` | `#eef6f3` / `#a3b6b1` / `#748984` | `#0f221c` / `#4d6359` / `#5a6e65` | text, all ≥ 4.5:1 on `--bg` and surfaces (light subtle 5.0:1, dark subtle 5.4:1) |
| `--accent`                            | `#8de8c1` (mint, _signal_)        | `#08775a`                         | primary action, live state                                                       |
| `--accent-2`                          | `#ffb86b` (amber, _heat_)         | `#a45a00`                         | secondary highlight, sparingly                                                   |
| `--accent-3`                          | `#7cc4ff` (ice)                   | `#1d63a8`                         | data / info                                                                      |

Gradient mesh: three radial blobs of accent / accent-3 / accent-2 at 10–16% alpha, drifting 40 s. Grain: SVG
`feTurbulence` overlay at 5% (dark) / 3.5% (light) opacity.

### Type

| Role      | EN                                     | FA                                                    | Size (fluid)                  |
| --------- | -------------------------------------- | ----------------------------------------------------- | ----------------------------- |
| Display   | Space Grotesk 600/700, −0.035em        | Vazirmatn 800                                         | `clamp(2.6rem, 6vw, 5.4rem)`  |
| H2        | Space Grotesk 600                      | Vazirmatn 700                                         | `clamp(1.75rem, 3vw, 2.6rem)` |
| Body      | Inter 400/500                          | Vazirmatn 400/500, line-height 1.85                   | 1rem / 1.0625rem FA           |
| Telemetry | JetBrains Mono 500, uppercase, +0.08em | JetBrains Mono for Latin, Vazirmatn for Persian words | 0.72rem                       |

Persian is never letter-split or letter-spaced. Animations split **words** only, so shaping stays intact.

### Space, radius, depth

- Spacing: 4px base (`0.25rem`). Section rhythm 96px desktop, 64px mobile. Gutter 16px mobile, 24px tablet+.
- Radius: `6px` controls, `14px` cards, `24px` bento tiles and the hero frame, full pill for chips.
- Depth: no stacked drop shadows. Depth comes from glass, a 1px inner highlight and one soft ambient shadow on hover.

### Motion

| Token         | Value                                    | Use                          |
| ------------- | ---------------------------------------- | ---------------------------- |
| `--ease-out`  | `cubic-bezier(0.16, 1, 0.3, 1)`          | everything entering          |
| `--dur-1/2/3` | 160 / 320 / 640 ms                       | hover / UI / reveal          |
| stagger       | 60 ms                                    | bento tiles, word reveal     |
| tilt          | max 7°, spring stiffness 180, damping 18 | cards                        |
| smooth scroll | Lenis, lerp 0.1                          | desktop pointer devices only |

`prefers-reduced-motion: reduce` turns off Lenis, tilt, cursor, gradient drift, grain animation, reveal
transforms and the 3D (the static orb renders instead). Content is never hidden behind an animation that may not run.

## 4. Page-by-page plan

- **Shell (all pages):** glass sticky header with a pill nav and an active "signal" dot; grain + gradient mesh
  background; custom cursor (a ring that grows on links) on fine pointers only; Lenis smooth scroll; footer with
  telemetry line.
- **Home:**
  1. Hero: telemetry eyebrow (`status: open to remote · Isfahan`), word-reveal headline, pitch, two CTAs,
     3D signal core on the opposite side (mirrors in RTL), stack ticker underneath.
  2. Bento "What I ship": AI Render (large, with 1080×1920 / 560+ tests / ~180 modules), AI App Builder,
     RAG Platform, SSH Manager Pro, Persian-first (RTL from ASR to PDF), Quality (tests and release gates),
     Playground (live tools), Contact.
  3. Featured projects as tilt cards.
  4. Skills overview.
  5. Contact CTA panel.
- **Projects:** intro, filter chips (existing), tilt cards in a responsive grid.
- **Project detail / Skills / Resume:** same tokens and glass sections, typographic refresh only. The resume stays
  print-friendly (`data-print` rules untouched).
- **Playground index:** polished cards (glass frame, image zoom and lift on hover, tilt, category telemetry
  label). Each tool page keeps its working UI.

## 5. Performance and accessibility guardrails

- The 3D is a separate lazy chunk, loaded after first paint when the hero is visible and the device passes a
  capability check: WebGL available, not reduced motion, not Save-Data, ≥ 4 cores and ≥ 4 GB memory where reported.
  Otherwise a CSS orb renders. DPR is capped at 1.5, and the frameloop pauses when the hero is off-screen or the
  tab is hidden.
- Heavy libraries (three, @react-three/*, postprocessing) never enter the entry chunk.
- WCAG 2.1 AA: contrast tokens above, visible focus ring, skip link, real buttons and links, `aria-hidden` on
  decoration, a cursor that never replaces the system cursor for keyboard users, no information carried by color alone.
- RTL: logical properties only; the hero, bento order and tilt directions mirror from `dir`.

## 6. Rejected options

- **A full 3D world (Bruno-style).** Spectacular, but it hides the CV behind a game, weighs megabytes, and fails on
  low-end phones, which are common for the Persian audience.
- **WebGL page transitions.** High complexity with little gain for a content site, and they fight the router and
  accessibility focus management.
- **Neon purple cyberpunk.** The generic AI-site look, and it clashes with the existing mint identity.
- **Horizontal scroll storytelling.** Awkward with touchpads, hostile to RTL, and bad for keyboard users.
- **A pure brutalist type-only site.** Strong, but it drops the "builds real systems" signal the 3D core carries.
