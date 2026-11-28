import { voices } from '../audio-visualizer/voices';
import type {
  MotionAudio,
  MotionAudioLanguage,
  MotionAudioMode,
  MotionLang,
  MotionQuality,
  MotionSubtitleMode,
  MotionVoice,
} from './motionApi';
import {
  SUBTITLE_LABELS,
  type Bilingual,
  type SoundtrackChoice,
} from './motionSoundtrackCopy';

/**
 * Soundtrack controls and results for the motion video generator: audio mode, spoken
 * language, voice and subtitle choice; then the plan the AI picked and the quality report.
 * Voice is the safe default for customer-facing videos; the remaining controls let the
 * server choose language, voice and subtitles from the prompt.
 */

const AUDIO_OPTIONS: { value: MotionAudioMode; label: Bilingual }[] = [
  { value: 'auto', label: { en: 'Auto', fa: 'خودکار' } },
  { value: 'speech', label: { en: 'Voice', fa: 'گویندگی' } },
  { value: 'song', label: { en: 'Song', fa: 'آهنگ' } },
  { value: 'none', label: { en: 'Silent', fa: 'بی‌صدا' } },
];

const LANGUAGE_OPTIONS: { value: MotionAudioLanguage; label: Bilingual }[] = [
  { value: 'auto', label: { en: 'Auto', fa: 'خودکار' } },
  { value: 'fa', label: { en: 'FA', fa: 'فارسی' } },
  { value: 'en', label: { en: 'EN', fa: 'انگلیسی' } },
];

const LANGUAGE_NAMES: Record<MotionLang, Bilingual> = {
  fa: { en: 'Persian', fa: 'فارسی' },
  en: { en: 'English', fa: 'انگلیسی' },
};

const GENDER: Record<'female' | 'male', Bilingual> = {
  female: { en: 'female', fa: 'زن' },
  male: { en: 'male', fa: 'مرد' },
};

const TONES: Record<string, Bilingual> = {
  Warm: { en: 'Warm', fa: 'گرم' },
  Gentle: { en: 'Gentle', fa: 'ملایم' },
  Informative: { en: 'Informative', fa: 'آموزنده' },
  Firm: { en: 'Firm', fa: 'محکم' },
  Soft: { en: 'Soft', fa: 'نرم' },
};

const MODE_NAMES: Record<'speech' | 'song' | 'none', Bilingual> = {
  speech: { en: 'Voice-over', fa: 'گویندگی' },
  song: { en: 'Song', fa: 'آهنگ' },
  none: { en: 'Silent', fa: 'بی‌صدا' },
};

const NOTES: Record<string, Bilingual> = {
  song_fell_back_to_speech: {
    en: 'The song did not pass the quality check, so this video uses a voice-over instead.',
    fa: 'آهنگ از بررسی کیفیت رد شد؛ برای همین این ویدیو به‌جای آهنگ گویندگی دارد.',
  },
  speech_limit: {
    en: "Today's speech limit has been reached, so this video is silent.",
    fa: 'سقف امروز صدا پر شده است؛ برای همین این ویدیو بی‌صداست.',
  },
  audio_unavailable: {
    en: 'Audio is not available right now, so this video is silent.',
    fa: 'صدا در حال حاضر در دسترس نیست؛ برای همین این ویدیو بی‌صداست.',
  },
};

const SECTION_NAMES: Record<string, Bilingual> = {
  voice: { en: 'Voice', fa: 'صدا' },
  song: { en: 'Song', fa: 'آهنگ' },
  translation: { en: 'Translation', fa: 'ترجمه' },
  subtitles: { en: 'Subtitles', fa: 'زیرنویس' },
  captions: { en: 'Burned-in subtitles', fa: 'زیرنویس روی ویدیو' },
  file: { en: 'Final file', fa: 'فایل نهایی' },
  audio: { en: 'Audio', fa: 'صدا' },
};

// What a warning means for the viewer. A warning never failed the video.
const WARNINGS: Record<string, Bilingual> = {
  speech_coverage: {
    en: 'The voice-over is shorter than usual for this video length, so parts of the video are silent.',
    fa: 'گویندگی برای طول این ویدیو کوتاه‌تر از معمول است و بخش‌هایی از ویدیو بی‌صداست.',
  },
  tts_clipping: {
    en: 'The raw voice recording had a few clipped peaks; the final mix was checked and is clean.',
    fa: 'صدای خام گوینده چند قله‌ی بریده داشت؛ صدای نهایی بررسی شد و سالم است.',
  },
};

type Props = {
  value: SoundtrackChoice;
  onChange: (next: SoundtrackChoice) => void;
  language: MotionLang;
  optionClass: (active: boolean) => string;
};

export function SoundtrackControls({ value, onChange, language, optionClass }: Props) {
  const t = (en: string, fa: string) => (language === 'fa' ? fa : en);
  const silent = value.audioMode === 'none';
  const shownVoices = voices.filter(
    (voice) => value.audioLanguage === 'auto' || voice.locale === value.audioLanguage,
  );

  const setLanguage = (audioLanguage: MotionAudioLanguage) => {
    // A voice belongs to one language: picking the other language resets it to Auto.
    const keeps = voices.some(
      (voice) =>
        voice.id === value.voice &&
        (audioLanguage === 'auto' || voice.locale === audioLanguage),
    );
    onChange({ ...value, audioLanguage, voice: keeps ? value.voice : 'auto' });
  };

  return (
    <fieldset className="flex flex-col gap-3 rounded-lg border border-border-subtle p-3">
      <legend className="px-1 text-sm font-semibold">
        {t('Sound and subtitles', 'صدا و زیرنویس')}
      </legend>

      <div className="flex flex-col gap-2" role="group" aria-label={t('Audio', 'صدا')}>
        <span className="text-sm font-semibold">{t('Audio', 'صدا')}</span>
        <div className="flex flex-wrap gap-2">
          {AUDIO_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={value.audioMode === option.value}
              onClick={() => onChange({ ...value, audioMode: option.value })}
              className={optionClass(value.audioMode === option.value)}
            >
              {option.label[language]}
            </button>
          ))}
        </div>
      </div>

      <div
        className="flex flex-col gap-2"
        role="group"
        aria-label={t('Spoken language', 'زبان صدا')}
      >
        <span className="text-sm font-semibold">{t('Spoken language', 'زبان صدا')}</span>
        <div className="flex flex-wrap gap-2">
          {LANGUAGE_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              disabled={silent}
              aria-pressed={value.audioLanguage === option.value}
              onClick={() => setLanguage(option.value)}
              className={`${optionClass(value.audioLanguage === option.value)} disabled:opacity-50`}
            >
              {option.label[language]}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex min-w-0 flex-col gap-2 text-sm font-semibold">
          {t('Voice', 'گوینده')}
          <select
            value={value.voice}
            disabled={silent}
            onChange={(event) =>
              onChange({ ...value, voice: event.target.value as MotionVoice })
            }
            className="w-full min-w-0 rounded-lg border border-border-subtle bg-surface px-3 py-2 font-normal disabled:opacity-50"
          >
            <option value="auto">
              {t('Auto — matches the language and tone', 'خودکار — متناسب با زبان و لحن')}
            </option>
            {shownVoices.map((voice) => (
              <option key={voice.id} value={voice.id}>
                {voice.id} · {LANGUAGE_NAMES[voice.locale][language]} ·{' '}
                {GENDER[voice.gender][language]} ·{' '}
                {TONES[voice.tone]?.[language] ?? voice.tone}
              </option>
            ))}
          </select>
        </label>

        <label className="flex min-w-0 flex-col gap-2 text-sm font-semibold">
          {t('Subtitles', 'زیرنویس')}
          <select
            value={value.subtitles}
            disabled={silent}
            onChange={(event) =>
              onChange({ ...value, subtitles: event.target.value as MotionSubtitleMode })
            }
            className="w-full min-w-0 rounded-lg border border-border-subtle bg-surface px-3 py-2 font-normal disabled:opacity-50"
          >
            {(Object.keys(SUBTITLE_LABELS) as MotionSubtitleMode[]).map((mode) => (
              <option key={mode} value={mode}>
                {SUBTITLE_LABELS[mode][language]}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className="text-xs text-fg-subtle">
        {t(
          'Auto lets the AI choose a voice-over, a song or silence from your prompt. Subtitle files in Persian and English come with every video that has sound.',
          'در حالت خودکار، هوش مصنوعی از روی متن شما گویندگی، آهنگ یا بی‌صدا بودن را انتخاب می‌کند. هر ویدیوی صدادار با فایل زیرنویس فارسی و انگلیسی همراه است.',
        )}
      </p>
    </fieldset>
  );
}

export function SoundtrackPlan({
  audio,
  language,
}: {
  audio: MotionAudio;
  language: MotionLang;
}) {
  const t = (en: string, fa: string) => (language === 'fa' ? fa : en);
  const chosen = (field: string) =>
    audio.userSet.includes(field)
      ? t('your choice', 'انتخاب شما')
      : t('AI', 'هوش مصنوعی');
  const used = audio.modeUsed || audio.mode;
  const note = NOTES[audio.note];
  return (
    <div
      className="flex flex-col gap-1 rounded-lg border border-border-subtle p-3 text-sm"
      aria-live="polite"
      data-testid="soundtrack-plan"
    >
      <p className="font-semibold">
        {t('Soundtrack', 'صدا')}: {MODE_NAMES[used][language]}
        {used !== 'none' && (
          <>
            {' '}
            · {LANGUAGE_NAMES[audio.language][language]}
            {audio.voice && used === 'speech' && ` · ${audio.voice}`}
          </>
        )}{' '}
        <span className="font-normal text-fg-subtle">({chosen('audio_mode')})</span>
      </p>
      {used !== 'none' && (
        <p>
          {t('Subtitles', 'زیرنویس')}: {SUBTITLE_LABELS[audio.subtitles][language]}{' '}
          <span className="text-fg-subtle">({chosen('subtitles')})</span>
        </p>
      )}
      {audio.musicModel && used === 'song' && (
        <p className="text-fg-subtle">
          {t('Sung by a music model', 'خوانده‌شده با مدل موسیقی')}:{' '}
          <span dir="ltr">{audio.musicModel}</span>
        </p>
      )}
      {audio.reason && (
        <p dir="auto" className="text-fg-subtle">
          {audio.reason}
        </p>
      )}
      {note && (
        <p role="note" className="font-semibold">
          {note[language]}
        </p>
      )}
    </div>
  );
}

export function QualityBadge({
  quality,
  language,
}: {
  quality: MotionQuality;
  language: MotionLang;
}) {
  const t = (en: string, fa: string) => (language === 'fa' ? fa : en);
  const shown = quality.sections.filter((section) => !section.skipped);
  const warned = quality.passed && shown.some((s) => s.checks.some((c) => c.warning));
  const mark = (check: { passed: boolean; warning: boolean }) =>
    check.passed
      ? { icon: '✓', label: t('passed', 'قبول') }
      : check.warning
        ? { icon: 'ⓘ', label: t('warning', 'هشدار') }
        : { icon: '✗', label: t('failed', 'رد') };
  return (
    <details className="rounded-lg border border-border-subtle p-3 text-sm">
      <summary className="cursor-pointer font-semibold">
        <span
          className={`me-2 inline-block rounded-full px-2 py-0.5 text-xs ${
            quality.passed
              ? 'bg-accent text-accent-contrast'
              : 'border border-border-strong bg-surface'
          }`}
        >
          {!quality.passed
            ? t('Quality check failed', 'بررسی کیفیت رد شد')
            : warned
              ? t('Quality checks passed, with notes', 'بررسی کیفیت تأیید شد، با توضیح')
              : t('Quality checks passed', 'بررسی کیفیت تأیید شد')}
        </span>
        {t('Details', 'جزئیات')}
      </summary>
      <div className="mt-2 flex flex-col gap-3">
        {shown.map((section) => (
          <div key={section.name}>
            <p className="font-semibold">
              {SECTION_NAMES[section.name]?.[language] ?? section.name}:{' '}
              {section.passed ? '✓' : '✗'}
              {section.attempts > 1 && ` · ${t('repaired once', 'یک بار اصلاح شد')}`}
              {!section.gating &&
                ` · ${t('replaced by a voice-over', 'با گویندگی جایگزین شد')}`}
            </p>
            <ul className="ms-4 list-disc text-xs text-fg-subtle">
              {section.checks.map((check) => (
                <li key={check.name}>
                  <span aria-label={mark(check).label}>{mark(check).icon}</span>{' '}
                  <span dir="ltr">
                    {check.name}: {check.value}
                    {check.limit && ` (${check.limit})`}
                  </span>
                  {check.warning && WARNINGS[check.name] && (
                    <span dir="auto" className="block">
                      {WARNINGS[check.name]?.[language]}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </details>
  );
}
