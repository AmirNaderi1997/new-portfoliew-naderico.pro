import { voices, type VoiceId } from '../audio-visualizer/voices';
import { ART_API_URL } from './artApi';

/**
 * Client for the motion video endpoints of the art proxy (proxy/app/motion.py): queue a job,
 * poll its status, then fetch the MP4 and poster. It shares the base URL with the image
 * client, and nothing secret is available here, by design.
 */

export const MOTION_API_URL = ART_API_URL;

export const MOTION_CATEGORIES = [
  'product_promo',
  'educational',
  'quote',
  'event',
  'data',
  'brand',
  'typography',
  'general',
] as const;
export type MotionCategory = (typeof MOTION_CATEGORIES)[number];

export type MotionFormat = 'reel' | 'story' | 'post' | 'square';
export type MotionStyle = 'auto' | 'kinetic' | 'promo' | 'quote' | 'neon' | 'minimal';
export type MotionLang = 'en' | 'fa';
export type MotionStatus =
  'queued' | 'directing' | 'rendering' | 'done' | 'failed' | 'expired';

/** Mirrors proxy/app/motion_models.py FORMATS. The server enforces the limits again. */
export const MOTION_FORMATS: Record<
  MotionFormat,
  {
    width: number;
    height: number;
    defaultDuration: number;
    maxDuration: number;
    /** CSS aspect-ratio value. */
    ratio: string;
  }
> = {
  reel: {
    width: 1080,
    height: 1920,
    defaultDuration: 10,
    maxDuration: 30,
    ratio: '9 / 16',
  },
  story: {
    width: 1080,
    height: 1920,
    defaultDuration: 8,
    maxDuration: 15,
    ratio: '9 / 16',
  },
  post: {
    width: 1080,
    height: 1350,
    defaultDuration: 8,
    maxDuration: 30,
    ratio: '4 / 5',
  },
  square: {
    width: 1080,
    height: 1080,
    defaultDuration: 8,
    maxDuration: 30,
    ratio: '1 / 1',
  },
};

export const MOTION_MIN_DURATION = 3;
export const MOTION_MAX_PROMPT = 400;

export type MotionAudioMode = 'auto' | 'speech' | 'song' | 'none';
export type MotionAudioLanguage = 'auto' | MotionLang;
export type MotionSubtitleMode = 'auto' | 'none' | 'original' | 'translation' | 'both';
export type MotionVoice = 'auto' | VoiceId;

export const MOTION_AUDIO_MODES: readonly MotionAudioMode[] = [
  'auto',
  'speech',
  'song',
  'none',
];
export const MOTION_AUDIO_LANGUAGES: readonly MotionAudioLanguage[] = [
  'auto',
  'fa',
  'en',
];
export const MOTION_SUBTITLE_MODES: readonly MotionSubtitleMode[] = [
  'auto',
  'none',
  'original',
  'translation',
  'both',
];
const VOICE_IDS = voices.map((voice) => voice.id) as readonly VoiceId[];

export type MotionRequest = {
  prompt: string;
  lang: MotionLang;
  format: MotionFormat;
  duration: number;
  style: MotionStyle;
  category?: MotionCategory | 'auto';
  /** Soundtrack choices. Omitted (or 'auto') lets the AI decide from the prompt. */
  audioMode?: MotionAudioMode;
  voice?: MotionVoice;
  audioLanguage?: MotionAudioLanguage;
  subtitles?: MotionSubtitleMode;
};

/** The soundtrack the server planned (AI choice merged with the user's overrides). */
export type MotionAudio = {
  mode: 'speech' | 'song' | 'none';
  /** What was actually delivered; '' while it is not produced yet. */
  modeUsed: 'speech' | 'song' | 'none' | '';
  language: MotionLang;
  voice: VoiceId | null;
  voiceGender: 'female' | 'male';
  tone: string;
  subtitles: Exclude<MotionSubtitleMode, 'auto'>;
  reason: string;
  userSet: string[];
  musicModel: string;
  timingMethod: string;
  note: string;
};

export type MotionQualityCheck = {
  name: string;
  passed: boolean;
  /** A soft check that did not pass: shown as a note, it never failed the video. */
  warning: boolean;
  value: string;
  limit: string;
  detail: string;
};

export type MotionQualitySection = {
  name: string;
  passed: boolean;
  skipped: boolean;
  /** false when a rejected attempt was replaced (a song that fell back to a voice-over). */
  gating: boolean;
  attempts: number;
  note: string;
  checks: MotionQualityCheck[];
};

export type MotionQuality = { passed: boolean; sections: MotionQualitySection[] };

export type MotionSubtitleFiles = Partial<
  Record<MotionLang, { srt?: string; vtt?: string }>
>;

export type MotionFiles = {
  video: string | null;
  poster: string | null;
  transcript: string | null;
  subtitles: MotionSubtitleFiles;
};

export type MotionJob = {
  id: string;
  status: MotionStatus;
  /** 0..1 */
  progress: number;
  format: MotionFormat | null;
  duration: number | null;
  category: MotionCategory | null;
  categoryReason: string;
  categoryConfidence: number;
  title: string;
  error: string | null;
  /** Finer progress label: planning, voice, song, subtitles, translation, captions, rendering. */
  stage: string;
  audio: MotionAudio | null;
  quality: MotionQuality | null;
  files: MotionFiles | null;
};

export type MotionErrorKind =
  | 'unconfigured'
  | 'rate_limited'
  | 'timeout'
  | 'credit_limit'
  | 'quality'
  | 'unavailable'
  | 'failed';

export class MotionApiError extends Error {
  readonly status: number | null;
  /** Machine code the proxy puts in error bodies: rate_limited, unconfigured, unavailable… */
  readonly code: string | null;

  constructor(message: string, status: number | null = null, code: string | null = null) {
    super(message);
    this.name = 'MotionApiError';
    this.status = status;
    this.code = code;
  }
}

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;
type CallOptions = {
  fetchImpl?: FetchLike | undefined;
  signal?: AbortSignal | undefined;
};

const STATUSES: readonly MotionStatus[] = [
  'queued',
  'directing',
  'rendering',
  'done',
  'failed',
  'expired',
];
const FORMATS = Object.keys(MOTION_FORMATS) as MotionFormat[];
const JOB_ID = /^[0-9a-f]{32}$/;
const REQUEST_TIMEOUT_MS = 30_000;
const MAX_VIDEO_BYTES = 40 * 1000 * 1000;
const MAX_POSTER_BYTES = 8 * 1000 * 1000;
const MAX_TEXT_BYTES = 1000 * 1000;

/** Convert the proxy's generic code to safe, specific UI copy without exposing details. */
export function motionErrorKind(error: unknown, baseUrl: string): MotionErrorKind {
  if (!baseUrl) return 'unconfigured';
  if (error instanceof MotionApiError) {
    if (error.status === 429 || error.code === 'rate_limited') return 'rate_limited';
    if (error.code === 'unconfigured') return 'unconfigured';
    if (error.code === 'timeout') return 'timeout';
    if (error.code === 'credit_limit') return 'credit_limit';
    if (error.code === 'quality') return 'quality';
    if (error.code === 'failed') return 'failed';
  }
  return 'unavailable';
}

function withTimeout(signal?: AbortSignal): { signal: AbortSignal; done: () => void } {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const onAbort = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener('abort', onAbort);
  return {
    signal: controller.signal,
    done: () => {
      clearTimeout(timer);
      signal?.removeEventListener('abort', onAbort);
    },
  };
}

async function errorFrom(response: Response): Promise<MotionApiError> {
  let code: string | null = null;
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'code' in body) {
      const value = (body as { code: unknown }).code;
      if (typeof value === 'string') code = value;
    }
  } catch {
    // The body is optional; the status alone is enough.
  }
  return new MotionApiError(
    `motion proxy responded ${response.status}`,
    response.status,
    code,
  );
}

async function request(
  url: string,
  init: RequestInit,
  { fetchImpl, signal }: CallOptions,
): Promise<Response> {
  const guard = withTimeout(signal);
  try {
    const response = await (fetchImpl ?? fetch)(url, { ...init, signal: guard.signal });
    if (!response.ok) throw await errorFrom(response);
    return response;
  } catch (error) {
    if (error instanceof MotionApiError) throw error;
    throw new MotionApiError('motion proxy is unreachable');
  } finally {
    guard.done();
  }
}

const str = (value: unknown, max = 400): string =>
  typeof value === 'string' ? value.slice(0, max) : '';

const asRecord = (value: unknown): Record<string, unknown> | null =>
  value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;

const display = (value: unknown): string => {
  if (typeof value === 'string') return value.slice(0, 120);
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (Array.isArray(value)) return value.map(display).join(', ').slice(0, 120);
  return '';
};

function parseAudio(value: unknown): MotionAudio | null {
  const record = asRecord(value);
  if (!record) return null;
  const modes = ['speech', 'song', 'none'] as const;
  const mode = modes.find((m) => m === record.mode);
  const language = (['fa', 'en'] as const).find((l) => l === record.language);
  if (!mode || !language) return null;
  const subtitles = (['none', 'original', 'translation', 'both'] as const).find(
    (s) => s === record.subtitles,
  );
  const voice = VOICE_IDS.find((id) => id === record.voice) ?? null;
  return {
    mode,
    modeUsed: modes.find((m) => m === record.mode_used) ?? '',
    language,
    voice,
    voiceGender: record.voice_gender === 'male' ? 'male' : 'female',
    tone: str(record.tone, 80),
    subtitles: subtitles ?? 'none',
    reason: str(record.reason, 240),
    userSet: Array.isArray(record.user_set)
      ? record.user_set.filter((x): x is string => typeof x === 'string')
      : [],
    musicModel: str(record.music_model, 80),
    timingMethod: str(record.timing_method, 40),
    note: str(record.note, 60),
  };
}

function parseQuality(value: unknown): MotionQuality | null {
  const record = asRecord(value);
  const sections = asRecord(record?.sections);
  if (!record || !sections) return null;
  return {
    passed: record.passed === true,
    sections: Object.entries(sections).flatMap(([name, raw]) => {
      const section = asRecord(raw);
      if (!section) return [];
      const checks = Array.isArray(section.checks) ? section.checks : [];
      return [
        {
          name: name.slice(0, 40),
          passed: section.passed === true,
          skipped: section.skipped === true,
          gating: section.gating !== false,
          attempts: typeof section.attempts === 'number' ? section.attempts : 0,
          note: str(section.note, 200),
          checks: checks.flatMap((rawCheck) => {
            const check = asRecord(rawCheck);
            if (!check || typeof check.name !== 'string') return [];
            return [
              {
                name: check.name.slice(0, 60),
                passed: check.passed === true,
                warning: check.warning === true && check.passed !== true,
                value: display(check.value),
                limit: str(check.limit, 60),
                detail: str(check.detail, 200),
              },
            ];
          }),
        },
      ];
    }),
  };
}

// Only these server paths are ever turned into URLs: nothing else in a status body is trusted.
const FILE_PATH =
  /^\/motion\/[0-9a-f]{32}\/(?:video\.mp4|poster\.png|transcript\.txt|subtitles\.(?:fa|en)\.(?:srt|vtt))$/;
const path = (value: unknown): string | null =>
  typeof value === 'string' && FILE_PATH.test(value) ? value : null;

function parseFiles(value: unknown): MotionFiles | null {
  const record = asRecord(value);
  if (!record) return null;
  const subtitles: MotionSubtitleFiles = {};
  const raw = asRecord(record.subtitles);
  for (const lang of ['fa', 'en'] as const) {
    const entry = asRecord(raw?.[lang]);
    const srt = path(entry?.srt);
    const vtt = path(entry?.vtt);
    if (srt || vtt) subtitles[lang] = { ...(srt && { srt }), ...(vtt && { vtt }) };
  }
  return {
    video: path(record.video),
    poster: path(record.poster),
    transcript: path(record.transcript),
    subtitles,
  };
}

/** Parse and validate a job status body. Throws on anything the UI could not trust. */
export function parseMotionJob(value: unknown): MotionJob {
  if (!value || typeof value !== 'object') throw new MotionApiError('invalid job');
  const record = value as Record<string, unknown>;
  const { id, status, progress, format, duration, title, error } = record;
  if (typeof id !== 'string' || !JOB_ID.test(id))
    throw new MotionApiError('invalid job id');
  if (typeof status !== 'string' || !STATUSES.includes(status as MotionStatus)) {
    throw new MotionApiError('invalid job status');
  }
  return {
    id,
    category: MOTION_CATEGORIES.includes(record.category as MotionCategory)
      ? (record.category as MotionCategory)
      : null,
    categoryReason:
      typeof record.category_reason === 'string' ? record.category_reason : '',
    categoryConfidence:
      typeof record.category_confidence === 'number' &&
      Number.isFinite(record.category_confidence)
        ? Math.max(0, Math.min(1, record.category_confidence))
        : 0,
    status: status as MotionStatus,
    progress:
      typeof progress === 'number' && Number.isFinite(progress)
        ? Math.min(1, Math.max(0, progress))
        : 0,
    format: FORMATS.includes(format as MotionFormat) ? (format as MotionFormat) : null,
    duration: typeof duration === 'number' ? duration : null,
    title: typeof title === 'string' ? title : '',
    error: typeof error === 'string' && error ? error : null,
    stage: str(record.stage, 40),
    audio: parseAudio(record.audio),
    quality: parseQuality(record.quality),
    files: parseFiles(record.files),
  };
}

export function clampDuration(format: MotionFormat, seconds: number): number {
  const { maxDuration } = MOTION_FORMATS[format];
  return Math.min(maxDuration, Math.max(MOTION_MIN_DURATION, Math.round(seconds)));
}

/** Queue a render. Resolves with the job id; the work happens on the server. */
export async function createMotionJob(
  baseUrl: string,
  body: MotionRequest,
  options: CallOptions = {},
): Promise<string> {
  if (!baseUrl) throw new MotionApiError('motion proxy is not configured');
  const { audioMode, voice, audioLanguage, subtitles, ...rest } = body;
  const response = await request(
    `${baseUrl}/motion`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...rest,
        duration: clampDuration(body.format, body.duration),
        // Only send what the user chose; the server treats missing fields as auto.
        ...(audioMode && audioMode !== 'auto' && { audio_mode: audioMode }),
        ...(voice && voice !== 'auto' && { voice }),
        ...(audioLanguage && audioLanguage !== 'auto' && { language: audioLanguage }),
        ...(subtitles && subtitles !== 'auto' && { subtitles }),
      }),
    },
    options,
  );
  let parsed: unknown;
  try {
    parsed = await response.json();
  } catch {
    throw new MotionApiError('motion proxy returned an unexpected response');
  }
  const id = (parsed as { id?: unknown } | null)?.id;
  if (typeof id !== 'string' || !JOB_ID.test(id)) {
    throw new MotionApiError('motion proxy returned an invalid job');
  }
  return id;
}

export async function getMotionJob(
  baseUrl: string,
  id: string,
  options: CallOptions = {},
): Promise<MotionJob> {
  if (!baseUrl) throw new MotionApiError('motion proxy is not configured');
  const response = await request(`${baseUrl}/motion/${id}`, { method: 'GET' }, options);
  let parsed: unknown;
  try {
    parsed = await response.json();
  } catch {
    throw new MotionApiError('motion proxy returned an unexpected response');
  }
  return parseMotionJob(parsed);
}

export const motionVideoUrl = (baseUrl: string, id: string) =>
  `${baseUrl}/motion/${id}/video.mp4`;
export const motionPosterUrl = (baseUrl: string, id: string) =>
  `${baseUrl}/motion/${id}/poster.png`;
/** A validated server path (from MotionFiles) as a full URL. */
export const motionFileUrl = (baseUrl: string, filePath: string) => {
  if (!FILE_PATH.test(filePath)) throw new MotionApiError('invalid file path');
  return `${baseUrl}${filePath}`;
};

type PollOptions = CallOptions & {
  onUpdate?: (job: MotionJob) => void;
  intervalMs?: number;
  /** Give up after this long in total. The director and the render both take minutes. */
  timeoutMs?: number;
  /** Injectable for tests. */
  sleep?: (ms: number, signal?: AbortSignal) => Promise<void>;
};

const defaultSleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('aborted', 'AbortError'));
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException('aborted', 'AbortError'));
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, ms);
    signal?.addEventListener('abort', onAbort, { once: true });
  });

/**
 * Poll until the job is done. Rejects with a MotionApiError when it fails or expires, and
 * with an AbortError when the caller aborts. A few transient network errors are tolerated.
 */
export async function pollMotionJob(
  baseUrl: string,
  id: string,
  {
    onUpdate,
    intervalMs = 2000,
    timeoutMs = 20 * 60_000,
    sleep = defaultSleep,
    fetchImpl,
    signal,
  }: PollOptions = {},
): Promise<MotionJob> {
  const started = Date.now();
  let transientErrors = 0;
  for (;;) {
    if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
    let job: MotionJob | null = null;
    try {
      job = await getMotionJob(baseUrl, id, { fetchImpl, signal });
    } catch (error) {
      if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
      const retryable =
        error instanceof MotionApiError && (error.status === null || error.status >= 500);
      if (!retryable || ++transientErrors > 3) throw error;
    }
    if (job) {
      transientErrors = 0;
      onUpdate?.(job);
      if (job.status === 'done') return job;
      if (job.status === 'failed' || job.status === 'expired') {
        throw new MotionApiError(
          `motion job ${job.status}`,
          null,
          job.error ?? job.status,
        );
      }
    }
    if (Date.now() - started > timeoutMs)
      throw new MotionApiError('motion job timed out', null, 'timeout');
    await sleep(intervalMs, signal);
  }
}

export type MotionFileKind = 'video' | 'poster' | 'srt' | 'vtt' | 'transcript';

const FILE_TYPES: Record<MotionFileKind, { type: string; limit: number }> = {
  video: { type: 'video/mp4', limit: MAX_VIDEO_BYTES },
  poster: { type: 'image/png', limit: MAX_POSTER_BYTES },
  srt: { type: 'application/x-subrip', limit: MAX_TEXT_BYTES },
  vtt: { type: 'text/vtt', limit: MAX_TEXT_BYTES },
  transcript: { type: 'text/plain', limit: MAX_TEXT_BYTES },
};

/** Fetch a finished file as a Blob so it can be saved with a filename, even cross-origin. */
export async function fetchMotionFile(
  url: string,
  kind: MotionFileKind,
  options: CallOptions = {},
): Promise<Blob> {
  const response = await request(url, { method: 'GET' }, options);
  const { type: expected, limit } = FILE_TYPES[kind];
  if (!response.headers.get('content-type')?.startsWith(expected)) {
    throw new MotionApiError('motion proxy returned an unexpected format');
  }
  const blob = await response.blob();
  if (blob.size === 0 || blob.size > limit) {
    throw new MotionApiError('motion proxy returned an invalid file');
  }
  return blob;
}
