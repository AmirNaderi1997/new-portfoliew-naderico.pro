# Prompts — task handoff template

A handoff is a task written so that someone (or some agent) with no memory of the
conversation can do it correctly and prove that they did. Copy the template, fill every
field, delete nothing.

The fields are not decoration. **Outcome** stops scope drift, **affected layers** stops
surprise edits, **acceptance evidence** stops "it works on my machine", **constraints**
carries the things that are obvious to you and invisible to everyone else, and **report**
is how the work comes back reviewable.

---

## Template

```markdown
# Task: <short imperative title>

## Outcome

One or two sentences describing the state of the world when this is done. Written as an
observable result, not an activity. Not "work on the projects page" but "every project in
projects.ts has a detail page reachable in both languages".

## Affected layers

Tick the ones in scope. Anything unticked is out of bounds for this task.

- [ ] content — `content/*.md`, `src/content/*.ts`
- [ ] i18n — language switch, `lang`/`dir`, fonts, translations
- [ ] UI — components, routes, styling
- [ ] build — Vite config, Tailwind config, scripts
- [ ] CI/CD — `.github/workflows/*`
- [ ] docs — `README.md`, planning docs

## Acceptance evidence

Commands with the result expected, and manual checks with what to look for. Someone else
must be able to run these and reach the same verdict.

- `npm run lint` — exits 0
- `npm test` — exits 0, including the resume-coverage test
- `npm run build` — produces `dist/` with no type errors
- Manual: <what to open, what to do, what should happen>

## Constraints

- The resumes in `content/` are the source of truth. Do not invent projects, numbers,
  employers or skills. Keep `[placeholders]` verbatim.
- Every EN string needs an FA counterpart.
- Use logical CSS utilities (`ms-*`, `me-*`, `text-start`) — never `ml-*` / `text-left`.
- No secrets in Git. `VITE_*` variables are public.
- Small, logical commits. Do not reformat files you did not otherwise change.
- <anything specific to this task>

## Report

Come back with:

1. What changed, by file, and why.
2. The commands you ran and their actual output — not a claim that they passed.
3. Anything you could not do, and what blocked it.
4. Decisions you made that the task did not specify, so they can be reviewed.
```

---

## Why "report" matters

A task that comes back as "done" is not reviewable. A task that comes back with the
commands, their real output, the decisions taken and the things left undone can be
checked in a minute. The fourth item matters most: undocumented decisions are the ones
that surprise you later.
