import { describe, expect, it, vi } from 'vitest';
import {
  createMotionJob,
  parseMotionJob,
  pollMotionJob,
  fetchMotionFile,
  motionFileUrl,
  MotionApiError,
  motionErrorKind,
} from './motionApi';

const id = 'a'.repeat(32);
const job = (status: string) => ({
  id,
  status,
  progress: 0.5,
  format: 'story',
  duration: 8,
  title: 'Quiet',
  category: 'quote',
  category_confidence: 0.9,
  category_reason: 'A quotation',
});
const response = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });

describe('motion API', () => {
  it.each(['timeout', 'credit_limit', 'quality', 'unavailable', 'failed'] as const)(
    'preserves the safe %s job failure code for the UI',
    (code) => {
      expect(motionErrorKind(new MotionApiError('job failed', null, code), '/api')).toBe(
        code,
      );
    },
  );
  it('maps unknown transport failures to service unavailable', () => {
    expect(motionErrorKind(new MotionApiError('network failure'), '/api')).toBe(
      'unavailable',
    );
  });
  it('reports a client polling deadline as a timeout', async () => {
    const now = vi.spyOn(Date, 'now').mockReturnValueOnce(0).mockReturnValue(1);
    try {
      await expect(
        pollMotionJob('https://api.test', id, {
          timeoutMs: 0,
          fetchImpl: vi.fn().mockResolvedValue(response(job('rendering'))),
        }),
      ).rejects.toMatchObject({ code: 'timeout' });
    } finally {
      now.mockRestore();
    }
  });
  it('rejects unsafe job IDs and unknown status; parses category safely', () => {
    expect(() => parseMotionJob({ ...job('done'), id: '../secret' })).toThrow(
      MotionApiError,
    );
    expect(() => parseMotionJob(job('invented'))).toThrow(MotionApiError);
    expect(parseMotionJob(job('done'))).toMatchObject({
      category: 'quote',
      categoryReason: 'A quotation',
      categoryConfidence: 0.9,
    });
    expect(
      parseMotionJob({ ...job('done'), category: 'invented', category_confidence: NaN }),
    ).toMatchObject({ category: null, categoryConfidence: 0 });
  });
  it('sends category separately from style and clamps Story duration', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(response({ id }, 202));
    expect(
      await createMotionJob(
        'https://api.test',
        {
          prompt: 'Launch coffee',
          lang: 'en',
          format: 'story',
          duration: 30,
          style: 'minimal',
          category: 'product_promo',
        },
        { fetchImpl },
      ),
    ).toBe(id);
    const body = JSON.parse(fetchImpl.mock.calls[0]![1].body);
    expect(body).toMatchObject({
      duration: 15,
      style: 'minimal',
      category: 'product_promo',
    });
    expect(JSON.stringify(fetchImpl.mock.calls)).not.toMatch(/authorization|api_key/i);
  });
  it('polls through a temporary server error and stops when done', async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(response(job('directing')))
      .mockResolvedValueOnce(response({}, 503))
      .mockResolvedValueOnce(response(job('done')));
    const onUpdate = vi.fn();
    const sleep = vi.fn().mockResolvedValue(undefined);
    expect(
      await pollMotionJob('https://api.test', id, { fetchImpl, onUpdate, sleep }),
    ).toMatchObject({ status: 'done' });
    expect(onUpdate).toHaveBeenCalledTimes(2);
    expect(sleep).toHaveBeenCalledTimes(2);
  });
  it('does not retry permanent errors or failed jobs', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(response({ code: 'not_found' }, 404));
    await expect(
      pollMotionJob('https://api.test', id, { fetchImpl }),
    ).rejects.toMatchObject({ status: 404 });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    await expect(
      pollMotionJob('https://api.test', id, {
        fetchImpl: vi
          .fn()
          .mockResolvedValue(response({ ...job('failed'), error: 'timeout' })),
      }),
    ).rejects.toMatchObject({ code: 'timeout' });
  });
  it('sends soundtrack choices as server fields and leaves auto ones out', async () => {
    const fetchImpl = vi
      .fn()
      .mockImplementation(() => Promise.resolve(response({ id }, 202)));
    const base = {
      prompt: 'Launch coffee',
      lang: 'en' as const,
      format: 'reel' as const,
      duration: 10,
      style: 'auto' as const,
    };
    await createMotionJob(
      'https://api.test',
      {
        ...base,
        audioMode: 'speech',
        voice: 'Sulafat',
        audioLanguage: 'fa',
        subtitles: 'both',
      },
      { fetchImpl },
    );
    expect(JSON.parse(fetchImpl.mock.calls[0]![1].body)).toEqual({
      ...base,
      audio_mode: 'speech',
      voice: 'Sulafat',
      language: 'fa',
      subtitles: 'both',
    });
    await createMotionJob(
      'https://api.test',
      {
        ...base,
        audioMode: 'auto',
        voice: 'auto',
        audioLanguage: 'auto',
        subtitles: 'auto',
      },
      { fetchImpl },
    );
    // An all-auto request is byte-for-byte the old request shape.
    expect(JSON.parse(fetchImpl.mock.calls[1]![1].body)).toEqual(base);
  });
  it('parses the audio plan, quality report and file links, dropping anything untrusted', () => {
    const parsed = parseMotionJob({
      ...job('done'),
      stage: 'done',
      audio: {
        mode: 'speech',
        mode_used: 'speech',
        language: 'fa',
        voice: 'NotAVoice',
        voice_gender: 'male',
        tone: 'calm',
        subtitles: 'both',
        reason: 'r',
        user_set: ['voice', 7],
        music_model: '',
        timing_method: 'silencedetect',
        note: '',
      },
      quality: {
        passed: true,
        sections: {
          voice: {
            passed: true,
            attempts: 2,
            checks: [
              { name: 'transcript_cer', passed: true, value: 0.03, limit: '< 0.15' },
              { passed: true },
              {
                name: 'speech_coverage',
                passed: false,
                warning: true,
                value: 0.573,
                limit: '>= 0.6',
              },
              { name: 'clipping_samples', passed: true, warning: true, value: 0 },
            ],
          },
          audio: { passed: true, skipped: true, checks: [] },
        },
      },
      files: {
        video: `/motion/${id}/video.mp4`,
        poster: '/etc/passwd',
        transcript: `/motion/${id}/transcript.txt`,
        subtitles: { fa: { srt: `/motion/${id}/subtitles.fa.srt` }, xx: { srt: 'x' } },
      },
    });
    expect(parsed.audio).toMatchObject({
      mode: 'speech',
      language: 'fa',
      voice: null,
      subtitles: 'both',
      userSet: ['voice'],
    });
    expect(parsed.quality?.sections[0]).toMatchObject({
      name: 'voice',
      attempts: 2,
      gating: true,
      checks: [
        { name: 'transcript_cer', value: '0.03', passed: true, warning: false },
        { name: 'speech_coverage', value: '0.573', passed: false, warning: true },
        // A check that passed is never shown as a warning.
        { name: 'clipping_samples', passed: true, warning: false },
      ],
    });
    expect(parsed.quality?.sections[1]).toMatchObject({ skipped: true });
    expect(parsed.files).toEqual({
      video: `/motion/${id}/video.mp4`,
      poster: null,
      transcript: `/motion/${id}/transcript.txt`,
      subtitles: { fa: { srt: `/motion/${id}/subtitles.fa.srt` } },
    });
    // Old servers send none of these fields.
    expect(parseMotionJob(job('done'))).toMatchObject({
      stage: '',
      audio: null,
      quality: null,
      files: null,
    });
    expect(parseMotionJob({ ...job('done'), audio: { mode: 'opera' } }).audio).toBeNull();
  });
  it('builds file URLs only from validated paths and checks text file types', async () => {
    expect(motionFileUrl('https://api.test', `/motion/${id}/subtitles.en.vtt`)).toBe(
      `https://api.test/motion/${id}/subtitles.en.vtt`,
    );
    expect(() => motionFileUrl('https://api.test', '//evil.example/x')).toThrow(
      MotionApiError,
    );
    const srt = new Response('1\n00:00:00,000 --> 00:00:01,000\nHi\n', {
      headers: { 'Content-Type': 'application/x-subrip; charset=utf-8' },
    });
    const blob = await fetchMotionFile('https://api.test/x.srt', 'srt', {
      fetchImpl: vi.fn().mockResolvedValue(srt),
    });
    expect(blob.size).toBeGreaterThan(0);
    await expect(
      fetchMotionFile('https://api.test/x.vtt', 'vtt', {
        fetchImpl: vi
          .fn()
          .mockResolvedValue(
            new Response('<html>', { headers: { 'Content-Type': 'text/html' } }),
          ),
      }),
    ).rejects.toThrow(MotionApiError);
  });
  it('aborts polling before requesting and rejects wrong download types', async () => {
    const controller = new AbortController();
    controller.abort();
    const fetchImpl = vi.fn();
    await expect(
      pollMotionJob('https://api.test', id, { fetchImpl, signal: controller.signal }),
    ).rejects.toMatchObject({ name: 'AbortError' });
    expect(fetchImpl).not.toHaveBeenCalled();
    await expect(
      fetchMotionFile('https://api.test/video', 'video', {
        fetchImpl: vi.fn().mockResolvedValue(response({})),
      }),
    ).rejects.toThrow(MotionApiError);
  });
});
