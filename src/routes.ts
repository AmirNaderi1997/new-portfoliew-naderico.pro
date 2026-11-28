/**
 * Route paths in one place, so navigation, the sitemap and the tests cannot disagree.
 *
 * Paths are relative to the router basename (Vite's BASE_URL), which is what makes the
 * same build work at the domain root and under /portfolew/ on GitHub Pages.
 */
export const ROUTES = {
  home: '/',
  projects: '/projects',
  project: (slug: string) => `/projects/${slug}`,
  skills: '/skills',
  resume: '/resume',
  playground: '/playground',
  playgroundProject: (slug: string) => `/playground/${slug}`,
} as const;

/** Static routes, for the sitemap and the smoke test. */
export const STATIC_ROUTES = [
  '/',
  '/projects',
  '/skills',
  '/resume',
  '/playground',
] as const;
