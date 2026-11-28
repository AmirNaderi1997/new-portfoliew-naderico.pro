import { FLOWS, LIMITS, offlineArt, type ArtParams, type ShapeKind } from './params';

/**
 * Client for the art proxy (proxy/). The browser only ever talks to the proxy URL in
 * VITE_ART_API_URL. Nothing secret is available to this code, by design.
 */

export type ArtNote = 'unconfigured' | 'unavailable' | 'rate_limited';

export type ArtOutcome = {
  art: ArtParams;
  source: 'director' | 'offline';
  /** Why the offline generator was used. Absent when the director produced the art. */
  note?: ArtNote;
};

export type ArtLang = 'en' | 'fa';

const SHAPES: readonly ShapeKind[] = ['circle', 'ring', 'square'];
const HEX = /^#[0-9a-fA-F]{6}$/;
const TIMEOUT_MS = 30_000;

export class ArtApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null) {
    super(message);
    this.name = 'ArtApiError';
    this.status = status;
  }
}

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

function isLoopbackHost(hostname: string): boolean {
  const host = hostname.toLowerCase();
  return (
    host === 'localhost' ||
    host.endsWith('.localhost') ||
    host === '[::1]' ||
    host === '0.0.0.0' ||
    /^127(?:\.\d{1,3}){3}$/.test(host)
  );
}

export function normalizeBaseUrl(
  raw: string | undefined,
  pageHostname = typeof window === 'undefined' ? '' : window.location.hostname,
): string {
  const base = (raw ?? '').trim().replace(/\/+$/, '');
  if (!base)
    return ['naderico.pro', 'www.naderico.pro'].includes(pageHostname) ? '/api' : '';
  if (!pageHostname || isLoopbackHost(pageHostname)) return base;

  // A build made with a local .env must still reach the public site's proxy.
  try {
    const apiHostname = new URL(base, 'https://placeholder.invalid').hostname;
    if (isLoopbackHost(apiHostname)) return '/api';
  } catch {
    // Keep the configured value so the request reports its normal network error.
  }
  return base;
}

/** Proxy base URL from the build environment. Empty means the offline generator only. */
export const ART_API_URL = normalizeBaseUrl(
  import.meta.env.VITE_PLAYGROUND_API_URL || import.meta.env.VITE_ART_API_URL,
);

/** Map the proxy's snake_case JSON to ArtParams, rejecting anything malformed. */
export function parseArtResponse(data: unknown): ArtParams | null {
  if (typeof data !== 'object' || data === null) return null;
  const art = (data as { art?: unknown }).art;
  if (typeof art !== 'object' || art === null) return null;
  const a = art as Record<string, unknown>;

  const str = (v: unknown, max: number) =>
    typeof v === 'string' && v.trim().length > 0 && v.length <= max ? v : null;
  const num = (v: unknown, min: number, max: number) =>
    typeof v === 'number' && Number.isFinite(v) && v >= min && v <= max ? v : null;
  const hex = (v: unknown) => (typeof v === 'string' && HEX.test(v) ? v : null);

  const titleEn = str(a.title_en, 60);
  const titleFa = str(a.title_fa, 60);
  const background = hex(a.background);
  const noiseScale = num(a.noise_scale, LIMITS.noiseScale.min, LIMITS.noiseScale.max);
  const particleCount = num(
    a.particle_count,
    LIMITS.particleCount.min,
    LIMITS.particleCount.max,
  );
  const speed = num(a.speed, LIMITS.speed.min, LIMITS.speed.max);
  const seed = num(a.seed, LIMITS.seed.min, LIMITS.seed.max);
  const stroke = a.stroke === 'dot' || a.stroke === 'line' ? a.stroke : null;
  // Older deployed proxies omit flow; keep those responses usable during rollout.
  const flow = a.flow === undefined ? 'swirl' : FLOWS.find((kind) => kind === a.flow);

  if (!Array.isArray(a.palette) || a.palette.length < 3 || a.palette.length > 6)
    return null;
  const palette = a.palette.map(hex);
  if (palette.some((c) => c === null)) return null;

  if (!Array.isArray(a.shapes) || a.shapes.length > 3) return null;
  const shapes = a.shapes.filter((s): s is ShapeKind => SHAPES.includes(s as ShapeKind));
  if (shapes.length !== a.shapes.length) return null;

  if (
    titleEn === null ||
    titleFa === null ||
    background === null ||
    noiseScale === null ||
    particleCount === null ||
    speed === null ||
    seed === null ||
    stroke === null ||
    flow === undefined
  ) {
    return null;
  }

  return {
    titleEn,
    titleFa,
    palette: palette as string[],
    background,
    noiseScale,
    particleCount: Math.round(particleCount),
    speed,
    stroke,
    flow,
    shapes,
    seed: Math.round(seed),
  };
}

/** Call the proxy once. Throws ArtApiError on any failure. */
export async function requestArt(
  baseUrl: string,
  prompt: string,
  lang: ArtLang,
  options: { fetchImpl?: FetchLike; signal?: AbortSignal } = {},
): Promise<ArtParams> {
  const fetchImpl: FetchLike = options.fetchImpl ?? ((input, init) => fetch(input, init));
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  const onAbort = () => controller.abort();
  options.signal?.addEventListener('abort', onAbort);

  try {
    const response = await fetchImpl(`${baseUrl}/art`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt, lang, mode: 'director' }),
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new ArtApiError(`art proxy responded ${response.status}`, response.status);
    }
    const art = parseArtResponse(await response.json());
    if (!art) throw new ArtApiError('art proxy returned an invalid payload', null);
    return art;
  } catch (error) {
    if (error instanceof ArtApiError) throw error;
    throw new ArtApiError('art proxy is unreachable', null);
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', onAbort);
  }
}

/**
 * Generate artwork, or fall back to the offline generator. Never throws, so the page
 * always has something to paint and GitHub Pages never breaks.
 */
export async function resolveArt(
  baseUrl: string,
  prompt: string,
  lang: ArtLang,
  seed: number,
  options: { fetchImpl?: FetchLike; signal?: AbortSignal } = {},
): Promise<ArtOutcome> {
  if (!baseUrl) {
    return { art: offlineArt(seed), source: 'offline', note: 'unconfigured' };
  }
  try {
    const art = await requestArt(baseUrl, prompt, lang, options);
    return { art, source: 'director' };
  } catch (error) {
    if (options.signal?.aborted) throw error;
    const rateLimited = error instanceof ArtApiError && error.status === 429;
    return {
      art: offlineArt(seed),
      source: 'offline',
      note: rateLimited ? 'rate_limited' : 'unavailable',
    };
  }
}
