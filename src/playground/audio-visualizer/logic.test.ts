import { expect, test } from 'vitest';
import { amplitudes } from './logic';

test('normalizes analyser bytes for drawing', () => {
  expect(amplitudes(new Uint8Array([0, 255]))).toEqual([0, 1]);
});
