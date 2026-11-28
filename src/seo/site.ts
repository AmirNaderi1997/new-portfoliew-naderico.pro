/**
 * Canonical location of the deployed site.
 *
 * Used for canonical links, Open Graph URLs and the sitemap. GitHub Pages serves a
 * project site from https://<user>.github.io/<repo>/; change this (and public/sitemap.xml)
 * when a custom domain is set up in Stage 4.
 */
export const SITE_URL = 'https://naderico.pro';

export const SITE_NAME = 'Amirhossein Naderi';

/** Absolute URL for a router path, for canonical and og:url. */
export const absoluteUrl = (path: string): string => {
  const trimmed = path.replace(/^\/+/, '');
  return trimmed ? `${SITE_URL}/${trimmed}` : `${SITE_URL}/`;
};
