export type Direction = 'up' | 'down' | 'left' | 'right';
export type Point = { x: number; y: number };

export const GRID = 20;
export const COLS = 20;
export const ROWS = 20;

export function moveSnake(snake: Point[], direction: Direction): Point[] {
  const head = snake[0]!;
  const next = { ...head };

  switch (direction) {
    case 'up':
      next.y -= 1;
      break;
    case 'down':
      next.y += 1;
      break;
    case 'left':
      next.x -= 1;
      break;
    case 'right':
      next.x += 1;
      break;
  }

  return [next, ...snake.slice(0, -1)];
}

export function checkCollision(snake: Point[]): boolean {
  const head = snake[0]!;
  const hitWall = head.x < 0 || head.x >= COLS || head.y < 0 || head.y >= ROWS;
  return hitWall || snake.slice(1).some((s) => s.x === head.x && s.y === head.y);
}

export function spawnFood(snake: Point[]): Point {
  let food: Point;
  do {
    food = {
      x: Math.floor(Math.random() * COLS),
      y: Math.floor(Math.random() * ROWS),
    };
  } while (snake.some((s) => s.x === food.x && s.y === food.y));
  return food;
}

export function oppositeDirection(d: Direction): Direction {
  const map: Record<Direction, Direction> = {
    up: 'down',
    down: 'up',
    left: 'right',
    right: 'left',
  };
  return map[d];
}
