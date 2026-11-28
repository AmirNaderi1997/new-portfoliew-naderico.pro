import { afterEach, expect, test, vi } from 'vitest';
import { fetchGitHubData } from './api';

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});
test('aggregates repository languages and stars and caches within the session', async () => {
  const fetcher = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => [
      { name: 'one', language: 'Python', stargazers_count: 3 },
      { name: 'two', language: 'Python', stargazers_count: 2 },
    ],
  });
  vi.stubGlobal('fetch', fetcher);
  const first = await fetchGitHubData();
  const second = await fetchGitHubData();
  expect(first.languages.Python).toBe(2);
  expect(first.totalStars).toBe(5);
  expect(second.totalStars).toBe(5);
  expect(fetcher).toHaveBeenCalledTimes(2);
});
test('surfaces rate limits', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ status: 429, ok: false }));
  await expect(fetchGitHubData()).rejects.toThrow('rate limit');
});
