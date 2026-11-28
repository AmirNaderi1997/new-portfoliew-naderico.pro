import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

import { test } from '@playwright/test';

import { visit } from './helpers';
import type { Language } from './helpers';

/**
 * Writes the documentation screenshots into docs/screenshots/.
 *
 * Run with: npm run screenshots
 *
 * Every page is captured in both languages at both widths, so an RTL regression is
 * visible in a diff rather than something someone has to notice by eye.
 */
const OUT = resolve(import.meta.dirname, '../docs/screenshots');
const PLAYGROUND_OUT = resolve(OUT, 'playground');
const PLAYGROUND_SLUGS = [
  'vazhle',
  'terminal',
  'github-stats',
  'object-detector',
  'audio-visualizer',
  'generative-art',
  'tech-globe',
  'neon-snake',
  'typing-race',
  'crypto-ticker',
];

const VIEWPORTS = {
  desktop: { width: 1280, height: 900 },
  mobile: { width: 360, height: 760 },
} as const;

const PAGES = {
  home: '/',
  projects: '/projects',
  'project-detail': '/projects/ai-render',
  resume: '/resume',
  skills: '/skills',
} as const;

test.beforeAll(() => {
  mkdirSync(OUT, { recursive: true });
  mkdirSync(PLAYGROUND_OUT, { recursive: true });
});

for (const slug of PLAYGROUND_SLUGS) {
  for (const [size, viewport] of Object.entries(VIEWPORTS)) {
    test(`playground ${slug} ${size}`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await visit(page, `/playground/${slug}`);
      await page.waitForTimeout(500);
      await page.screenshot({
        path: resolve(PLAYGROUND_OUT, `${slug}-${size}.png`),
        fullPage: true,
      });
    });
  }
}

for (const language of ['en', 'fa'] as Language[]) {
  for (const [size, viewport] of Object.entries(VIEWPORTS)) {
    test(`playground index ${language} ${size}`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await visit(page, '/playground', { language });
      await page.screenshot({
        path: resolve(PLAYGROUND_OUT, `index-${language}-${size}.png`),
        fullPage: true,
      });
    });
  }
}

for (const language of ['en', 'fa'] as Language[]) {
  for (const [size, viewport] of Object.entries(VIEWPORTS)) {
    for (const [name, path] of Object.entries(PAGES)) {
      test(`${language} ${name} ${size}`, async ({ page }) => {
        await page.setViewportSize(viewport);
        await visit(page, path, { language });
        await page.screenshot({
          path: resolve(OUT, `${language}-${name}-${size}.png`),
          fullPage: true,
        });
      });
    }
  }
}

test('en home desktop light', async ({ page }) => {
  await page.setViewportSize(VIEWPORTS.desktop);
  await visit(page, '/', { theme: 'light' });
  await page.screenshot({
    path: resolve(OUT, 'en-home-desktop-light.png'),
    fullPage: true,
  });
});

test('fa home desktop light', async ({ page }) => {
  await page.setViewportSize(VIEWPORTS.desktop);
  await visit(page, '/', { language: 'fa', theme: 'light' });
  await page.screenshot({
    path: resolve(OUT, 'fa-home-desktop-light.png'),
    fullPage: true,
  });
});

/**
 * The Open Graph card referenced by index.html.
 *
 * Generated rather than hand-drawn so it stays in step with the name and title, and
 * written to public/ because it has to be served at a stable URL for crawlers. 1200×630
 * is the size Twitter, Slack and LinkedIn all expect.
 */
test('open graph image', async ({ page }) => {
  await page.setViewportSize({ width: 1200, height: 630 });
  await page.goto('/');
  await page.evaluate(() => document.fonts.ready);
  await page.setContent(
    `<!doctype html>
    <html lang="en">
      <head>
        <meta charset="utf-8" />
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet" />
        <style>
          body {
            margin: 0;
            width: 1200px;
            height: 630px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            padding: 0 88px;
            box-sizing: border-box;
            font-family: Inter, system-ui, sans-serif;
            color: #e8ecf5;
            background: #080a0f;
            background-image: radial-gradient(60rem 30rem at 50% -8rem, rgb(116 164 255 / 16%), transparent 70%);
          }
          .title { font-size: 40px; font-weight: 600; color: #74a4ff; letter-spacing: -0.01em; }
          .name { font-size: 86px; font-weight: 700; letter-spacing: -0.03em; margin: 18px 0 0; }
          .pitch { font-size: 30px; line-height: 1.45; color: #9ca7bb; margin: 28px 0 0; max-width: 940px; }
          .meta { font-size: 24px; color: #6b7689; margin-top: 44px; }
        </style>
      </head>
      <body>
        <p class="title">Python Backend &amp; AI Engineer</p>
        <h1 class="name">Amirhossein Naderi</h1>
        <p class="pitch">FastAPI · LLM applications · Linux infrastructure</p>
        <p class="meta">github.com/AmirNaderi1997</p>
      </body>
    </html>`,
  );
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: resolve(import.meta.dirname, '../public/og.png') });
});
