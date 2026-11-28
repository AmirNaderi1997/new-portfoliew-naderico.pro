import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { projects, playgroundProjects } from '../../content/projects';
import { STATIC_ROUTES } from '../../routes';
import { absoluteUrl, SITE_URL } from '../site';

/**
 * public/sitemap.xml is written by scripts/generate-sitemap.mjs. These tests are what
 * make that safe: if a project is added and the sitemap is not regenerated, the build
 * fails here rather than shipping a site search engines cannot fully see.
 */
const here = dirname(fileURLToPath(import.meta.url));
const sitemap = readFileSync(resolve(here, '../../..', 'public/sitemap.xml'), 'utf8');

describe('sitemap', () => {
  it('lists every static route', () => {
    for (const route of STATIC_ROUTES) {
      const loc = absoluteUrl(route === '/' ? '' : route);
      expect(sitemap, `sitemap.xml is missing ${loc}`).toContain(`<loc>${loc}</loc>`);
    }
  });

  it('lists every project detail page', () => {
    for (const project of projects) {
      const loc = `${SITE_URL}/projects/${project.slug}`;
      expect(sitemap, `sitemap.xml is missing ${loc} — run "npm run sitemap"`).toContain(
        `<loc>${loc}</loc>`,
      );
    }
  });

  it('lists every playground route', () => {
    for (const project of playgroundProjects) {
      expect(sitemap).toContain(`<loc>${SITE_URL}/playground/${project.slug}</loc>`);
    }
  });

  it('lists nothing that is not a route', () => {
    const locs = [...sitemap.matchAll(/<loc>(.+?)<\/loc>/g)].map((match) => match[1]!);
    expect(locs).toHaveLength(
      STATIC_ROUTES.length + projects.length + playgroundProjects.length,
    );
    expect(new Set(locs).size).toBe(locs.length);
  });

  it('is well-formed enough to parse', () => {
    expect(sitemap.startsWith('<?xml')).toBe(true);
    expect(sitemap).toContain('http://www.sitemaps.org/schemas/sitemap/0.9');
  });
});
