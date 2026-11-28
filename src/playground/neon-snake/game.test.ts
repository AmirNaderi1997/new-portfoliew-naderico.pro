import { expect, test } from 'vitest';
import { checkCollision, moveSnake, oppositeDirection } from './game';

test('moves beyond the edge and detects wall or self collision', () => {
  expect(
    moveSnake(
      [
        { x: 19, y: 2 },
        { x: 18, y: 2 },
      ],
      'right',
    ),
  ).toEqual([
    { x: 20, y: 2 },
    { x: 19, y: 2 },
  ]);
  expect(
    checkCollision([
      { x: 20, y: 2 },
      { x: 19, y: 2 },
    ]),
  ).toBe(true);
  expect(
    checkCollision([
      { x: 1, y: 1 },
      { x: 1, y: 1 },
    ]),
  ).toBe(true);
  expect(oppositeDirection('left')).toBe('right');
});
