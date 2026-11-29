import { describe, expect, test, vi } from 'vitest';

import { ImageApiError, requestImage } from './imageApi';

describe('requestImage', () => {
  test('returns PNG bytes from the image endpoint', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      new Response('png bytes', {
        headers: { 'Content-Type': 'image/png' },
      }),
    );
    const result = await requestImage('https://art.example.com', 'storm over salt lake', {
      fetchImpl,
    });
    expect(result.size).toBe(9);
    const [url, init] = fetchImpl.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('https://art.example.com/image');
    expect(JSON.parse(String(init.body))).toEqual({ prompt: 'storm over salt lake' });
    expect(JSON.stringify(init.headers)).not.toMatch(/authorization|api[-_]?key/i);
  });

  test('does not substitute old or abstract art when image generation fails', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(new Response('{}', { status: 503 }));
    await expect(
      requestImage('https://art.example.com', 'storm', { fetchImpl }),
    ).rejects.toMatchObject({ status: 503 });
    await expect(requestImage('', 'storm')).rejects.toBeInstanceOf(ImageApiError);
  });

  test('accepts JPEG and WebP, since models do not always honour a PNG request', async () => {
    for (const type of ['image/jpeg', 'image/webp']) {
      const fetchImpl = vi
        .fn()
        .mockResolvedValue(new Response('img', { headers: { 'Content-Type': type } }));
      const result = await requestImage('https://art.example.com', 'storm', {
        fetchImpl,
      });
      expect(result.size).toBe(3);
    }
  });

  test('carries the proxy reason code when the image budget is used up', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'budget', code: 'image_quota' }), {
        status: 503,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    await expect(
      requestImage('https://art.example.com', 'storm', { fetchImpl }),
    ).rejects.toMatchObject({ status: 503, code: 'image_quota' });
  });

  test('rejects a successful response with no image', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      new Response('not an image', {
        headers: { 'Content-Type': 'text/plain' },
      }),
    );
    await expect(
      requestImage('https://art.example.com', 'storm', { fetchImpl }),
    ).rejects.toBeInstanceOf(ImageApiError);
  });
});
