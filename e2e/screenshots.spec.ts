import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';

import { visit, type Language, type Theme } from './helpers';
import { playgroundProjects } from '../src/content/projects';

/** Exhaustive review artifacts are ignored; selected reviewed captures are committed. */
const OUT = resolve(import.meta.dirname, '../docs/screenshots/ui-rebuild/matrix');
const VIEWPORTS = {
  desktop: { width: 1440, height: 1000 },
  mobile: { width: 360, height: 800 },
} as const;
const PAGES = {
  home: '/',
  projects: '/projects',
  'project-detail': '/projects/ai-render',
  resume: '/resume',
  skills: '/skills',
  playground: '/playground',
  'not-found': '/missing-page',
  ...Object.fromEntries(
    playgroundProjects.map((project) => [project.slug, `/playground/${project.slug}`]),
  ),
};

test.beforeAll(() => mkdirSync(OUT, { recursive: true }));

for (const language of ['en', 'fa'] as Language[]) {
  for (const theme of ['light', 'dark'] as Theme[]) {
    for (const [size, viewport] of Object.entries(VIEWPORTS)) {
      for (const [name, path] of Object.entries(PAGES)) {
        test(`${name} ${language} ${theme} ${size}`, async ({ page }) => {
          await page.setViewportSize(viewport);
          await page.emulateMedia({ reducedMotion: 'reduce' });
          await visit(page, path, { language, theme });
          await expect(page.locator('html')).toHaveAttribute('lang', language);
          await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
          await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1);
          await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
          const overflow = await page.evaluate(
            () =>
              document.documentElement.scrollWidth - document.documentElement.clientWidth,
          );
          expect(overflow, `${path} ${language} ${theme}`).toBeLessThanOrEqual(1);
          await page.screenshot({
            path: resolve(OUT, `${name}-${language}-${theme}-${size}.png`),
            fullPage: true,
          });
        });
      }
    }
  }
}

test('open graph image', async ({ page }) => {
  await page.setViewportSize({ width: 1200, height: 630 });
  await visit(page, '/');
  await page.locator('main').screenshot({ path: resolve(OUT, 'open-graph-preview.png') });
});
