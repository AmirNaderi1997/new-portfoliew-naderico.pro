> Production refresh: developed and verified on the live VPS, then synchronized to this repository.
> See [production setup and verification](docs/production-refresh-2026-11-28.md).
> Live site: [naderico.pro](https://naderico.pro).

# Portfolew

The personal portfolio site of **Amirhossein Naderi** — Python Backend & AI Engineer.

Bilingual English / Persian, statically built, deployed at https://naderico.pro. Persian is a
first-class direction here, not a translation bolted on: the whole layout mirrors, and the
typeface changes with the language.

- **Stack:** React 19 · React Router · Vite · TypeScript · Tailwind CSS v4
- **Tests:** Vitest + Testing Library (jsdom) and Playwright (real browser)
- **Fonts:** Inter (English), Vazirmatn (Persian)
- **Theme:** dark-first, with a light mode toggle
- **Deploy:** Nginx on the VPS; the GitHub Pages workflow remains available

The site is driven entirely by typed content derived from the resumes in `content/`.
A test fails if the resumes and the site ever disagree.

---

## Running it

```bash
npm install
npm run dev        # http://localhost:5173
```

Other scripts:

| Command                | What it does                                       |
| ---------------------- | -------------------------------------------------- |
| `npm run dev`          | Dev server with hot reload                         |
| `npm run build`        | Typecheck, then build the static site into `dist/` |
| `npm run preview`      | Serve the built `dist/` locally                    |
| `npm run lint`         | ESLint, zero warnings tolerated                    |
| `npm test`             | Run the test suite once                            |
| `npm run test:watch`   | Run the tests in watch mode                        |
| `npm run format`       | Format with Prettier                               |
| `npm run format:check` | Check formatting without writing (used by CI)      |
| `npm run test:e2e`     | Playwright smoke test against the built site       |
| `npm run screenshots`  | Rewrite `docs/screenshots/` from the built site    |
| `npm run sitemap`      | Regenerate `public/sitemap.xml` (runs in `build`)  |

Before committing, run what CI runs:

```bash
npm run format:check && npm run lint && npm test && npm run build
npm run test:e2e     # needs a build first; installs nothing, so run `npx playwright install chromium` once
```

The lockfile is resolved against `registry.npmjs.org`. If your npm defaults to a mirror
(`npm config get registry`), pass `--registry=https://registry.npmjs.org` when installing
so the lockfile stays reproducible for CI.

---

## Editing content

**The resumes in `content/` are the source of truth.** Nothing on the site is invented:
no project, number, employer or skill appears unless the resume says it.

The flow for any content change is always the same:

1. Edit `content/resume-en.md` **and** `content/resume-fa.md`.
2. Mirror the change in the matching file under `src/content/`.
3. Run `npm test`.

Step 3 is what makes step 2 safe. `src/content/__tests__/content-coverage.test.ts` reads
`content/resume-en.md` at test time and fails — naming the item — if the resume lists a
project or capability the typed data does not, or the other way round. Adding a project to
the resume and forgetting the data is a failing test, not a silently missing card.

### Where each thing lives

| File                        | Holds                                                   |
| --------------------------- | ------------------------------------------------------- |
| `src/content/profile.ts`    | Name, title, summary, pitch, location, contacts         |
| `src/content/skills.ts`     | The resume's skills table: 15 groups, EN + FA labels    |
| `src/content/projects.ts`   | Every project: slug, category, descriptions, tech       |
| `src/content/experience.ts` | Employment history                                      |
| `src/content/education.ts`  | Education                                               |
| `src/content/types.ts`      | The types all of the above must satisfy                 |
| `src/i18n/ui.ts`            | Interface labels and per-page SEO copy, not resume copy |
| `src/theme/`                | Dark/light theme state and persistence                  |
| `src/seo/`                  | Per-page meta tags and the canonical site URL           |
| `src/pages/`                | One component per route                                 |

### Two rules the types enforce

Every piece of copy is a `Localized<T>` — `{ en, fa }`. A half-translated entry is a
compile error, not something that reaches the page.

`[placeholders]` stay verbatim. A placeholder means _we do not have this information_;
filling it in with a plausible guess would be the one unforgivable error in a portfolio.
The resume brackets a few values it wants confirmed — the start year in Experience, the
education dates — and those brackets are shown on the page as written.

The phone number the resume brackets is deliberately **not** published: a portfolio is
crawled and scraped, and the brief never asked for it on the page. A test enforces that.
Add it to `profile.contacts` if you want it there.

### Adding a project

Add it to both resumes — either as a `### Heading` under "Selected Projects" or as a
`- **name**: …` bullet under "All other projects" — then add an entry to
`src/content/projects.ts` whose `resumeName` **exactly** matches what the English resume
calls it:

```ts
{
  slug: 'my-project',               // URL-safe, stable forever: the detail route
  resumeName: 'my-project',         // the resume heading or bold bullet label, verbatim
  name: { en: '...', fa: '...' },   // short display name
  category: 'backend',              // flagship | backend | infrastructure
                                    // | ai-apps | web | blockchain | in-progress
  summary: { en: '...', fa: '...' },      // one line, for cards
  description: { en: '...', fa: '...' },  // full prose, for the detail page
  bullets: { en: [...], fa: [...] },      // optional, for the detail page
  tech: ['FastAPI', 'PostgreSQL'],
  repoUrl: 'https://github.com/...', // only if genuinely public
  private: true,                     // closed source: the UI says so, no dead link
  featured: true,                    // surfaced on the home page
  fork: true,                        // someone else's project, studied — never claimed
}
```

Then run `npm run sitemap` so the new detail page is indexable. A test fails if you
forget.

### Adding a skill

Skills come from the resume's Technical Skills table, and `src/content/skills.ts` was
generated from it. Add the tool to the right table row in both resumes, then add it to the
matching group in `skills.ts` with `name` copied from the English cell character for
character. Tokens are split on commas and semicolons **outside** parentheses, so
`RAG (chunking, embeddings, retrieval)` counts as one skill.

---

## Project layout

```
content/            The resumes — the source of truth
src/content/        Typed content derived from them, plus the coverage test
src/i18n/           Language switch, direction, fonts, interface strings
src/theme/          Dark/light theme state
src/seo/            Per-page meta tags, canonical URL, sitemap test
src/pages/          One component per route
src/components/     Presentation only; holds no copy
e2e/                Playwright: smoke test and the screenshot generator
docs/screenshots/   Generated — EN and FA, desktop and mobile
scripts/            generate-sitemap.mjs
.github/workflows/  ci.yml (lint, test, build, browser smoke) and deploy.yml (Pages)
SKILLS.md           Capabilities this site needs, with acceptance evidence
RoadMap.md          The stages and what "done" means for each
GuideLine.md        How we plan, build, verify and release
Prompts/README.md   Task handoff template
```

## Deployment

The Playground now includes a Media Downloader and a general bilingual AI Chatbot.
The downloader uses the existing `/api/dl/` FastAPI routes and a private Xray sidecar
for YouTube/Instagram egress. The chatbot uses `/api/chat` with Sarovi streaming and
portfolio retrieval only when a question concerns Amirhossein's work. The current
deployment steps and Nginx switch are in [proxy/README.md](proxy/README.md).

The live site is served from `/var/www/portfolew` by Nginx on the VPS. Nginx serves clean
React Router URLs through `index.html`, redirects HTTP to HTTPS, and forwards `/api/` to
the Compose-managed `art-proxy` container on loopback port `8788`. The Compose project
lives at `/opt/portfolew-playground/proxy`; its private mode-`0600` `.env` and persistent
`art_proxy_data` volume stay on the VPS. Certbot manages the TLS certificate.

To publish a new frontend build from the working tree:

```bash
VITE_PLAYGROUND_API_URL=/api VITE_ART_API_URL=/api npm run build
rsync -az --delete --no-owner --no-group dist/ root@188.121.111.13:/var/www/portfolew/
```

Deploy only from a clean checkout pinned to the intended `main` commit. Before changing
production, back up the current proxy files, mode-`0600` `.env`, frontend, and Nginx
configuration, and tag the current `art-proxy` image for rollback. Then use
`proxy/deploy/update-vps.sh` to update and rebuild `art-proxy`. Keep the VPS `.env`,
`art_proxy_data` volume, TLS files, and rollback artifacts intact. Verify the exact
container code/configuration, local and public health endpoints, recent logs, and the
public Playground route without starting a paid generation.

`.github/workflows/deploy.yml` still publishes a separate GitHub Pages build on pushes to
`main`. It does not update the VPS.

## Secrets

The frontend has no secrets. Anything prefixed `VITE_` is compiled into the public bundle
and visible to every visitor. The proxy holds its Sarovi key only in the server-side
environment file; never put it in Git or a `VITE_` variable. See `proxy/README.md`.

## Current status

**Stage 2 — pages, design and the full resume.** All 26 projects and all 15 skill groups
from the resume are mapped, with a detail page per project, a filterable projects index, a
skills page, and a printable resume page rendered from the markdown itself. Dark-first
design with a light toggle, verified in a real browser in both languages at 1280px and
360px — see `docs/screenshots/`.

Next: the Playground (`RoadMap.md`, Stage 3). The nav slot is already in place.
