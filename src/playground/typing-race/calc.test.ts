import { expect, test } from 'vitest';
import { calcAccuracy, calcWpm } from './calc';

test('measures five-character words per minute and typing accuracy', () => {
  expect(calcWpm(50, 60_000)).toBe(10);
  expect(calcWpm(10, 0)).toBe(0);
  expect(calcAccuracy(9, 10)).toBe(90);
  expect(calcAccuracy(0, 0)).toBe(100);
});
