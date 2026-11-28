import type {
  MotionAudioLanguage,
  MotionAudioMode,
  MotionSubtitleMode,
  MotionVoice,
} from './motionApi';

/** Soundtrack state and copy shared by MotionVideo and the soundtrack components. */

export type Bilingual = { en: string; fa: string };

export type SoundtrackChoice = {
  audioMode: MotionAudioMode;
  audioLanguage: MotionAudioLanguage;
  voice: MotionVoice;
  subtitles: MotionSubtitleMode;
};

export const DEFAULT_SOUNDTRACK: SoundtrackChoice = {
  audioMode: 'speech',
  audioLanguage: 'auto',
  voice: 'auto',
  subtitles: 'auto',
};

export const SUBTITLE_LABELS: Record<MotionSubtitleMode, Bilingual> = {
  auto: { en: 'Auto — AI decides', fa: 'خودکار — انتخاب هوش مصنوعی' },
  none: { en: 'None', fa: 'بدون زیرنویس' },
  original: { en: 'Original language', fa: 'زبان اصلی' },
  translation: { en: 'Translation', fa: 'ترجمه' },
  both: { en: 'Both languages', fa: 'هر دو زبان' },
};

/** Progress text for the server's `stage` while a job is in the directing status. */
export const STAGE_TEXT: Record<string, Bilingual> = {
  planning: {
    en: 'Writing the storyboard, script and motion…',
    fa: 'در حال نوشتن داستان‌برد، متن و طراحی حرکت…',
  },
  voice: { en: 'Recording the voice-over…', fa: 'در حال ضبط گویندگی…' },
  song: { en: 'Composing the song…', fa: 'در حال ساخت آهنگ…' },
  subtitles: {
    en: 'Transcribing and timing the subtitles…',
    fa: 'در حال پیاده‌سازی و زمان‌بندی زیرنویس…',
  },
  translation: { en: 'Translating the subtitles…', fa: 'در حال ترجمهٔ زیرنویس…' },
  captions: {
    en: 'Placing the subtitles on the video…',
    fa: 'در حال قرار دادن زیرنویس روی ویدیو…',
  },
};
