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
  await page
    .locator('.motion-showcase')
    .getByRole('link', { name: 'Make your own motion' })
    .click();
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

test('automatic theme follows local hours and preserves an explicit override', async ({
  page,
}) => {
  await page.clock.install({ time: new Date(2026, 11, 1, 6, 59, 30) });
  await page.addInitScript(() => {
    localStorage.setItem('portfolew:theme', 'auto');
    localStorage.setItem('portfolew:language', 'en');
  });
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.clock.fastForward(60_000);
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.getByRole('combobox', { name: 'Change theme' }).selectOption('dark');
  await page.clock.fastForward(60_000);
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.getByRole('combobox', { name: 'Change theme' }).selectOption('auto');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.clock.setSystemTime(new Date(2026, 11, 1, 19, 1));
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('the motion gallery shows three titled, playable eight-second films', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await visit(page, '/');
  const gallery = page.locator('.motion-gallery');
  await gallery.scrollIntoViewIfNeeded();
  const studies = gallery.locator('.motion-study');
  await expect(studies).toHaveCount(3);
  await expect(gallery.locator('strong')).toHaveText([
    'Sketch to launch at dawn',
    'Dream to ship by night',
    'Think, design, ship',
  ]);
  for (const video of await gallery.locator('video').all()) {
    await expect
      .poll(() =>
        video.evaluate((el: HTMLVideoElement) => !el.paused && el.readyState >= 2),
      )
      .toBe(true);
    expect(await video.evaluate((el: HTMLVideoElement) => el.duration)).toBeCloseTo(8, 1);
  }
  const first = studies.first();
  await first.getByRole('button', { name: /^Pause preview/ }).click();
  await expect
    .poll(() => first.locator('video').evaluate((el: HTMLVideoElement) => el.paused))
    .toBe(true);
});
