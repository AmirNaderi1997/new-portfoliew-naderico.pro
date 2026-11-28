import { expect, test } from 'vitest';
import { scaleBox } from './logic';

test('scales model coordinates to a displayed video width', () => {
  expect(scaleBox([100, 50, 200, 100], 640, 320)).toEqual([50, 25, 100, 50]);
});
