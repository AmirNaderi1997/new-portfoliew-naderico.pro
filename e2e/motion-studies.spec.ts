import { expect, test } from '@playwright/test';
import { visit } from './helpers';

test('the only home sample is a real five-second playable film', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await visit(page, '/');
  const gallery = page.locator('.motion-showcase');
  await gallery.scrollIntoViewIfNeeded();
  const video = gallery.locator('video');
  await expect(video).toHaveCount(1);
  const control = gallery.getByRole('button');
  await expect
    .poll(() =>
      video.evaluate((el: HTMLVideoElement) => !el.paused && el.readyState >= 2),
    )
    .toBe(true);
  expect(await video.evaluate((el: HTMLVideoElement) => el.duration)).toBeCloseTo(5, 1);
  await control.click();
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.paused)).toBe(true);
});

test('reduced motion starts with static posters and allows explicit playback', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await visit(page, '/', { language: 'fa', theme: 'light' });
  const gallery = page.locator('.motion-showcase');
  await gallery.scrollIntoViewIfNeeded();
  await expect(gallery.getByRole('button', { name: /^پخش پیش‌نمایش/ })).toHaveCount(1);
  const videos = gallery.locator('video');
  expect(
    await videos.evaluateAll((els) => els.every((el) => (el as HTMLVideoElement).paused)),
  ).toBe(true);
  for (const image of await gallery.locator('img').all()) {
    await expect
      .poll(() => image.evaluate((el: HTMLImageElement) => el.naturalWidth))
      .toBeGreaterThan(0);
  }
  await gallery.getByRole('button').first().click();
  await expect
    .poll(() => videos.first().evaluate((el: HTMLVideoElement) => !el.paused))
    .toBe(true);
  await gallery.getByRole('button').first().click();
  await expect
    .poll(() => videos.first().evaluate((el: HTMLVideoElement) => el.paused))
    .toBe(true);
});

test('the active preview pauses outside the viewport and on a reduced-motion change', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await visit(page, '/');
  const study = page.locator('[data-study="data"]');
  await study.scrollIntoViewIfNeeded();
  const video = study.locator('video');
  await expect
    .poll(() => video.evaluate((el: HTMLVideoElement) => !el.paused))
    .toBe(true);
  await page.getByRole('heading', { level: 1 }).scrollIntoViewIfNeeded();
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.paused)).toBe(true);
  await study.scrollIntoViewIfNeeded();
  await expect
    .poll(() => video.evaluate((el: HTMLVideoElement) => !el.paused))
    .toBe(true);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.paused)).toBe(true);
});

test('the sample action opens the actual motion tool without submitting a job', async ({
  page,
}) => {
  const submissions: string[] = [];
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().includes('/motion'))
      submissions.push(request.url());
  });
  await visit(page, '/');
  await page.getByRole('link', { name: 'Make your own motion' }).click();
  await expect(
    page.getByRole('tab', { name: 'Motion video', exact: true }),
  ).toHaveAttribute('aria-selected', 'true');
  await expect(
    page.getByRole('textbox', { name: 'Describe the video you want' }),
  ).toBeVisible();
  expect(submissions).toEqual([]);
});

test('a failed media request keeps a useful retry control', async ({ page }) => {
  let requests = 0;
  await page.route('**/motion-studies/data.mp4', async (route) => {
    requests += 1;
    if (requests === 1) await route.abort();
    else await route.continue();
  });
  await visit(page, '/');
  const study = page.locator('[data-study="data"]');
  await study.scrollIntoViewIfNeeded();
  await expect(study.getByRole('status')).toContainText('The preview could not play');
  await study.getByRole('button', { name: /^Play preview/ }).click();
  await expect
    .poll(() =>
      study
        .locator('video')
        .evaluate((el: HTMLVideoElement) => !el.paused && el.readyState >= 2),
    )
    .toBe(true);
  await expect(study.getByRole('status')).toHaveCount(0);
});

test('automatic theme follows device appearance and preserves an explicit override', async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.addInitScript(() => {
    localStorage.setItem('portfolew:theme', 'auto');
    localStorage.setItem('portfolew:language', 'en');
  });
  await page.goto('/');
  const root = page.locator('html');
  const picker = page.getByRole('combobox', { name: 'Change theme' });
  await expect(page.locator('header .theme-picker time')).toHaveText(
    /^[0-9]{2}:[0-9]{2}$/,
  );
  await expect(root).toHaveAttribute('data-theme', 'dark');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(root).toHaveAttribute('data-theme', 'light');
  await picker.selectOption('dark');
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(root).toHaveAttribute('data-theme', 'dark');
  await picker.selectOption('auto');
  await expect(root).toHaveAttribute('data-theme', 'light');
  await page.emulateMedia({ colorScheme: 'dark' });
  await expect(root).toHaveAttribute('data-theme', 'dark');
});
