import { afterEach, expect, test, vi } from 'vitest';
import { fetchCoins, sparklinePoints } from './api';

afterEach(() => vi.unstubAllGlobals());
test('builds sparkline points across the observed price range', () => {
  expect(sparklinePoints([2, 4, 2], 100, 32)).toBe('0.0,32.0 50.0,0.0 100.0,32.0');
  expect(sparklinePoints([2])).toBe('');
});
test('rejects API failures', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 429 }));
  await expect(fetchCoins()).rejects.toThrow('429');
});
