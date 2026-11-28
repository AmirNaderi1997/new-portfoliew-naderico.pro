/**
 * Writes public/sitemap.xml from the routes and the project slugs.
 *
 * Slugs are read out of src/content/projects.ts by pattern rather than by importing it,
 * because this runs in plain Node with no TypeScript loader. That trade-off is covered
 * by src/seo/__tests__/sitemap.test.ts, which fails if the file on disk and the content
 * model disagree — so a forgotten `npm run sitemap` is a red build, not a silent gap.
 *
 * Run: npm run sitemap
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SITE_URL = 'https://naderico.pro';
const STATIC_ROUTES = ['/', '/projects', '/skills', '/resume', '/playground'];

const projectsSource = readFileSync(resolve(root, 'src/content/projects.ts'), 'utf8');
const [resumeSource, playgroundSource = ''] = projectsSource.split(
  'export const playgroundProjects',
);
const slugs = [...resumeSource.matchAll(/^\s{4}slug: '([a-z0-9-]+)',$/gm)].map(
  (m) => m[1],
);
const playgroundSlugs = [
  ...playgroundSource.matchAll(/^\s{4}slug: '([a-z0-9-]+)',$/gm),
].map((m) => m[1]);

if (slugs.length === 0) {
  throw new Error('No project slugs found in src/content/projects.ts');
}

const today = new Date().toISOString().slice(0, 10);
const url = (path) => `${SITE_URL}${path === '/' ? '/' : path}`;

const entries = [
  ...STATIC_ROUTES.map((path) => ({
    loc: url(path),
    priority: path === '/' ? '1.0' : '0.8',
  })),
  ...slugs.map((slug) => ({ loc: url(`/projects/${slug}`), priority: '0.6' })),
  ...playgroundSlugs.map((slug) => ({
    loc: url(`/playground/${slug}`),
    priority: '0.6',
  })),
];

const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${entries
  .map(
    (entry) => `  <url>
    <loc>${entry.loc}</loc>
    <lastmod>${today}</lastmod>
    <priority>${entry.priority}</priority>
  </url>`,
  )
  .join('\n')}
</urlset>
`;

writeFileSync(resolve(root, 'public/sitemap.xml'), xml);
console.log(
  `sitemap.xml: ${entries.length} URLs (${slugs.length} projects, ${playgroundSlugs.length} playground)`,
);
