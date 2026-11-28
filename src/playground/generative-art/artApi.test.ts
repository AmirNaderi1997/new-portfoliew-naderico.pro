import { describe, expect, test, vi } from 'vitest';

import { normalizeBaseUrl, parseArtResponse, requestArt, resolveArt } from './artApi';
import { offlineArt, remixArt } from './params';

const VALID_PAYLOAD = {
  mode: 'director',
  art: {
    title_en: 'Salt Wind',
    title_fa: 'باد نمکین',
    palette: ['#264653', '#2a9d8f', '#e9c46a'],
    background: '#0b1d26',
    noise_scale: 0.004,
    particle_count: 1500,
    speed: 2.5,
    stroke: 'line',
    flow: 'wind',
    shapes: ['ring'],
    seed: 4242,
  },
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('resolveArt fallback', () => {
  test('uses the offline generator without any network call when no URL is set', async () => {
    const fetchImpl = vi.fn();
    const outcome = await resolveArt('', 'a desert', 'en', 77, { fetchImpl });
    expect(fetchImpl).not.toHaveBeenCalled();
    expect(outcome.source).toBe('offline');
    expect(outcome.note).toBe('unconfigured');
    expect(outcome.art.seed).toBe(77);
  });

  test('falls back with a note when the proxy is down', async () => {
    const fetchImpl = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'));
    const outcome = await resolveArt('https://art.example.com', 'a desert', 'en', 5, {
      fetchImpl,
    });
    expect(outcome.source).toBe('offline');
    expect(outcome.note).toBe('unavailable');
    expect(outcome.art).toEqual(offlineArt(5));
  });

  test('falls back on an upstream 503 from the proxy', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ detail: 'x' }, 503));
    const outcome = await resolveArt('https://art.example.com', 'a desert', 'en', 5, {
      fetchImpl,
    });
    expect(outcome.source).toBe('offline');
    expect(outcome.note).toBe('unavailable');
  });

  test('reports rate limiting distinctly', async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: 'slow down' }, 429));
    const outcome = await resolveArt('https://art.example.com', 'a desert', 'en', 5, {
      fetchImpl,
    });
    expect(outcome.source).toBe('offline');
    expect(outcome.note).toBe('rate_limited');
  });

  test('falls back when the proxy returns malformed JSON or an invalid shape', async () => {
    const malformed = vi
      .fn()
      .mockResolvedValue(new Response('not json', { status: 200 }));
    expect(
      (await resolveArt('https://a.test', 'x', 'en', 1, { fetchImpl: malformed })).source,
    ).toBe('offline');

    const invalid = vi
      .fn()
      .mockResolvedValue(
        jsonResponse({ art: { ...VALID_PAYLOAD.art, background: 'navy' } }),
      );
    expect(
      (await resolveArt('https://a.test', 'x', 'en', 1, { fetchImpl: invalid })).source,
    ).toBe('offline');
  });

  test('uses director output when the proxy answers well', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse(VALID_PAYLOAD));
    const outcome = await resolveArt('https://art.example.com/', 'salt lake', 'en', 1, {
      fetchImpl,
    });
    expect(outcome.source).toBe('director');
    expect(outcome.note).toBeUndefined();
    expect(outcome.art.titleEn).toBe('Salt Wind');
    expect(outcome.art.particleCount).toBe(1500);
    expect(outcome.art.flow).toBe('wind');
  });
});

describe('requestArt', () => {
  test('posts only the prompt, language and mode, with no credentials', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse(VALID_PAYLOAD));
    await requestArt('https://art.example.com', 'salt lake', 'fa', { fetchImpl });

    const [url, init] = fetchImpl.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('https://art.example.com/art');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({
      prompt: 'salt lake',
      lang: 'fa',
      mode: 'director',
    });
    expect(JSON.stringify(init.headers)).not.toMatch(/authorization|api[-_]?key/i);
  });
});

describe('parseArtResponse', () => {
  test('rejects out-of-range numbers and unknown shapes', () => {
    expect(parseArtResponse(VALID_PAYLOAD)).not.toBeNull();
    expect(
      parseArtResponse({ art: { ...VALID_PAYLOAD.art, particle_count: 10_000_000 } }),
    ).toBeNull();
    expect(
      parseArtResponse({ art: { ...VALID_PAYLOAD.art, shapes: ['star'] } }),
    ).toBeNull();
    expect(
      parseArtResponse({ art: { ...VALID_PAYLOAD.art, flow: 'spiral' } }),
    ).toBeNull();
    expect(
      parseArtResponse({ art: { ...VALID_PAYLOAD.art, flow: undefined } })?.flow,
    ).toBe('swirl');
    expect(
      parseArtResponse({ art: { ...VALID_PAYLOAD.art, palette: ['#fff'] } }),
    ).toBeNull();
    expect(parseArtResponse(null)).toBeNull();
  });
});

describe('helpers', () => {
  test('normalizeBaseUrl trims whitespace and trailing slashes', () => {
    expect(normalizeBaseUrl(' https://art.example.com/// ')).toBe(
      'https://art.example.com',
    );
    expect(normalizeBaseUrl(undefined)).toBe('');
  });

  test('uses the same-origin proxy when a public build contains a local API URL', () => {
    expect(normalizeBaseUrl('http://localhost:8788', 'naderico.pro')).toBe('/api');
    expect(normalizeBaseUrl('http://127.0.0.1:8788/api', 'naderico.pro')).toBe('/api');
    expect(normalizeBaseUrl('http://[::1]:8788/api', 'naderico.pro')).toBe('/api');
    expect(normalizeBaseUrl('http://localhost:8788', 'localhost')).toBe(
      'http://localhost:8788',
    );
    expect(normalizeBaseUrl('https://api.example.com/', 'naderico.pro')).toBe(
      'https://api.example.com',
    );
    expect(normalizeBaseUrl('/api/', 'naderico.pro')).toBe('/api');
  });

  test('remixArt keeps the artwork within engine limits', () => {
    const base = offlineArt(9);
    for (let i = 0; i < 20; i++) {
      const remixed = remixArt(base);
      expect(remixed.noiseScale).toBeGreaterThanOrEqual(0.001);
      expect(remixed.noiseScale).toBeLessThanOrEqual(0.01);
      expect(remixed.particleCount).toBeGreaterThanOrEqual(100);
      expect(remixed.particleCount).toBeLessThanOrEqual(5000);
      expect([...remixed.palette].sort()).toEqual([...base.palette].sort());
    }
  });
});

it('uses the same-origin API on the production domain without build variables', () => {
  expect(normalizeBaseUrl(undefined, 'naderico.pro')).toBe('/api');
  expect(normalizeBaseUrl(undefined, 'www.naderico.pro')).toBe('/api');
  expect(normalizeBaseUrl(undefined, 'localhost')).toBe('');
});
