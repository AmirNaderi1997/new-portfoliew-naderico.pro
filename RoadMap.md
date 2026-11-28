# RoadMap — Portfolew

Portfolew is the personal portfolio site of **Amirhossein Naderi**, Python Backend & AI
Engineer. Bilingual (EN / FA), static, deployed to GitHub Pages.

Stages ship in order. A stage is done when every acceptance item in it passes — not when
the code exists.

---

## Stage 1 — Foundation and content ✅

Get the truth into types and prove it renders in both languages. Design deliberately
plain.

- Planning docs: `SKILLS.md`, `RoadMap.md`, `GuideLine.md`, `Prompts/README.md`.
- Resumes committed as the source of truth: `content/resume-en.md`, `content/resume-fa.md`.
- Typed content model: `profile`, `skills`, `projects`, `experience`, `education`.
- Vitest coverage test that fails when the resume contains a project or skill the data
  does not.
- Vite + React + TypeScript + Tailwind, ESLint, Prettier, Vitest.
- Language switch: sets `lang` + `dir`, persists, defaults from browser language.
- Minimal home page rendering name, summary, skill groups, projects grid.
- GitHub Actions CI (lint, test, build) and a Pages deploy workflow.

**Done when:** `npm run lint`, `npm test`, `npm run build` all pass; the dev server shows
both languages with correct RTL; the coverage test proves the resume is fully mapped.

## Stage 2 — Pages, design and the full resume ✅ (this stage)

The resumes were replaced with the full GitHub-based version — 26 projects and a
15-row Technical Skills table — and the site was built out over it.

- Content: every project and every skill-table row mapped. `skills.ts` is generated
  from the resume table so the strings cannot drift; projects carry `resumeName` as the
  join key. The coverage test parses the table rows and both kinds of project heading,
  and fails in either direction.
- Routes: `/`, `/projects`, `/projects/:slug`, `/skills`, `/resume`, 404. Deep links
  work on Pages via `dist/404.html`, so URLs stay clean rather than hash-based.
- Projects page: filter by category and tech tag, plus search, all held in the query
  string so a filtered view is linkable.
- Design system: semantic colour tokens, dark-first with a light-mode toggle persisted
  to localStorage and applied before first paint.
- Motion: one rising fade, fully disabled under `prefers-reduced-motion`.
- Accessibility: skip link, landmarks, `aria-pressed` on both toggles, visible focus
  rings, keyboard-reachable nav.
- Resume page renders `content/resume-*.md` directly and prints to PDF.
- SEO: per-page title/description/canonical/OG, JSON-LD `Person`, `robots.txt`, and a
  generated `sitemap.xml` with a test that fails when it drifts.
- Playwright smoke test over the production build in both languages at 1280px and
  360px, wired into CI; screenshots in `docs/screenshots/`.
- A nav slot for Playground, rendered as "soon" rather than a dead link.

**Done when:** every project in the data has a reachable detail page in both languages;
keyboard-only navigation covers the whole site. ✅ — 26 detail pages are asserted by the
jsdom suite and spot-checked in a real browser.

## Stage 3 — Playground

- Ten browser-only demos at `/playground/:slug`: Vazhle, Terminal, GitHub Stats,
  Object Detector, Audio Visualizer, Generative Art, Tech Globe, Neon Snake, Typing
  Race, and Crypto Ticker.
- A bilingual Playground index with preview images, one-line summaries and tech tags.
  The nav links to it, and the same ten items appear in Projects as site-only entries.
- Each route loads its own component. TensorFlow.js and Three.js load only on their
  respective routes. Camera and microphone requests follow a button press.
- Unit tests cover each demo's core logic; Playwright opens every route at desktop and
  mobile widths and captures screenshots in `docs/screenshots/playground/`.
- The production main JavaScript chunk may grow by at most 30 kB gzip relative to
  Stage 2. Record the actual before/after sizes in the delivery report.

**Done when:** format, lint, unit tests, build and Playwright pass; all ten routes work
in both languages without browser errors; the preview images render; and the gzip
increase stays under the limit.

## Stage 4 — Resume PDF as a build artifact

Stage 2 ships printing, which is enough for a visitor. What it does not give is a
stable URL for a PDF.

- A build step that renders both languages to PDF (Playwright is already a dependency),
  so the file can never disagree with the page.
- Download buttons label the language and file size.

**Done when:** both PDFs build in CI, open correctly, and the Persian one renders RTL
with Vazirmatn embedded.

## Stage 5 — Analytics, deploy, custom domain

SEO basics landed in Stage 2. What is left is the hosting and measurement side.

- Per-language `hreflang` (needs per-language URLs; the site currently switches
  client-side at one URL, which is why this is not done yet).
- A generated OG image rather than the placeholder.
- Privacy-respecting analytics (no cookies, no PII), toggleable and documented.
- Pages deploy from `main` with the correct `base`.
- Custom domain: `public/CNAME`, DNS records documented in `GuideLine.md`, HTTPS
  verified. Remember to update `SITE_URL` in `src/seo/site.ts`,
  `scripts/generate-sitemap.mjs` and `public/robots.txt`.

**Done when:** the custom domain serves the site over HTTPS, both languages are indexed
correctly, and Lighthouse SEO ≥ 95.

---

## Not in scope (yet)

A blog, a CMS, a contact form backend, and i18n beyond EN / FA. Each would need a stage
of its own; none of them belong in Stage 1–5.
