import { expect, test } from 'vitest';
import { spherePosition } from './logic';

test('places skill tags on the globe surface', () => {
  for (let index = 0; index < 20; index++) {
    const [x, y, z] = spherePosition(index, 20);
    expect(Math.hypot(x, y, z)).toBeCloseTo(2.35);
  }
});
