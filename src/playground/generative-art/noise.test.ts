import { expect, test } from 'vitest';
import { perlin2, seededRandom } from './noise';

test('reproduces an artwork random sequence from the same seed', () => {
  const a = seededRandom(42);
  const b = seededRandom(42);
  expect([a(), a(), a()]).toEqual([b(), b(), b()]);
  expect(perlin2(1.2, 3.4)).toBe(perlin2(1.2, 3.4));
});
