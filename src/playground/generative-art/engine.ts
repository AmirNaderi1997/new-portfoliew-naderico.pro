import { perlin2, seededRandom } from './noise';
import type { ArtParams } from './params';

type Particle = { x: number; y: number; px: number; py: number; color: string };

export type Simulation = {
  /** Advance every particle one frame and draw it onto the canvas context. */
  step: () => void;
};

const TRAIL_ALPHA = 0.02;
const PARTICLE_ALPHA = 0.6;
const WRAP_JUMP = 50;

/** The director's flow choice changes the geometry, not just the colors. */
export function flowAngle(
  art: ArtParams,
  x: number,
  y: number,
  width: number,
  height: number,
): number {
  const noise = perlin2(x * art.noiseScale + art.seed, y * art.noiseScale + art.seed);
  if (art.flow === 'wind') {
    const direction = (art.seed % 4) * (Math.PI / 2);
    return direction + noise * 0.35 + Math.sin((x + y) * art.noiseScale * 2) * 0.2;
  }
  const centerX = width * (0.4 + ((art.seed % 17) / 17) * 0.2);
  const centerY = height * (0.4 + ((art.seed % 23) / 23) * 0.2);
  if (art.flow === 'orbit') {
    return Math.atan2(y - centerY, x - centerX) + Math.PI / 2 + noise * 0.3;
  }
  if (art.flow === 'burst') {
    return Math.atan2(y - centerY, x - centerX) + noise * 0.15;
  }
  return noise * Math.PI * 4;
}

/** Paints the background and any static shapes. Call once before stepping. */
export function paintBackground(
  ctx: CanvasRenderingContext2D,
  art: ArtParams,
  width: number,
  height: number,
): void {
  ctx.globalAlpha = 1;
  ctx.fillStyle = art.background;
  ctx.fillRect(0, 0, width, height);

  const random = seededRandom(art.seed ^ 0x5f3759df);
  const colorAt = () => art.palette[Math.floor(random() * art.palette.length)] ?? '#888';
  for (const shape of art.shapes) {
    const x = random() * width;
    const y = random() * height;
    const size = (0.08 + random() * 0.14) * Math.min(width, height);
    ctx.globalAlpha = 0.18;
    ctx.strokeStyle = colorAt();
    ctx.fillStyle = colorAt();
    ctx.lineWidth = 2;
    if (shape === 'circle') {
      ctx.beginPath();
      ctx.arc(x, y, size, 0, Math.PI * 2);
      ctx.fill();
    } else if (shape === 'ring') {
      ctx.beginPath();
      ctx.arc(x, y, size, 0, Math.PI * 2);
      ctx.stroke();
    } else {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(random() * Math.PI);
      ctx.fillRect(-size / 2, -size / 2, size, size);
      ctx.restore();
    }
  }
  ctx.globalAlpha = 1;
}

/**
 * Flow-field particle simulation. The same ArtParams always produce the same particle
 * starting positions and colors, so a seed reproduces an artwork.
 */
export function createSimulation(
  art: ArtParams,
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
): Simulation {
  const random = seededRandom(art.seed);
  const particles: Particle[] = Array.from({ length: art.particleCount }, () => {
    const x = random() * width;
    const y = random() * height;
    const color = art.palette[Math.floor(random() * art.palette.length)] ?? '#888';
    return { x, y, px: x, py: y, color };
  });

  return {
    step() {
      ctx.globalAlpha = TRAIL_ALPHA;
      ctx.fillStyle = art.background;
      ctx.fillRect(0, 0, width, height);
      ctx.globalAlpha = PARTICLE_ALPHA;
      ctx.lineWidth = 0.8;

      for (const p of particles) {
        const angle = flowAngle(art, p.x, p.y, width, height);
        p.px = p.x;
        p.py = p.y;
        p.x += Math.cos(angle) * art.speed;
        p.y += Math.sin(angle) * art.speed;

        if (p.x < 0) p.x = width;
        if (p.x > width) p.x = 0;
        if (p.y < 0) p.y = height;
        if (p.y > height) p.y = 0;

        ctx.fillStyle = p.color;
        ctx.strokeStyle = p.color;
        if (art.stroke === 'dot') {
          ctx.fillRect(p.x, p.y, 1.5, 1.5);
        } else if (Math.abs(p.x - p.px) < WRAP_JUMP && Math.abs(p.y - p.py) < WRAP_JUMP) {
          // Skip segments that wrap across the canvas edge; they would streak across it.
          ctx.beginPath();
          ctx.moveTo(p.px, p.py);
          ctx.lineTo(p.x, p.y);
          ctx.stroke();
        }
      }
      ctx.globalAlpha = 1;
    },
  };
}
