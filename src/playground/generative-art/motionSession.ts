import {
  MOTION_API_URL,
  MOTION_CATEGORIES,
  MOTION_FORMATS,
  MOTION_MAX_PROMPT,
  MOTION_AUDIO_MODES,
  MOTION_AUDIO_LANGUAGES,
  MOTION_SUBTITLE_MODES,
  clampDuration,
  type MotionFormat,
  type MotionStyle,
  type MotionCategory,
} from './motionApi';
import { DEFAULT_SOUNDTRACK, type SoundtrackChoice } from './motionSoundtrackCopy';
import { voices } from '../audio-visualizer/voices';

export const MOTION_SESSION_KEY = 'portfolew:motion-session:v1';
export const GENERATOR_MODE_KEY = 'portfolew:generator-mode';
export type SavedMotionJob = { id: string; format: MotionFormat; prompt: string };
export type MotionDraft = {
  prompt: string;
  format: MotionFormat;
  duration: number;
  category: MotionCategory | 'auto';
  style: MotionStyle;
  soundtrack: SoundtrackChoice;
};
export type MotionSession = { draft: MotionDraft; job: SavedMotionJob | null };
const DEFAULT_DRAFT: MotionDraft = {
  prompt: '',
  format: 'reel',
  duration: MOTION_FORMATS.reel.defaultDuration,
  category: 'auto',
  style: 'auto',
  soundtrack: DEFAULT_SOUNDTRACK,
};
const formats = Object.keys(MOTION_FORMATS);
const styles = ['auto', 'kinetic', 'promo', 'quote', 'neon', 'minimal'];
const categories = ['auto', ...MOTION_CATEGORIES];
const voiceIds = ['auto', ...voices.map((voice) => voice.id)];

/** Store identifiers and controls only. The server remains the authority for job status/files. */
export function readMotionSession(): MotionSession {
  const fallback = { draft: { ...DEFAULT_DRAFT }, job: null };
  try {
    const raw: unknown = JSON.parse(
      window.localStorage.getItem(MOTION_SESSION_KEY) ?? 'null',
    );
    if (!raw || typeof raw !== 'object') return fallback;
    const saved = raw as Record<string, unknown>;
    if (saved.version !== 1 || saved.api !== MOTION_API_URL) return fallback;
    const value = saved.draft as Partial<MotionDraft> | undefined;
    if (
      !value ||
      !formats.includes(value.format ?? '') ||
      !styles.includes(value.style ?? '') ||
      !categories.includes(value.category ?? '') ||
      typeof value.prompt !== 'string' ||
      typeof value.duration !== 'number' ||
      !Number.isFinite(value.duration)
    )
      return fallback;
    const format = value.format as MotionFormat;
    const sound = value.soundtrack;
    const soundtrack =
      sound &&
      MOTION_AUDIO_MODES.includes(sound.audioMode) &&
      MOTION_AUDIO_LANGUAGES.includes(sound.audioLanguage) &&
      voiceIds.includes(sound.voice) &&
      MOTION_SUBTITLE_MODES.includes(sound.subtitles)
        ? sound
        : DEFAULT_SOUNDTRACK;
    const draft: MotionDraft = {
      prompt: value.prompt.slice(0, MOTION_MAX_PROMPT),
      format,
      duration: clampDuration(format, value.duration),
      category: value.category as MotionDraft['category'],
      style: value.style as MotionStyle,
      soundtrack,
    };
    const job = saved.job as SavedMotionJob | undefined;
    return {
      draft,
      job:
        job &&
        /^[0-9a-f]{32}$/.test(job.id) &&
        formats.includes(job.format) &&
        typeof job.prompt === 'string'
          ? {
              id: job.id,
              format: job.format,
              prompt: job.prompt.slice(0, MOTION_MAX_PROMPT),
            }
          : null,
    };
  } catch {
    return fallback;
  }
}

export function writeMotionSession(session: MotionSession): void {
  try {
    window.localStorage.setItem(
      MOTION_SESSION_KEY,
      JSON.stringify({ version: 1, api: MOTION_API_URL, ...session }),
    );
  } catch {
    /* Generation still works when storage is full or disabled. */
  }
}

export function readGeneratorMode(): 'image' | 'motion' {
  try {
    return window.localStorage.getItem(GENERATOR_MODE_KEY) === 'motion'
      ? 'motion'
      : 'image';
  } catch {
    return 'image';
  }
}
export function writeGeneratorMode(mode: 'image' | 'motion'): void {
  try {
    window.localStorage.setItem(GENERATOR_MODE_KEY, mode);
  } catch {
    /* Optional preference. */
  }
}
