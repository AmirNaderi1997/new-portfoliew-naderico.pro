import { expect, test } from '@playwright/test';

import { visit } from './helpers';

test('media downloader previews and completes a mocked job', async ({ page }) => {
  await page.route('**/api/dl/info', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        source: 'youtube',
        title: 'Test video',
        author: 'Creator',
        duration_s: 10,
        thumbnail: '',
        formats: [{ kind: 'video', quality: '720', label: 'MP4 720p' }],
      }),
    }),
  );
  await page.route('**/api/dl/jobs', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'job-1',
        title: 'Test video',
        status: 'queued',
        progress: 0,
      }),
    }),
  );
  await page.route('**/api/dl/jobs/job-1/events', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'text/event-stream',
      headers: { 'Access-Control-Allow-Origin': '*' },
      body: 'data: {"status":"done","progress":1,"file_size":1024}\n\n',
    }),
  );
  await visit(page, '/playground/media-downloader');
  await page
    .getByRole('textbox', { name: /paste a public/i })
    .fill('https://youtu.be/dQw4w9WgXcQ');
  await page.getByRole('button', { name: 'Preview' }).click();
  await expect(page.getByText('Test video').first()).toBeVisible();
  await page.getByRole('button', { name: 'Start download' }).click();
  await expect(page.getByRole('link', { name: 'Save file' })).toBeVisible();
});

test('general chat streams without portfolio sources', async ({ page }) => {
  await page.route('**/api/chat', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'text/event-stream',
      headers: { 'Access-Control-Allow-Origin': '*' },
      body: 'event: sources\ndata: []\n\nevent: delta\ndata: "Hello from AI."\n\nevent: done\ndata: {}\n\n',
    }),
  );
  await visit(page, '/playground/ai-chatbot');
  await page
    .getByRole('textbox', { name: 'Type your question…' })
    .fill('Explain sorting');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Hello from AI.')).toBeVisible();
  await expect(page.getByText('Portfolio sources:')).toHaveCount(0);
});

test('motion audio and subtitle controls, plan, quality and downloads work in the production bundle', async ({
  page,
}) => {
  const id = 'f'.repeat(32);
  await page.route('**/api/motion', async (route) => {
    expect(route.request().postDataJSON()).toMatchObject({
      audio_mode: 'speech',
      language: 'fa',
      voice: 'Sulafat',
      subtitles: 'both',
    });
    await route.fulfill({ status: 202, json: { id } });
  });
  await page.route(`**/api/motion/${id}`, (route) =>
    route.fulfill({
      json: {
        id,
        status: 'done',
        progress: 1,
        format: 'reel',
        duration: 10,
        title: 'Calm quote',
        category: 'quote',
        category_confidence: 0.9,
        category_reason: 'A quotation',
        stage: 'done',
        audio: {
          mode: 'speech',
          mode_used: 'speech',
          language: 'fa',
          voice: 'Sulafat',
          voice_gender: 'female',
          tone: 'warm',
          subtitles: 'both',
          reason: 'A Persian quote reads best aloud',
          user_set: ['audio_mode', 'voice', 'language', 'subtitles'],
          music_model: '',
          timing_method: 'silencedetect',
          note: '',
        },
        quality: {
          passed: true,
          sections: {
            voice: {
              passed: true,
              attempts: 1,
              checks: [
                { name: 'transcript_cer', passed: true, value: 0.05, limit: '< 0.15' },
              ],
            },
          },
        },
        files: {
          video: `/motion/${id}/video.mp4`,
          poster: `/motion/${id}/poster.png`,
          transcript: `/motion/${id}/transcript.txt`,
          subtitles: {
            fa: {
              srt: `/motion/${id}/subtitles.fa.srt`,
              vtt: `/motion/${id}/subtitles.fa.vtt`,
            },
            en: {
              srt: `/motion/${id}/subtitles.en.srt`,
              vtt: `/motion/${id}/subtitles.en.vtt`,
            },
          },
        },
      },
    }),
  );
  await page.route(`**/api/motion/${id}/subtitles.fa.srt`, (route) =>
    route.fulfill({
      body: '1\n00:00:00,300 --> 00:00:02,000\nآرامش\n',
      headers: { 'Content-Type': 'application/x-subrip; charset=utf-8' },
    }),
  );
  await page.route(`**/api/motion/${id}/*.mp4`, (route) =>
    route.fulfill({ status: 404 }),
  );
  await page.route(`**/api/motion/${id}/*.png`, (route) =>
    route.fulfill({ status: 404 }),
  );
  await visit(page, '/playground/generative-art');
  await page.getByRole('tab', { name: 'Motion video' }).click();
  await page
    .getByRole('textbox', { name: 'Describe the video you want' })
    .fill('A calm Persian quote about peace');
  const audio = page.getByRole('group', { name: 'Audio' });
  await audio.getByRole('button', { name: 'Voice' }).click();
  await expect(audio.getByRole('button', { name: 'Voice' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page
    .getByRole('group', { name: 'Spoken language' })
    .getByRole('button', { name: 'FA' })
    .click();
  await page.getByRole('combobox', { name: 'Voice' }).selectOption('Sulafat');
  await page.getByRole('combobox', { name: 'Subtitles' }).selectOption('both');
  await page.getByRole('button', { name: 'Generate video', exact: true }).click();

  await expect(page.getByTestId('soundtrack-plan')).toContainText(
    'Soundtrack: Voice-over · Persian · Sulafat',
  );
  await expect(page.getByTestId('soundtrack-plan')).toContainText('Both languages');
  await expect(page.getByText('Quality checks passed')).toBeVisible();
  const files = page.getByRole('group', { name: 'Subtitle and transcript files' });
  await expect(files.getByRole('button')).toHaveCount(5);
  const download = page.waitForEvent('download');
  await files.getByRole('button', { name: 'Persian subtitles (SRT)' }).click();
  expect((await download).suggestedFilename()).toBe(
    `portfolew-reel-${id.slice(0, 8)}.fa.srt`,
  );
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
  ).toBe(true);
});

test('motion soundtrack controls read right to left in Persian', async ({ page }) => {
  await visit(page, '/playground/generative-art', { language: 'fa' });
  await page.getByRole('tab', { name: 'ویدیوی موشن' }).click();
  const audio = page.getByRole('group', { name: 'صدا' });
  await expect(audio.getByRole('button', { name: 'آهنگ' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.dir)).toBe('rtl');
  await audio.getByRole('button', { name: 'بی‌صدا' }).click();
  await expect(page.getByRole('combobox', { name: 'زیرنویس' })).toBeDisabled();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
  ).toBe(true);
});

test('motion category selection and generated preview work in the production bundle', async ({
  page,
}) => {
  const id = 'c'.repeat(32);
  await page.route('**/api/motion', async (route) => {
    expect(route.request().postDataJSON()).toMatchObject({
      category: 'educational',
      format: 'story',
      duration: 8,
    });
    await route.fulfill({ status: 202, json: { id } });
  });
  await page.route(`**/api/motion/${id}`, (route) =>
    route.fulfill({
      json: {
        id,
        status: 'done',
        progress: 1,
        format: 'story',
        duration: 8,
        title: 'Three desk tips',
        category: 'educational',
        category_confidence: 1,
        category_reason: 'Selected by you',
      },
    }),
  );
  // This checks UI wiring, not media generation or playback acceptance.
  await page.route(`**/api/motion/${id}/*`, (route) => route.fulfill({ status: 404 }));
  await visit(page, '/playground/generative-art');
  await page.getByRole('tab', { name: 'Motion video' }).click();
  await page
    .getByRole('textbox', { name: 'Describe the video you want' })
    .fill('Three tips for organizing a desk');
  await page
    .getByRole('combobox', { name: /Video category/ })
    .selectOption('educational');
  await page.getByRole('button', { name: 'Story', exact: true }).click();
  await page.getByRole('button', { name: 'Generate video', exact: true }).click();
  await expect(page.getByText('Selected by you')).toBeVisible();
  // The bundle resolves the proxy base from VITE_PLAYGROUND_API_URL, so the src is
  // absolute in CI and relative when that variable is unset. Match the path either way.
  await expect(page.locator('video')).toHaveAttribute(
    'src',
    new RegExp(`(^|//[^/]+)/api/motion/${id}/video\\.mp4$`),
  );
  await expect(page.getByRole('button', { name: 'Download MP4' })).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
  ).toBe(true);
});

test('motion job and result survive real page reloads without another POST', async ({
  page,
}) => {
  const id = 'a'.repeat(32);
  let creates = 0;
  let done = false;
  await page.route('**/api/motion', async (route) => {
    creates++;
    await route.fulfill({ status: 202, json: { id } });
  });
  await page.route(`**/api/motion/${id}`, (route) =>
    route.fulfill({
      json: {
        id,
        status: done ? 'done' : 'rendering',
        progress: done ? 1 : 0.62,
        format: 'reel',
        duration: 15,
        title: 'Saved launch',
        stage: 'rendering',
      },
    }),
  );
  await visit(page, '/playground/generative-art');
  await page.getByRole('tab', { name: 'Motion video' }).click();
  await page.getByRole('textbox').fill('Startup teaser saved across refresh');
  await page.getByRole('button', { name: 'Generate video' }).click();
  await expect(page.getByRole('progressbar')).toHaveAttribute('value', '62');
  await page.reload();
  await expect(page.getByRole('tab', { name: 'Motion video' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(page.getByRole('textbox')).toHaveValue(
    'Startup teaser saved across refresh',
  );
  await expect(page.getByRole('progressbar')).toHaveAttribute('value', '62');
  done = true;
  await page.reload();
  await expect(page.locator('video')).toHaveAttribute(
    'src',
    new RegExp(`/motion/${id}/video.mp4$`),
  );
  await expect(page.getByRole('button', { name: 'Download MP4' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Download MP4' })).toBeVisible();
  expect(creates).toBe(1);
});
