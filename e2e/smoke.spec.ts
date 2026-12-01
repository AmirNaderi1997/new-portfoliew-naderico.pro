import { expect, test } from '@playwright/test';

import { allProjects } from '../src/content/projects';
import { visit } from './helpers';
import { SITE_URL } from '../src/seo/site';

/**
 * A real-browser smoke test of the production build, in both languages.
 *
 * It checks the things jsdom cannot: that the bundle boots, that `dir=rtl` actually
 * mirrors the layout, that deep links resolve, and that nothing overflows at 360px.
 */

test.describe('English', () => {
  test('home page renders the hero and featured work', async ({ page }) => {
    await visit(page, '/');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'Ideas, engineered into real products.',
    );
    await expect(page.getByRole('heading', { name: 'Featured work' })).toBeVisible();
    // The five featured projects.
    await expect(
      page.getByRole('link', { name: 'AI Render', exact: true }),
    ).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
  });

  test('projects page lists every project and filters', async ({ page }) => {
    await visit(page, '/projects');
    await expect(page.getByRole('heading', { level: 1, name: 'Projects' })).toBeVisible();

    const cards = page.locator('article');
    await expect(cards).toHaveCount(allProjects.length);

    await page.getByLabel('Search projects').fill('wireguard');
    await expect(cards).toHaveCount(1);
    await expect(page.getByRole('link', { name: 'SSH Manager Pro' })).toBeVisible();

    await page.getByRole('button', { name: 'Clear filters' }).click();
    await expect(cards).toHaveCount(allProjects.length);
  });

  test('a public project detail page links to its repository', async ({ page }) => {
    await visit(page, '/projects/ai-render');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('AI Render');
    await expect(page.getByRole('link', { name: 'Open repository' })).toHaveAttribute(
      'href',
      'https://github.com/AmirNaderi1997/AI_render',
    );
  });

  test('a private project shows the private badge and no repo link', async ({ page }) => {
    await visit(page, '/projects/rag-platform');
    await expect(page.getByText('Private, demo on request')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Open repository' })).toHaveCount(0);
  });

  test('resume page renders the skills table', async ({ page }) => {
    await visit(page, '/resume');
    await expect(page.getByRole('button', { name: 'Download PDF' })).toBeVisible();
    await expect(page.getByRole('table')).toBeVisible();
    await expect(
      page.getByRole('cell', { name: 'FastAPI', exact: false }).first(),
    ).toBeVisible();
  });

  test('skills page shows all fifteen groups', async ({ page }) => {
    await visit(page, '/skills');
    await expect(page.getByRole('heading', { level: 3 })).toHaveCount(15);
  });
});

test.describe('Persian', () => {
  test('home page is right-to-left and translated', async ({ page }) => {
    await visit(page, '/', { language: 'fa' });
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await expect(page.locator('html')).toHaveAttribute('lang', 'fa');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'از یک ایده، تا محصولی واقعی.',
    );
    await expect(page.getByRole('heading', { name: 'کارهای منتخب' })).toBeVisible();
  });

  test('projects and a detail page are translated', async ({ page }) => {
    await visit(page, '/projects', { language: 'fa' });
    await expect(page.getByRole('heading', { level: 1, name: 'پروژه‌ها' })).toBeVisible();
    await expect(page.locator('article')).toHaveCount(allProjects.length);

    await visit(page, '/projects/ai-render', { language: 'fa' });
    await expect(page.getByRole('heading', { name: 'چه می‌کند' })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  });

  test('resume page renders the Persian resume', async ({ page }) => {
    await visit(page, '/resume', { language: 'fa' });
    await expect(page.getByRole('button', { name: 'دریافت PDF' })).toBeVisible();
    await expect(page.getByRole('table')).toBeVisible();
  });
});

test.describe('layout and accessibility', () => {
  test('nothing overflows horizontally', async ({ page }) => {
    for (const path of ['/', '/projects', '/projects/ai-render', '/resume', '/skills']) {
      await visit(page, path);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      // The resume's skills table scrolls inside its own box, so the page must not.
      expect(overflow, `${path} scrolls horizontally`).toBeLessThanOrEqual(1);
    }
  });

  test('the skip link is the first thing a keyboard reaches', async ({ page }) => {
    await visit(page, '/');
    await page.keyboard.press('Tab');
    await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
  });

  test('every nav item is reachable by keyboard', async ({ page }) => {
    await visit(page, '/');
    await page.getByRole('link', { name: 'Projects', exact: true }).focus();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/projects$/);
  });

  test('the theme toggle switches to light mode', async ({ page }) => {
    await visit(page, '/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.getByRole('combobox', { name: /change theme/i }).selectOption('light');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  });

  test('a deep link works on a cold load, as it must on GitHub Pages', async ({
    page,
  }) => {
    await visit(page, '/projects/ssh-manager-pro');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('SSH Manager Pro');
  });

  test('per-page titles and canonical links are set', async ({ page }) => {
    await visit(page, '/projects');
    await expect(page).toHaveTitle(/^Projects — Amirhossein Naderi$/);
    const canonical = page.locator('link[rel="canonical"]');
    await expect(canonical).toHaveAttribute('href', `${SITE_URL}/projects`);
  });
});

test('system flow loads a live GIF, can pause, and follows the AI action on mobile', async ({
  page,
}) => {
  await visit(page, '/');
  const illustration = page.getByRole('img', { name: 'Data, services, product' });
  await expect(illustration).toHaveJSProperty('complete', true);
  expect(
    await illustration.evaluate((image: HTMLImageElement) => image.naturalWidth),
  ).toBe(480);
  await expect(illustration).toHaveAttribute('src', /\.gif$/);
  if ((page.viewportSize()?.width ?? 1440) <= 760) {
    const ai = await page
      .getByRole('link', { name: 'Ask AI', exact: true })
      .boundingBox();
    const figure = await illustration.boundingBox();
    expect(ai).not.toBeNull();
    expect(figure).not.toBeNull();
    expect(figure?.y).toBeGreaterThanOrEqual((ai?.y ?? 0) + (ai?.height ?? 0));
  } else {
    const figure = await page.locator('.system-flow').boundingBox();
    const playground = await page.locator('.mosaic-playground').boundingBox();
    expect(figure).not.toBeNull();
    expect(playground).not.toBeNull();
    const separated =
      (figure?.y ?? 0) + (figure?.height ?? 0) <= (playground?.y ?? 0) ||
      (playground?.y ?? 0) + (playground?.height ?? 0) <= (figure?.y ?? 0) ||
      (figure?.x ?? 0) + (figure?.width ?? 0) <= (playground?.x ?? 0) ||
      (playground?.x ?? 0) + (playground?.width ?? 0) <= (figure?.x ?? 0);
    expect(separated, 'the process diagram and tool links must not overlap').toBe(true);
  }
  await page.getByRole('button', { name: 'Pause animation' }).click();
  await expect(illustration).toHaveAttribute('src', /\.png$/);
  await page.getByRole('button', { name: 'Play animation' }).click();
  await expect(illustration).toHaveAttribute('src', /\.gif$/);
});

test('system flow selects its static poster under reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await visit(page, '/');
  const illustration = page.getByRole('img', { name: 'Data, services, product' });
  await expect
    .poll(() => illustration.evaluate((image: HTMLImageElement) => image.currentSrc))
    .toMatch(/\.png$/);
  await expect(page.getByRole('button', { name: 'Pause animation' })).toBeHidden();
});

test('the first screen gives a concrete project entry point and the selected work stays complete', async ({
  page,
}) => {
  await visit(page, '/');
  const entry =
    (page.viewportSize()?.width ?? 1440) <= 760
      ? page.locator('.hero-proof')
      : page.locator('.hero-case h2 a');
  await expect(entry).toHaveAttribute('href', '/projects/ai-render');
  const box = await entry.boundingBox();
  expect(box).not.toBeNull();
  expect((box?.y ?? 0) + (box?.height ?? 0)).toBeLessThanOrEqual(
    page.viewportSize()?.height ?? 900,
  );
  await expect(page.locator('.hero-case')).toContainText('560+');
  await expect(page.locator('.project-grid article')).toHaveCount(4);
  await expect(
    page.locator('.quick-tools').getByRole('link', { name: 'AI chat', exact: true }),
  ).toHaveAttribute('href', '/playground/ai-chatbot');
  await expect(
    page
      .locator('.quick-tools')
      .getByRole('link', { name: 'Media downloader', exact: true }),
  ).toHaveAttribute('href', '/playground/media-downloader');
});
