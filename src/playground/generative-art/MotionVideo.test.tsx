import { render, screen, cleanup, within, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../i18n/LanguageProvider';
import GenerativeArt from './GenerativeArt';
import MotionVideo from './MotionVideo';
vi.mock('./artApi', () => ({ ART_API_URL: 'https://api.test' }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it('switches modes and preserves each prompt', async () => {
  render(
    <LanguageProvider>
      <GenerativeArt />
    </LanguageProvider>,
  );
  expect(screen.getByRole('tab', { name: 'Image' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await userEvent.click(screen.getByRole('tab', { name: 'Motion video' }));
  await userEvent.type(
    screen.getByRole('textbox', { name: 'Describe the video you want' }),
    'Coffee launch',
  );
  expect(screen.getByRole('combobox', { name: /Video category/ })).toHaveValue('auto');
  await userEvent.click(screen.getByRole('tab', { name: 'Image' }));
  await userEvent.click(screen.getByRole('tab', { name: 'Motion video' }));
  expect(
    screen.getByRole('textbox', { name: 'Describe the video you want' }),
  ).toHaveValue('Coffee launch');
});

it('submits an override and shows recognized category plus native video preview', async () => {
  const id = 'b'.repeat(32);
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(new Response(JSON.stringify({ id }), { status: 202 }))
    .mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id,
          status: 'done',
          progress: 1,
          format: 'reel',
          duration: 10,
          title: 'Coffee launch',
          category: 'product_promo',
          category_confidence: 1,
          category_reason: 'Selected by you',
        }),
      ),
    );
  vi.stubGlobal('fetch', fetchMock);
  const { container } = render(
    <LanguageProvider>
      <MotionVideo pollIntervalMs={1} />
    </LanguageProvider>,
  );
  await userEvent.type(screen.getByRole('textbox'), 'Coffee launch');
  await userEvent.selectOptions(
    screen.getByRole('combobox', { name: /Video category/ }),
    'product_promo',
  );
  await userEvent.click(screen.getByRole('button', { name: 'Generate video' }));
  expect(await screen.findByText('Selected by you')).toBeInTheDocument();
  expect(JSON.parse(fetchMock.mock.calls[0]![1].body)).toMatchObject({
    category: 'product_promo',
    style: 'auto',
  });
  expect(container.querySelector('video')).toHaveAttribute(
    'src',
    `https://api.test/motion/${id}/video.mp4`,
  );
  expect(screen.getByRole('button', { name: 'Download MP4' })).toBeEnabled();
});

const audioJob = (id: string, overrides: Record<string, unknown> = {}) => ({
  id,
  status: 'done',
  progress: 1,
  format: 'reel',
  duration: 10,
  title: 'Calm',
  category: 'quote',
  category_confidence: 0.9,
  category_reason: 'A quotation',
  stage: 'done',
  audio: {
    mode: 'song',
    mode_used: 'speech',
    language: 'fa',
    voice: 'Charon',
    voice_gender: 'male',
    tone: 'calm',
    subtitles: 'translation',
    reason: 'نقل‌قول فارسی، با صدای آرام',
    user_set: ['subtitles'],
    music_model: '',
    timing_method: 'silencedetect',
    note: 'song_fell_back_to_speech',
  },
  quality: {
    passed: true,
    sections: {
      song: {
        passed: false,
        gating: false,
        attempts: 2,
        checks: [{ name: 'transcript_cer', passed: false, value: 0.6, limit: '< 0.3' }],
      },
      voice: {
        passed: true,
        attempts: 1,
        checks: [{ name: 'transcript_cer', passed: true, value: 0.04, limit: '< 0.15' }],
      },
      file: {
        passed: true,
        attempts: 1,
        checks: [
          { name: 'faststart', passed: true, value: true, limit: 'moov before mdat' },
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
      en: { srt: `/motion/${id}/subtitles.en.srt`, vtt: 'https://evil.example/x.vtt' },
    },
  },
  ...overrides,
});

it('sends the soundtrack choices and shows the plan, quality badge and new downloads', async () => {
  const id = 'd'.repeat(32);
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(new Response(JSON.stringify({ id }), { status: 202 }))
    .mockResolvedValueOnce(new Response(JSON.stringify(audioJob(id))))
    .mockResolvedValueOnce(
      new Response('1\n00:00:00,300 --> 00:00:02,000\nسلام\n', {
        headers: { 'Content-Type': 'application/x-subrip; charset=utf-8' },
      }),
    );
  vi.stubGlobal('fetch', fetchMock);
  const createObjectURL = vi.fn(() => 'blob:x');
  URL.createObjectURL = createObjectURL;
  URL.revokeObjectURL = vi.fn();
  render(
    <LanguageProvider>
      <MotionVideo pollIntervalMs={1} />
    </LanguageProvider>,
  );
  await userEvent.type(screen.getByRole('textbox'), 'A calm Persian quote');
  const audio = screen.getByRole('group', { name: 'Audio' });
  for (const name of ['Auto', 'Voice', 'Song', 'Silent']) {
    expect(within(audio).getByRole('button', { name })).toBeInTheDocument();
  }
  expect(within(audio).getByRole('button', { name: 'Voice' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await userEvent.click(within(audio).getByRole('button', { name: 'Song' }));
  const spoken = screen.getByRole('group', { name: 'Spoken language' });
  await userEvent.click(within(spoken).getByRole('button', { name: 'FA' }));
  const voice = screen.getByRole('combobox', { name: 'Voice' });
  // Only Persian voices are offered once FA is chosen.
  expect(
    within(voice)
      .getAllByRole('option')
      .map((option) => option.getAttribute('value')),
  ).toEqual(['auto', 'Sulafat', 'Vindemiatrix', 'Charon', 'Orus']);
  await userEvent.selectOptions(voice, 'Charon');
  await userEvent.selectOptions(
    screen.getByRole('combobox', { name: 'Subtitles' }),
    'translation',
  );
  await userEvent.click(screen.getByRole('button', { name: 'Generate video' }));

  expect(await screen.findByTestId('soundtrack-plan')).toHaveTextContent(
    'Soundtrack: Voice-over · Persian · Charon',
  );
  const body = JSON.parse(fetchMock.mock.calls[0]![1].body);
  expect(body).toMatchObject({
    audio_mode: 'song',
    language: 'fa',
    voice: 'Charon',
    subtitles: 'translation',
  });
  expect(screen.getByRole('note')).toHaveTextContent(
    'The song did not pass the quality check, so this video uses a voice-over instead.',
  );
  expect(screen.getByText('Quality checks passed')).toBeInTheDocument();
  expect(screen.getByText(/replaced by a voice-over/)).toBeInTheDocument();
  const files = screen.getByRole('group', { name: 'Subtitle and transcript files' });
  // The untrusted absolute URL for the English VTT is dropped.
  expect(
    within(files)
      .getAllByRole('button')
      .map((button) => button.textContent),
  ).toEqual([
    'Persian subtitles (SRT)',
    'Persian subtitles (VTT)',
    'English subtitles (SRT)',
    'Transcript',
  ]);
  await userEvent.click(
    within(files).getByRole('button', { name: 'Persian subtitles (SRT)' }),
  );
  expect(fetchMock.mock.calls[2]![0]).toBe(
    `https://api.test/motion/${id}/subtitles.fa.srt`,
  );
  expect(createObjectURL).toHaveBeenCalled();
});

it('switching the spoken language resets a voice of the other language; silent disables options', async () => {
  render(
    <LanguageProvider>
      <MotionVideo />
    </LanguageProvider>,
  );
  const voice = screen.getByRole('combobox', { name: 'Voice' });
  await userEvent.selectOptions(voice, 'Achernar');
  const spoken = screen.getByRole('group', { name: 'Spoken language' });
  await userEvent.click(within(spoken).getByRole('button', { name: 'EN' }));
  expect(voice).toHaveValue('Achernar');
  await userEvent.click(within(spoken).getByRole('button', { name: 'FA' }));
  expect(voice).toHaveValue('auto');
  await userEvent.click(
    within(screen.getByRole('group', { name: 'Audio' })).getByRole('button', {
      name: 'Silent',
    }),
  );
  expect(voice).toBeDisabled();
  expect(screen.getByRole('combobox', { name: 'Subtitles' })).toBeDisabled();
  expect(within(spoken).getByRole('button', { name: 'FA' })).toBeDisabled();
});

it('shows the soundtrack controls in Persian', () => {
  localStorage.setItem('portfolew:language', 'fa');
  try {
    render(
      <LanguageProvider>
        <MotionVideo />
      </LanguageProvider>,
    );
    expect(screen.getByText('صدا و زیرنویس')).toBeInTheDocument();
    const audio = screen.getByRole('group', { name: 'صدا' });
    for (const name of ['خودکار', 'گویندگی', 'آهنگ', 'بی‌صدا']) {
      expect(within(audio).getByRole('button', { name })).toBeInTheDocument();
    }
    expect(screen.getByRole('combobox', { name: 'زیرنویس' })).toHaveValue('auto');
    expect(screen.getByRole('option', { name: 'هر دو زبان' })).toBeInTheDocument();
  } finally {
    localStorage.removeItem('portfolew:language');
  }
});

it('shows a failed quality report next to the quality error', async () => {
  const id = 'e'.repeat(32);
  const failed = audioJob(id, {
    status: 'failed',
    error: 'quality',
    files: null,
    quality: {
      passed: false,
      sections: {
        voice: {
          passed: false,
          attempts: 2,
          checks: [{ name: 'transcript_cer', passed: false, value: 0.4, limit: '< 0.1' }],
        },
      },
    },
  });
  vi.stubGlobal(
    'fetch',
    vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ id }), { status: 202 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(failed))),
  );
  render(
    <LanguageProvider>
      <MotionVideo pollIntervalMs={1} />
    </LanguageProvider>,
  );
  await userEvent.type(screen.getByRole('textbox'), 'Anything at all');
  await userEvent.click(screen.getByRole('button', { name: 'Generate video' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(
    "The video didn't pass its quality checks.",
  );
  expect(screen.getByText('Quality check failed')).toBeInTheDocument();
  expect(screen.getByText(/repaired once/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Download MP4' })).toBeNull();
});

it.each([
  [
    'timeout',
    'The render took too long. Please try again.',
    'رندر ویدیو بیش از حد طول کشید. لطفاً دوباره تلاش کنید.',
  ],
  [
    'credit_limit',
    'This video hit its cost limit. Please try again.',
    'هزینهٔ این ویدیو به سقف مجاز رسید. لطفاً دوباره تلاش کنید.',
  ],
  [
    'quality',
    "The video didn't pass its quality checks. Please try again.",
    'ویدیو بررسی‌های کیفیت را با موفقیت پشت سر نگذاشت. لطفاً دوباره تلاش کنید.',
  ],
  [
    'unavailable',
    'An AI service was unavailable. Please try again.',
    'یکی از سرویس‌های هوش مصنوعی در دسترس نبود. لطفاً دوباره تلاش کنید.',
  ],
  [
    'failed',
    'Something went wrong on our side. Please try again.',
    'مشکلی از سمت ما پیش آمد. لطفاً دوباره تلاش کنید.',
  ],
] as const)('shows %s failure in both languages', async (code, english, persian) => {
  const id = 'f'.repeat(32);
  for (const [language, message] of [
    ['en', english],
    ['fa', persian],
  ] as const) {
    localStorage.setItem('portfolew:language', language);
    const failed = audioJob(id, { status: 'failed', error: code, files: null });
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(new Response(JSON.stringify({ id }), { status: 202 }))
        .mockResolvedValueOnce(new Response(JSON.stringify(failed))),
    );
    const view = render(
      <LanguageProvider>
        <MotionVideo pollIntervalMs={1} />
      </LanguageProvider>,
    );
    await userEvent.type(screen.getByRole('textbox'), 'A short reel');
    await userEvent.click(
      screen.getByRole('button', {
        name: language === 'en' ? 'Generate video' : 'ساخت ویدیو',
      }),
    );
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
    view.unmount();
  }
  localStorage.removeItem('portfolew:language');
});

it('restores a running job after reload and polls without creating another video', async () => {
  const id = 'a'.repeat(32);
  let finished = false;
  let creates = 0;
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === 'POST') {
      creates++;
      return new Response(JSON.stringify({ id }), { status: 202 });
    }
    return new Response(
      JSON.stringify(
        audioJob(id, {
          status: finished ? 'done' : 'rendering',
          progress: finished ? 1 : 0.62,
        }),
      ),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  const first = render(
    <LanguageProvider>
      <GenerativeArt />
    </LanguageProvider>,
  );
  await userEvent.click(screen.getByRole('tab', { name: 'Motion video' }));
  await userEvent.type(screen.getByRole('textbox'), 'A startup launch');
  await userEvent.click(screen.getByRole('button', { name: 'Post 1:1' }));
  await userEvent.click(screen.getByRole('button', { name: 'Generate video' }));
  expect(await screen.findByRole('progressbar')).toHaveValue(62);
  first.unmount();
  finished = true;
  const second = render(
    <LanguageProvider>
      <GenerativeArt />
    </LanguageProvider>,
  );
  expect(screen.getByRole('tab', { name: 'Motion video' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  expect(screen.getByRole('textbox')).toHaveValue('A startup launch');
  expect(await screen.findByRole('button', { name: 'Download MP4' })).toBeEnabled();
  expect(second.container.querySelector('video')).toHaveAttribute(
    'src',
    `https://api.test/motion/${id}/video.mp4`,
  );
  expect(creates).toBe(1);
  second.unmount();
  render(
    <LanguageProvider>
      <GenerativeArt />
    </LanguageProvider>,
  );
  expect(await screen.findByRole('button', { name: 'Download MP4' })).toBeEnabled();
  expect(creates).toBe(1);
});

it('restores a draft and clears an expired job without losing its prompt', async () => {
  const { MOTION_SESSION_KEY } = await import('./motionSession');
  localStorage.setItem(
    MOTION_SESSION_KEY,
    JSON.stringify({
      version: 1,
      api: 'https://api.test',
      draft: {
        prompt: 'Saved teaser',
        format: 'story',
        duration: 15,
        category: 'brand',
        style: 'minimal',
        soundtrack: {
          audioMode: 'none',
          audioLanguage: 'auto',
          voice: 'auto',
          subtitles: 'none',
        },
      },
      job: { id: 'f'.repeat(32), format: 'story', prompt: 'Saved teaser' },
    }),
  );
  const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 404 }));
  vi.stubGlobal('fetch', fetchMock);
  render(
    <LanguageProvider>
      <MotionVideo pollIntervalMs={1} />
    </LanguageProvider>,
  );
  expect(await screen.findByRole('alert')).toHaveTextContent('expired');
  expect(screen.getByRole('textbox')).toHaveValue('Saved teaser');
  expect(screen.getByRole('combobox', { name: /Video category/ })).toHaveValue('brand');
  // The cleared job is persisted by an effect that runs after the alert renders.
  await waitFor(() =>
    expect(JSON.parse(localStorage.getItem(MOTION_SESSION_KEY)!).job).toBeNull(),
  );
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('keeps a saved job available for reconnection after a network failure', async () => {
  const { MOTION_SESSION_KEY } = await import('./motionSession');
  const id = 'e'.repeat(32);
  localStorage.setItem(
    MOTION_SESSION_KEY,
    JSON.stringify({
      version: 1,
      api: 'https://api.test',
      draft: {
        prompt: 'Saved work',
        format: 'reel',
        duration: 15,
        category: 'auto',
        style: 'auto',
      },
      job: { id, format: 'reel', prompt: 'Saved work' },
    }),
  );
  const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 400 }));
  vi.stubGlobal('fetch', fetchMock);
  render(
    <LanguageProvider>
      <MotionVideo pollIntervalMs={1} />
    </LanguageProvider>,
  );
  expect(
    await screen.findByRole('button', { name: 'Reconnect to saved video' }),
  ).toBeEnabled();
  fetchMock.mockResolvedValue(new Response(JSON.stringify(audioJob(id))));
  await userEvent.click(screen.getByRole('button', { name: 'Reconnect to saved video' }));
  expect(await screen.findByRole('button', { name: 'Download MP4' })).toBeEnabled();
  expect(fetchMock.mock.calls.every((call) => call[1].method === 'GET')).toBe(true);
});
