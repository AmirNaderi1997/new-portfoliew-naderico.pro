import { expect, test, type Page } from '@playwright/test';

import { visit } from './helpers';
import { playgroundProjects } from '../src/content/projects';

const slugs = [
  'media-downloader',
  'ai-chatbot',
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

// The real GitHub API rate-limits CI runners (403), so github-stats gets fixed data.
async function mockGitHub(page: Page) {
  await page.route('**/api.github.com/users/*/repos**', (route) =>
    route.fulfill({
      json: [
        {
          name: 'portfolew',
          description: 'Portfolio and playground',
          language: 'TypeScript',
          stargazers_count: 3,
          html_url: 'https://github.com/AmirNaderi1997/portfolew',
          fork: false,
          updated_at: '2026-10-01T10:00:00Z',
        },
        {
          name: 'notes',
          description: null,
          language: 'Python',
          stargazers_count: 1,
          html_url: 'https://github.com/AmirNaderi1997/notes',
          fork: false,
          updated_at: '2026-09-01T10:00:00Z',
        },
      ],
    }),
  );
  await page.route('**/api.github.com/users/*/events/public**', (route) =>
    route.fulfill({
      json: [
        {
          id: '1',
          type: 'PushEvent',
          repo: { name: 'AmirNaderi1997/portfolew' },
          created_at: '2026-10-01T10:00:00Z',
        },
      ],
    }),
  );
}

for (const slug of slugs) {
  test(`${slug} opens without browser errors`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    if (slug === 'github-stats') await mockGitHub(page);
    await visit(page, `/playground/${slug}`);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(
      page.getByRole('link', { name: /playground|بازیگاه/i }).first(),
    ).toBeVisible();
    if (slug === 'github-stats') {
      await expect(page.getByText('portfolew', { exact: true }).first()).toBeVisible();
    }
    await page.waitForTimeout(500);
    expect(errors, `browser errors on ${slug}`).toEqual([]);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `${slug} has horizontal overflow`).toBeLessThanOrEqual(1);
  });
}

for (const project of playgroundProjects) {
  test(`Persian ${project.slug} opens in RTL`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    if (project.slug === 'github-stats') await mockGitHub(page);
    await visit(page, `/playground/${project.slug}`, { language: 'fa' });
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(project.name.fa);
    await page.waitForTimeout(500);
    expect(errors).toEqual([]);
  });
}

test('playground index links to all projects', async ({ page }) => {
  await visit(page, '/playground');
  await expect(page.locator('article')).toHaveCount(playgroundProjects.length);
  for (const slug of slugs) {
    await expect(page.locator(`a[href="/playground/${slug}"]`)).toHaveCount(1);
    if (slug === 'media-downloader' || slug === 'ai-chatbot') continue;
    const preview = page.locator(`img[src$="/playground/${slug}.png"]`);
    await preview.scrollIntoViewIfNeeded();
    await expect(preview).toHaveJSProperty(
      'naturalWidth',
      slug === 'generative-art' ? 1344 : 1200,
    );
  }
});

test('Vazhle uses the selected writing direction and explains how to play', async ({
  page,
}) => {
  await visit(page, '/playground/vazhle');

  const game = page.locator('[data-playground-preview]');
  const board = page.getByTestId('vazhle-board');
  await game.getByRole('button', { name: 'فارسی', exact: true }).click();
  const guess = page.getByLabel('حدس شما');
  await expect(board).toHaveAttribute('dir', 'rtl');
  await expect(page.getByRole('heading', { name: 'راهنمای بازی' })).toBeVisible();
  await expect(
    page.getByText('یک کلمه ۵ حرفی را از راست به چپ وارد کنید.', {
      exact: false,
    }),
  ).toBeVisible();

  await guess.fill('نمایش');
  const firstRowCells = board.locator('> div').first().locator('> div');
  await expect(firstRowCells.nth(0)).toHaveText('ن');
  const firstBox = await firstRowCells.nth(0).boundingBox();
  const lastBox = await firstRowCells.nth(4).boundingBox();
  expect(firstBox!.x).toBeGreaterThan(lastBox!.x);

  await game.getByRole('button', { name: 'English', exact: true }).click();
  await expect(board).toHaveAttribute('dir', 'ltr');
  await expect(page.getByRole('heading', { name: 'How to play' })).toBeVisible();
  await expect(
    page.getByText('Enter a 5-letter word from left to right.', {
      exact: false,
    }),
  ).toBeVisible();
});

test('object detector shows start button and privacy note', async ({ page }) => {
  await visit(page, '/playground/object-detector');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(
    page.getByText('Video is processed on your device and never uploaded'),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start camera' })).toBeVisible();
});

test('audio visualizer shows all voices and lets users choose across languages', async ({
  page,
}) => {
  await visit(page, '/playground/audio-visualizer');
  const names = ['Sulafat', 'Vindemiatrix', 'Charon', 'Orus', 'Achernar', 'Rasalgethi'];
  for (const name of names) {
    await expect(page.getByTestId(`voice-option-${name}`)).toBeVisible();
  }
  // The site language decides the starting voice; these tests visit in English.
  await expect(page.getByTestId('voice-option-Achernar')).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page.getByTestId('voice-option-Rasalgethi').click();
  await expect(page.getByTestId('voice-option-Rasalgethi')).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(page.getByTestId('voice-option-Achernar')).toHaveAttribute(
    'aria-pressed',
    'false',
  );
  await page.getByTestId('voice-option-Vindemiatrix').click();
  await expect(page.getByTestId('voice-option-Vindemiatrix')).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(page.getByTestId('voice-option-Rasalgethi')).toHaveAttribute(
    'aria-pressed',
    'false',
  );
  // Speech language is picked explicitly: there is no auto-detect option.
  const spokenLanguage = page.locator('#transcription-language');
  await expect(spokenLanguage).toHaveValue('en');
  await expect(spokenLanguage.locator('option')).toHaveCount(2);
});

test('audio visualizer transcribes an upload in the chosen spoken language', async ({
  page,
}) => {
  const requestedLanguages: string[] = [];
  await page.route('**/speech/transcribe', async (route) => {
    if (route.request().method() === 'OPTIONS') {
      await route.fulfill({
        status: 204,
        headers: {
          'access-control-allow-origin': '*',
          'access-control-allow-methods': 'POST, OPTIONS',
          'access-control-allow-headers': 'Content-Type',
        },
      });
      return;
    }
    const payload = route.request().postDataJSON() as { language: string };
    requestedLanguages.push(payload.language);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      headers: { 'access-control-allow-origin': '*' },
      body: JSON.stringify({
        text: payload.language === 'fa' ? 'سلام چطور هستی' : 'salam chetor hasti',
      }),
    });
  });
  await visit(page, '/playground/audio-visualizer');

  const samples = 4_000;
  const wav = Buffer.alloc(44 + samples * 2);
  wav.write('RIFF', 0);
  wav.writeUInt32LE(wav.length - 8, 4);
  wav.write('WAVEfmt ', 8);
  wav.writeUInt32LE(16, 16);
  wav.writeUInt16LE(1, 20);
  wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(16_000, 24);
  wav.writeUInt32LE(32_000, 28);
  wav.writeUInt16LE(2, 32);
  wav.writeUInt16LE(16, 34);
  wav.write('data', 36);
  wav.writeUInt32LE(samples * 2, 40);
  const upload = {
    name: 'speech.wav',
    mimeType: 'audio/wav',
    buffer: wav,
  };

  await page.locator('input[type=file]').setInputFiles(upload);
  await expect(page.locator('#speech-text')).toHaveValue('salam chetor hasti');

  await page.locator('#transcription-language').selectOption('fa');
  await page.locator('input[type=file]').setInputFiles(upload);
  await expect(page.locator('#speech-text')).toHaveValue('سلام چطور هستی');
  expect(requestedLanguages).toEqual(['en', 'fa']);
});

test('github stats shows retry on API error', async ({ page }) => {
  await page.route('**/api.github.com/**', (route) =>
    route.fulfill({ status: 403, body: '{"message":"rate limited"}' }),
  );
  await visit(page, '/playground/github-stats');
  await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible({
    timeout: 10_000,
  });
});

test('crypto ticker shows error state on API failure', async ({ page }) => {
  await page.route('**/api.coingecko.com/**', (route) =>
    route.fulfill({ status: 429, body: '{}' }),
  );
  await visit(page, '/playground/crypto-ticker');
  await expect(page.getByText('Prices unavailable')).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole('button', { name: 'Refresh' })).toBeVisible();
});
