# SKILLS — capabilities Portfolew must have

Each capability lists what it means here and the **acceptance evidence** that proves it
works. "Evidence" means a command someone else can run, or a file they can open — never
"it looked right on my machine".

---

## 1. Internationalisation and RTL

The site is bilingual English / Persian. Persian is not a translation layer bolted on; it
is a first-class direction with its own typography.

- One content model, two languages. Every piece of copy exists as `{ en, fa }`.
- `<html lang>` is `en` or `fa`; `<html dir>` is `ltr` or `rtl`. Both flip together.
- Language choice persists across reloads (`localStorage`), and the first visit is
  decided by `navigator.language`.
- Layout is written with logical CSS properties (`ms-*`, `me-*`, `text-start`) so that
  mirroring is automatic rather than hand-maintained.
- Fonts: **Vazirmatn** for Persian, **Inter** for English, switched with the language.

**Acceptance evidence**

- `npm test` — the i18n test asserts every EN entry in every content file has an FA
  counterpart, and that no FA string is empty or a copy of the EN one where it must not be.
- `npm run dev`, switch the language: `document.documentElement.lang` / `.dir` change,
  the page reflows mirrored, the Persian font loads.
- Reload after switching: the chosen language is still active.

## 2. Content model

The resumes are the single source of truth. Code never invents a project, number,
employer or skill.

- `src/content/profile.ts` — name, title, summary, contacts.
- `src/content/skills.ts` — every skill from the resume, grouped by area, EN + FA labels.
- `src/content/projects.ts` — every project: slug, name, category, short + full
  description (EN + FA), tech tags, repo URL when public, `private` and `featured` flags.
- `src/content/experience.ts`, `src/content/education.ts` — `[placeholders]` preserved
  verbatim from the resume rather than guessed at.
- Types live in `src/content/types.ts`; adding a project without the required fields is a
  TypeScript error, not a runtime surprise.

**Acceptance evidence**

- `npm test` — `src/content/__tests__/content-coverage.test.ts` reads
  `content/resume-en.md` at test time and fails if any project heading or skill token in
  the resume is absent from the typed data. The resume cannot drift away from the site
  silently.
- `npx tsc --noEmit` — no `any`, no missing fields.

## 3. UI

Stage 1 proves the content model renders. Stage 2 makes it beautiful.

- A minimal home page: name, title, summary, skill groups, projects grid.
- Language switch in the header.
- Responsive from 320px up; no horizontal scroll in either direction.
- Accessible: real landmarks, one `h1`, visible focus rings, buttons that are buttons.

**Acceptance evidence**

- `npm run dev` renders every section from the data in both languages.
- `npm run build && npm run preview` — the static bundle behaves the same as dev.
- Keyboard-only pass: Tab reaches the language switch and every project link.

## 4. SEO (Stage 4, specified now)

- Per-language `<title>` and `<meta name="description">`.
- `hreflang` alternates for `en` and `fa`.
- Open Graph and Twitter card tags with a generated preview image.
- `JSON-LD` `Person` schema built from `profile.ts` — not hand-written duplicate copy.
- `sitemap.xml` and `robots.txt` emitted by the build.

**Acceptance evidence**

- `curl` the built `index.html`: the tags are present in the served HTML.
- Lighthouse SEO ≥ 95 on the built output.

## 5. Build and deploy

- Vite static build; no server, no runtime secrets.
- GitHub Actions: install → lint → test → build on every push and PR.
- A separate Pages deploy workflow on `main` only.
- A custom domain later, via `public/CNAME`.

**Acceptance evidence**

- `npm run lint && npm test && npm run build` all exit 0 locally.
- The CI run is green on the first PR.
- `dist/` opens correctly when served from a subpath (the Pages base URL case).

## 6. Hygiene

- No secrets in Git. `.env.example` documents names only, never values.
- Small, logical commits with messages that say why.
- `README.md` explains what Portfolew is, how to run it, and how to edit content without
  touching components.

**Acceptance evidence**

- `git log --oneline` reads as a sequence of intentions.
- `git grep -iE "api[_-]?key|secret|token"` returns only variable names and docs.
