# GuideLine — how we plan, build, verify and release

## Planning

1. Write the outcome first, in one sentence, before any code.
2. Name the layers the change touches: content / i18n / UI / build / CI.
3. Write the acceptance evidence — the command or the file that proves it — before
   starting. If you cannot name the evidence, the task is not understood yet.
4. Prefer the smallest change that makes the evidence pass.

Stage-level planning lives in `RoadMap.md`. Task-level handoffs use the template in
`Prompts/README.md`.

## Independence

Portfolew is standalone; never depend on other local projects. No shared code, `.env`,
database, Docker network, volume or path from another checkout on this machine. Each
subproject (such as `proxy/`) carries its own config, data and containers.

## Content rules

- The resumes in `content/` are the **source of truth**. Never invent a project, a number,
  an employer, a date or a skill.
- `[placeholders]` in the resume stay as `[placeholders]` in the data. A placeholder is
  information we do not have; filling it in with a guess is a lie with good intentions.
- Every EN string has an FA counterpart. No half-translated entries.
- Content changes go in `src/content/*.ts`. If editing content requires touching a
  component, the content model is wrong — fix the model.

## Building

- TypeScript strict. No `any`, no non-null assertions to silence the compiler.
- Tailwind with **logical** utilities (`ms-*`, `me-*`, `ps-*`, `text-start`) so RTL
  mirrors for free. `ml-*` / `pl-*` / `text-left` are RTL bugs waiting to happen.
- Components read from the content layer; they do not hold copy.
- Commits are small and logical: one intention per commit, present tense, saying _why_
  when the _what_ is not obvious.

## Verifying

Run all three before every commit that touches code:

```bash
npm run lint      # ESLint, zero warnings tolerated
npm test          # Vitest, including the resume-coverage test
npm run build     # must produce dist/ without type errors
```

Then the manual pass that automation cannot do:

```bash
npm run dev
```

- Switch the language. `lang` and `dir` both change; the layout mirrors; the font changes.
- Reload. The choice persisted.
- Narrow the window to 320px. No horizontal scroll, in either direction.
- Tab through. Focus is visible, order is sensible, nothing is unreachable.

## Releasing

- `main` is always deployable. Work on branches, merge via PR.
- CI must be green before merge: lint, test, build.
- Pages deploys from `main` through `.github/workflows/deploy.yml`.
- Tag a release when a stage completes: `git tag -a stage-1 -m "Stage 1: foundation"`.
- After deploy, check the live site in both languages before calling it done.

### A note on the npm registry

`package-lock.json` was generated against the `registry.npmmirror.com` mirror, so every
`resolved` URL points there. That is deliberate local configuration and it is left alone.
Be aware of the consequence: GitHub Actions runners fetch from those same URLs, so a slow
or unreachable mirror shows up as a slow or failing `npm ci` in CI, not as a local
problem. If that happens, regenerate the lockfile against the default registry:

```bash
npm install --package-lock-only --registry=https://registry.npmjs.org
```

The integrity hashes are unchanged by this — only the download URLs move.

## Secrets

- Nothing secret goes in Git. Ever. Not in code, not in a config file, not in a commit
  message, not "temporarily".
- `.env.example` lists variable **names** with empty or obviously fake values, and a
  comment saying where the real value comes from.
- `.env` and `.env.local` are git-ignored.
- This is a static site: it has no server, so it has no runtime secrets. Anything in a
  `VITE_*` variable is **public** — it is compiled into the bundle and visible to every
  visitor. Never put a private key in one.
- Deploy credentials live in GitHub Actions' built-in `GITHUB_TOKEN` or repository
  secrets, never in the repo.
- If a secret is ever committed: rotate it first, then clean the history. In that order.

## Custom domain (Stage 4)

- `public/CNAME` holds the bare domain, one line, no scheme.
- DNS: four `A` records for the apex pointing at GitHub Pages' IPs, plus a `CNAME` for
  `www` pointing at `<user>.github.io`.
- Enable "Enforce HTTPS" in repository settings once the certificate is issued.
