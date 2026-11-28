import { seededRandom } from './noise';

export type ShapeKind = 'circle' | 'ring' | 'square';
export type FlowKind = 'swirl' | 'wind' | 'orbit' | 'burst';

/** Everything the canvas engine needs to paint one artwork. Mirrors proxy/app/schemas.py. */
export type ArtParams = {
  titleEn: string;
  titleFa: string;
  palette: string[];
  background: string;
  noiseScale: number;
  particleCount: number;
  speed: number;
  stroke: 'dot' | 'line';
  flow: FlowKind;
  shapes: ShapeKind[];
  seed: number;
};

export const LIMITS = {
  noiseScale: { min: 0.001, max: 0.01 },
  particleCount: { min: 100, max: 5000 },
  speed: { min: 0.5, max: 5 },
  seed: { min: 0, max: 999_999 },
} as const;

const OFFLINE_PALETTES = [
  ['#ff6b6b', '#feca57', '#48dbfb', '#ff9ff3', '#54a0ff'],
  ['#00b894', '#00cec9', '#0984e3', '#6c5ce7', '#fd79a8'],
  ['#e17055', '#fdcb6e', '#55efc4', '#74b9ff', '#a29bfe'],
];
export const FLOWS: readonly FlowKind[] = ['swirl', 'wind', 'orbit', 'burst'];

export const PALETTE_COUNT = OFFLINE_PALETTES.length;

/** Deterministic artwork from a seed, used when the director proxy is unavailable. */
export function offlineArt(seed: number, paletteIndex?: number): ArtParams {
  const random = seededRandom(seed);
  const index = paletteIndex ?? Math.floor(random() * OFFLINE_PALETTES.length);
  const palette =
    OFFLINE_PALETTES[index % OFFLINE_PALETTES.length] ?? OFFLINE_PALETTES[0]!;
  return {
    titleEn: `Study ${seed}`,
    titleFa: `مطالعه ${seed}`,
    palette: [...palette],
    background: '#0a0a0a',
    noiseScale: 0.003,
    particleCount: 1000,
    speed: 2,
    stroke: 'dot',
    flow: FLOWS[seed % FLOWS.length] ?? 'swirl',
    shapes: [],
    seed,
  };
}

/** A new variation of an existing artwork, computed locally with no network call. */
export function remixArt(art: ArtParams): ArtParams {
  const random = seededRandom(art.seed + Math.floor(Date.now() % 100_000));
  const nudge = (value: number, min: number, max: number, spread: number) =>
    Math.min(max, Math.max(min, value * (1 + (random() * 2 - 1) * spread)));
  const palette = [...art.palette];
  for (let i = palette.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [palette[i], palette[j]] = [palette[j]!, palette[i]!];
  }
  return {
    ...art,
    palette,
    noiseScale: nudge(art.noiseScale, LIMITS.noiseScale.min, LIMITS.noiseScale.max, 0.3),
    particleCount: Math.round(
      nudge(art.particleCount, LIMITS.particleCount.min, LIMITS.particleCount.max, 0.25),
    ),
    speed: nudge(art.speed, LIMITS.speed.min, LIMITS.speed.max, 0.25),
    seed: Math.floor(random() * (LIMITS.seed.max + 1)),
  };
}

export function randomSeed(): number {
  return Math.floor(Math.random() * (LIMITS.seed.max + 1));
}
