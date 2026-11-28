import { useCallback, useEffect, useRef, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import {
  moveSnake,
  checkCollision,
  spawnFood,
  oppositeDirection,
  GRID,
  COLS,
  ROWS,
} from './game';
import type { Direction, Point } from './game';

const reducedMotion =
  typeof window !== 'undefined' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const INITIAL_SNAKE: Point[] = [
  { x: 10, y: 10 },
  { x: 9, y: 10 },
  { x: 8, y: 10 },
];

export default function NeonSnake() {
  const { language } = useLanguage();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [score, setScore] = useState(0);
  const [highScore, setHighScore] = useState(() => {
    try {
      return Number(localStorage.getItem('snake-high') ?? 0);
    } catch {
      return 0;
    }
  });
  const [gameOver, setGameOver] = useState(false);
  const [paused, setPaused] = useState(true);

  const snakeRef = useRef<Point[]>([...INITIAL_SNAKE]);
  const dirRef = useRef<Direction>('right');
  const foodRef = useRef<Point>(spawnFood(INITIAL_SNAKE));
  const intervalRef = useRef(0);
  const touchStart = useRef<{ x: number; y: number } | null>(null);

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d')!;
    const w = COLS * GRID;
    const h = ROWS * GRID;
    canvas.width = w;
    canvas.height = h;

    ctx.fillStyle = '#0a0a0a';
    ctx.fillRect(0, 0, w, h);

    const glow = !reducedMotion;

    if (glow) {
      ctx.shadowColor = '#0f0';
      ctx.shadowBlur = 12;
    }
    for (const seg of snakeRef.current) {
      ctx.fillStyle = '#0f0';
      ctx.fillRect(seg.x * GRID + 1, seg.y * GRID + 1, GRID - 2, GRID - 2);
    }

    if (glow) {
      ctx.shadowColor = '#f0f';
      ctx.shadowBlur = 12;
    }
    const food = foodRef.current;
    ctx.fillStyle = '#f0f';
    ctx.fillRect(food.x * GRID + 2, food.y * GRID + 2, GRID - 4, GRID - 4);
    ctx.shadowBlur = 0;
  }, []);

  const tick = useCallback(() => {
    const snake = moveSnake(snakeRef.current, dirRef.current);
    const head = snake[0]!;

    if (checkCollision(snake)) {
      setGameOver(true);
      clearInterval(intervalRef.current);
      return;
    }

    if (head.x === foodRef.current.x && head.y === foodRef.current.y) {
      snake.push(snakeRef.current[snakeRef.current.length - 1]!);
      foodRef.current = spawnFood(snake);
      setScore((s) => {
        const next = s + 1;
        setHighScore((h) => {
          const newHigh = Math.max(h, next);
          try {
            localStorage.setItem('snake-high', String(newHigh));
          } catch {
            /* */
          }
          return newHigh;
        });
        return next;
      });
    }

    snakeRef.current = snake;
    draw();
  }, [draw]);

  const start = useCallback(() => {
    snakeRef.current = [...INITIAL_SNAKE];
    dirRef.current = 'right';
    foodRef.current = spawnFood(INITIAL_SNAKE);
    setScore(0);
    setGameOver(false);
    setPaused(false);
    clearInterval(intervalRef.current);
    intervalRef.current = window.setInterval(tick, 120);
    draw();
  }, [tick, draw]);

  useEffect(() => {
    draw();
    return () => clearInterval(intervalRef.current);
  }, [draw]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (paused || gameOver) return;
      const map: Record<string, Direction> = {
        ArrowUp: 'up',
        ArrowDown: 'down',
        ArrowLeft: 'left',
        ArrowRight: 'right',
        w: 'up',
        s: 'down',
        a: 'left',
        d: 'right',
      };
      const dir = map[e.key];
      if (dir && dir !== oppositeDirection(dirRef.current)) {
        dirRef.current = dir;
        e.preventDefault();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [paused, gameOver]);

  const handleTouchStart = (e: React.TouchEvent) => {
    const t = e.touches[0]!;
    touchStart.current = { x: t.clientX, y: t.clientY };
  };

  const handleTouchEnd = (e: React.TouchEvent) => {
    if (!touchStart.current) return;
    const t = e.changedTouches[0]!;
    const dx = t.clientX - touchStart.current.x;
    const dy = t.clientY - touchStart.current.y;
    if (Math.abs(dx) < 20 && Math.abs(dy) < 20) return;
    let dir: Direction;
    if (Math.abs(dx) > Math.abs(dy)) {
      dir = dx > 0 ? 'right' : 'left';
    } else {
      dir = dy > 0 ? 'down' : 'up';
    }
    if (dir !== oppositeDirection(dirRef.current)) {
      dirRef.current = dir;
    }
  };

  return (
    <div className="flex flex-col items-center gap-4">
      <div className="flex gap-6 text-sm">
        <span>
          {language === 'fa' ? 'امتیاز:' : 'Score:'} <strong>{score}</strong>
        </span>
        <span>
          {language === 'fa' ? 'رکورد:' : 'High:'} <strong>{highScore}</strong>
        </span>
      </div>

      <canvas
        ref={canvasRef}
        className="rounded-lg border border-border-subtle"
        width={COLS * GRID}
        height={ROWS * GRID}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        style={{ touchAction: 'none', maxWidth: '100%' }}
      />

      {(paused || gameOver) && (
        <div className="flex flex-col items-center gap-3">
          {gameOver && (
            <p role="status" className="text-sm font-semibold text-fg">
              {language === 'fa' ? 'باختی!' : 'Game over! You lost.'}
            </p>
          )}
          <button
            type="button"
            onClick={start}
            className="rounded-lg bg-accent px-6 py-2 text-sm font-semibold text-accent-contrast hover:bg-accent-hover"
          >
            {gameOver
              ? language === 'fa'
                ? 'بازی مجدد'
                : 'Play Again'
              : language === 'fa'
                ? 'شروع بازی'
                : 'Start Game'}
          </button>
        </div>
      )}

      <p className="text-xs text-fg-subtle">
        {language === 'fa' ? 'کلیدهای جهتی یا سوایپ' : 'Arrow keys or swipe to control'}
      </p>
    </div>
  );
}
