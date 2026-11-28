import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import {
  MOTION_API_URL,
  MotionApiError,
  MOTION_CATEGORIES,
  type MotionCategory,
  MOTION_FORMATS,
  MOTION_MAX_PROMPT,
  MOTION_MIN_DURATION,
  clampDuration,
  createMotionJob,
  fetchMotionFile,
  motionErrorKind,
  motionFileUrl,
  motionPosterUrl,
  motionVideoUrl,
  pollMotionJob,
  type MotionErrorKind,
  type MotionFileKind,
  type MotionFiles,
  type MotionFormat,
  type MotionJob,
  type MotionLang,
  type MotionStyle,
} from './motionApi';
import { QualityBadge, SoundtrackControls, SoundtrackPlan } from './MotionSoundtrack';
import { STAGE_TEXT, type SoundtrackChoice } from './motionSoundtrackCopy';

import {
  readMotionSession,
  writeMotionSession,
  type SavedMotionJob,
} from './motionSession';

type Bilingual = { en: string; fa: string };

const FORMAT_OPTIONS: { value: MotionFormat; label: Bilingual }[] = [
  { value: 'reel', label: { en: 'Reel', fa: 'ریلز' } },
  { value: 'story', label: { en: 'Story', fa: 'استوری' } },
  { value: 'post', label: { en: 'Post 4:5', fa: 'پست ۴:۵' } },
  { value: 'square', label: { en: 'Post 1:1', fa: 'پست ۱:۱' } },
];

const STYLE_OPTIONS: { value: MotionStyle; label: Bilingual }[] = [
  { value: 'auto', label: { en: 'Auto', fa: 'خودکار' } },
  { value: 'kinetic', label: { en: 'Kinetic typography', fa: 'تایپوگرافی پویا' } },
  { value: 'promo', label: { en: 'Product promo', fa: 'تبلیغ محصول' } },
  { value: 'quote', label: { en: 'Quote card', fa: 'کارت نقل‌قول' } },
  { value: 'neon', label: { en: 'Neon / glitch', fa: 'نئون / گلیچ' } },
  { value: 'minimal', label: { en: 'Minimal', fa: 'مینیمال' } },
];

const CATEGORY_LABELS: Record<MotionCategory, Bilingual> = {
  product_promo: { en: 'Product / service promo', fa: 'تبلیغ محصول / خدمات' },
  educational: { en: 'Tips / explainer', fa: 'آموزشی / توضیحی' },
  quote: { en: 'Quote', fa: 'نقل‌قول' },
  event: { en: 'Event / countdown', fa: 'رویداد / شمارش معکوس' },
  data: { en: 'Data / comparison', fa: 'داده / مقایسه' },
  brand: { en: 'Brand reveal', fa: 'معرفی برند' },
  typography: { en: 'Kinetic typography', fa: 'تایپوگرافی پویا' },
  general: { en: 'General motion graphic', fa: 'موشن گرافیک عمومی' },
};

const EXAMPLES = {
  en: [
    'Launch teaser for a specialty coffee roaster, warm browns, 20% off the first bag',
    'A calm quote about slowing down, set in serif type over a misty mountain',
    'Neon countdown to a night market opening this Friday',
    'Three quick tips for better sleep, bold kinetic type',
  ],
  fa: [
    'تیزر معرفی یک کافه تخصصی قهوه با رنگ‌های گرم و ۲۰٪ تخفیف خرید اول',
    'نقل‌قولی آرام درباره آهسته رفتن، با تایپ سریف روی مه کوهستان',
    'شمارش معکوس نئونی برای افتتاح شب‌بازار این جمعه',
    'سه نکته سریع برای خواب بهتر با تایپوگرافی پرانرژی',
  ],
};

const ERRORS: Record<MotionErrorKind | 'expired', Bilingual> = {
  expired: {
    en: 'This saved video has expired or is no longer available. You can generate a new one from your saved prompt.',
    fa: 'این ویدیوی ذخیره‌شده منقضی شده یا دیگر در دسترس نیست. می‌توانید با متن ذخیره‌شده ویدیوی تازه‌ای بسازید.',
  },
  unconfigured: {
    en: 'Video generation is not connected to this site yet.',
    fa: 'ساخت ویدیو هنوز به این سایت متصل نشده است.',
  },
  rate_limited: {
    en: "Today's video limit has been reached. Please try again tomorrow.",
    fa: 'سقف ساخت ویدیوی امروز پر شده است. لطفاً فردا دوباره تلاش کنید.',
  },
  timeout: {
    en: 'The render took too long. Please try again.',
    fa: 'رندر ویدیو بیش از حد طول کشید. لطفاً دوباره تلاش کنید.',
  },
  credit_limit: {
    en: 'This video hit its cost limit. Please try again.',
    fa: 'هزینهٔ این ویدیو به سقف مجاز رسید. لطفاً دوباره تلاش کنید.',
  },
  quality: {
    en: "The video didn't pass its quality checks. Please try again.",
    fa: 'ویدیو بررسی‌های کیفیت را با موفقیت پشت سر نگذاشت. لطفاً دوباره تلاش کنید.',
  },
  unavailable: {
    en: 'An AI service was unavailable. Please try again.',
    fa: 'یکی از سرویس‌های هوش مصنوعی در دسترس نبود. لطفاً دوباره تلاش کنید.',
  },
  failed: {
    en: 'Something went wrong on our side. Please try again.',
    fa: 'مشکلی از سمت ما پیش آمد. لطفاً دوباره تلاش کنید.',
  },
};

type Result = {
  id: string;
  title: string;
  format: MotionFormat;
  prompt: string;
  files: MotionFiles | null;
};

type Download = {
  key: string;
  kind: MotionFileKind;
  path: string;
  filename: string;
  label: Bilingual;
};

const LANG_LABEL: Record<MotionLang, Bilingual> = {
  en: { en: 'English', fa: 'انگلیسی' },
  fa: { en: 'Persian', fa: 'فارسی' },
};

/** The extra files of a finished job (subtitles in both languages and the transcript). */
function extraDownloads(result: Result): Download[] {
  const files = result.files;
  if (!files) return [];
  const stem = `portfolew-${result.format}-${result.id.slice(0, 8)}`;
  const list: Download[] = [];
  for (const lang of ['fa', 'en'] as const) {
    for (const ext of ['srt', 'vtt'] as const) {
      const path = files.subtitles[lang]?.[ext];
      if (path)
        list.push({
          key: `${ext}-${lang}`,
          kind: ext,
          path,
          filename: `${stem}.${lang}.${ext}`,
          label: {
            en: `${LANG_LABEL[lang].en} subtitles (${ext.toUpperCase()})`,
            fa: `زیرنویس ${LANG_LABEL[lang].fa} (${ext.toUpperCase()})`,
          },
        });
    }
  }
  if (files.transcript)
    list.push({
      key: 'transcript',
      kind: 'transcript',
      path: files.transcript,
      filename: `${stem}.transcript.txt`,
      label: { en: 'Transcript', fa: 'متن گفتار' },
    });
  return list;
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export default function MotionVideo({
  pollIntervalMs = 2000,
}: {
  pollIntervalMs?: number;
}) {
  const { language } = useLanguage();
  const t = (en: string, fa: string) => (language === 'fa' ? fa : en);
  const number = useMemo(
    () => new Intl.NumberFormat(language === 'fa' ? 'fa-IR' : 'en-US'),
    [language],
  );
  const abortRef = useRef<AbortController | null>(null);

  const [saved] = useState(readMotionSession);
  const [retainedJob, setRetainedJob] = useState<SavedMotionJob | null>(saved.job);
  const [resumeAttempt, setResumeAttempt] = useState(0);
  const [prompt, setPrompt] = useState(saved.draft.prompt);
  const [format, setFormat] = useState<MotionFormat>(saved.draft.format);
  const [duration, setDuration] = useState(saved.draft.duration);
  const [category, setCategory] = useState<MotionCategory | 'auto'>(saved.draft.category);
  const [style, setStyle] = useState<MotionStyle>(saved.draft.style);
  const [soundtrack, setSoundtrack] = useState<SoundtrackChoice>(saved.draft.soundtrack);
  const [job, setJob] = useState<MotionJob | null>(null);
  const [busy, setBusy] = useState(Boolean(saved.job));
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<MotionErrorKind | 'expired' | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);

  useEffect(() => () => abortRef.current?.abort(), []);

  useEffect(() => {
    writeMotionSession({
      draft: { prompt, format, duration, category, style, soundtrack },
      job: retainedJob,
    });
  }, [prompt, format, duration, category, style, soundtrack, retainedJob]);

  // Reconnect using GET only. Refreshing never submits or pays for another job.
  useEffect(() => {
    if (!retainedJob) return;
    const controller = new AbortController();
    abortRef.current?.abort();
    abortRef.current = controller;
    let terminal = false;
    const reconnect = async () => {
      setBusy(true);
      setError(null);
      try {
        const done = await pollMotionJob(MOTION_API_URL, retainedJob.id, {
          signal: controller.signal,
          intervalMs: pollIntervalMs,
          onUpdate: (next) => {
            if (controller.signal.aborted) return;
            terminal = ['done', 'failed', 'expired'].includes(next.status);
            setJob(next);
          },
        });
        if (!controller.signal.aborted)
          setResult({
            ...retainedJob,
            title: done.title,
            format: done.format ?? retainedJob.format,
            files: done.files,
          });
      } catch (cause) {
        if (controller.signal.aborted) return;
        const expired =
          cause instanceof MotionApiError &&
          (cause.status === 404 || cause.status === 410 || cause.code === 'expired');
        setError(expired ? 'expired' : motionErrorKind(cause, MOTION_API_URL));
        if (terminal || expired) setRetainedJob(null);
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          setBusy(false);
        }
      }
    };
    void reconnect();
    return () => controller.abort();
  }, [retainedJob, resumeAttempt, pollIntervalMs]);

  const spec = MOTION_FORMATS[format];

  const pickFormat = (next: MotionFormat) => {
    setFormat(next);
    setDuration(MOTION_FORMATS[next].defaultDuration);
  };

  const generate = useCallback(
    async (text: string) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      setBusy(true);
      setError(null);
      setResult(null);
      setSaveFailed(false);
      setJob(null);
      setRetainedJob(null);
      try {
        const id = await createMotionJob(
          MOTION_API_URL,
          {
            prompt: text,
            lang: language,
            format,
            duration,
            style,
            category,
            audioMode: soundtrack.audioMode,
            audioLanguage: soundtrack.audioLanguage,
            voice: soundtrack.voice,
            subtitles: soundtrack.subtitles,
          },
          { signal: controller.signal },
        );
        if (controller.signal.aborted) return;
        const pending = { id, format, prompt: text };
        // Save immediately after POST, before waiting for the first status response.
        writeMotionSession({
          draft: { prompt: text, format, duration, style, category, soundtrack },
          job: pending,
        });
        setRetainedJob(pending);
      } catch (cause) {
        if (controller.signal.aborted) return;
        setError(motionErrorKind(cause, MOTION_API_URL));
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          setBusy(false);
        }
      }
    },
    [language, format, duration, style, category, soundtrack],
  );

  const save = async (
    key: string,
    kind: MotionFileKind,
    url: string,
    filename: string,
  ) => {
    if (saving) return;
    setSaving(key);
    setSaveFailed(false);
    try {
      saveBlob(await fetchMotionFile(url, kind), filename);
    } catch {
      setSaveFailed(true);
    } finally {
      setSaving(null);
    }
  };

  const download = (kind: 'video' | 'poster') => {
    if (!result) return;
    const url =
      kind === 'video'
        ? motionVideoUrl(MOTION_API_URL, result.id)
        : motionPosterUrl(MOTION_API_URL, result.id);
    void save(
      kind,
      kind,
      url,
      `portfolew-${result.format}-${result.id.slice(0, 8)}.${kind === 'video' ? 'mp4' : 'png'}`,
    );
  };

  const status = job?.status ?? 'queued';
  const percent = Math.round((job?.progress ?? 0) * 100);
  const stageText =
    status === 'rendering'
      ? t(
          `Rendering the frames… ${number.format(percent)}%`,
          `در حال رندر فریم‌ها… ${number.format(percent)}٪`,
        )
      : status === 'directing'
        ? (STAGE_TEXT[job?.stage ?? '']?.[language] ??
          t(
            'Writing the storyboard and motion…',
            'در حال نوشتن داستان‌برد و طراحی حرکت…',
          ))
        : t('Waiting for a free render slot…', 'در انتظار نوبت رندر…');
  const extras = result ? extraDownloads(result) : [];

  const resultSpec = result ? MOTION_FORMATS[result.format] : spec;
  const optionClass = (active: boolean) =>
    `rounded-lg border px-3 py-1.5 text-sm font-semibold ${
      active
        ? 'border-transparent bg-accent text-accent-contrast'
        : 'border-border-subtle bg-surface hover:bg-surface-hover'
    }`;

  return (
    <div className="flex flex-col gap-4">
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          const text = prompt.trim();
          if (!busy && text.length >= 3) void generate(text);
        }}
      >
        <label className="flex flex-col gap-2 text-sm font-semibold">
          {t('Describe the video you want', 'ویدیویی را که می‌خواهید توصیف کنید')}
          <textarea
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            maxLength={MOTION_MAX_PROMPT}
            rows={3}
            dir={language === 'fa' ? 'rtl' : 'ltr'}
            placeholder={t(
              'e.g. launch teaser for a coffee roaster, bold type, 20% off',
              'مثلاً تیزر معرفی یک کافه قهوه با تایپ درشت و ۲۰٪ تخفیف',
            )}
            className="rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm font-normal"
          />
        </label>

        <div className="flex flex-wrap gap-2 text-xs">
          {EXAMPLES[language].map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => setPrompt(example)}
              className="rounded-full border border-border-subtle px-3 py-1 hover:bg-surface-hover"
            >
              {example}
            </button>
          ))}
        </div>

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-semibold">{t('Format', 'قالب')}</legend>
          <div className="flex flex-wrap gap-2">
            {FORMAT_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={format === option.value}
                onClick={() => pickFormat(option.value)}
                className={optionClass(format === option.value)}
              >
                {option.label[language]}
              </button>
            ))}
          </div>
          <p className="text-xs text-fg-subtle">
            {number.format(spec.width)}×{number.format(spec.height)} ·{' '}
            {t('MP4 for Instagram, 30 fps', 'MP4 مخصوص اینستاگرام، ۳۰ فریم بر ثانیه')}
          </p>
        </fieldset>

        <label className="flex flex-col gap-2 text-sm font-semibold">
          <span>
            {t('Duration', 'مدت')}: {number.format(duration)} {t('s', 'ثانیه')}
          </span>
          <input
            type="range"
            min={MOTION_MIN_DURATION}
            max={spec.maxDuration}
            step={1}
            value={duration}
            onChange={(event) =>
              setDuration(clampDuration(format, Number(event.target.value)))
            }
            className="w-full"
          />
        </label>

        <label className="flex flex-col gap-2 text-sm font-semibold">
          {t('Video category', 'دسته‌بندی ویدیو')}
          <select
            value={category}
            onChange={(event) =>
              setCategory(event.target.value as MotionCategory | 'auto')
            }
            className="rounded-lg border border-border-subtle bg-surface px-3 py-2"
          >
            <option value="auto">
              {t('Auto — recognize my prompt', 'خودکار — تشخیص از متن من')}
            </option>
            {MOTION_CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {CATEGORY_LABELS[value][language]}
              </option>
            ))}
          </select>
          <span className="text-xs font-normal text-fg-subtle">
            {t(
              'AI identifies the purpose and chooses a matching storyboard. You can override the category.',
              'هوش مصنوعی هدف متن را تشخیص می‌دهد و داستان‌برد متناسب می‌سازد. می‌توانید دسته‌بندی را خودتان انتخاب کنید.',
            )}
          </span>
        </label>

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-semibold">{t('Style', 'سبک')}</legend>
          <div className="flex flex-wrap gap-2">
            {STYLE_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={style === option.value}
                onClick={() => setStyle(option.value)}
                className={optionClass(style === option.value)}
              >
                {option.label[language]}
              </button>
            ))}
          </div>
        </fieldset>

        <SoundtrackControls
          value={soundtrack}
          onChange={setSoundtrack}
          language={language}
          optionClass={optionClass}
        />

        <div className="flex flex-wrap gap-2">
          <button
            type="submit"
            disabled={busy || prompt.trim().length < 3}
            aria-busy={busy}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast hover:bg-accent-hover disabled:opacity-60"
          >
            {busy
              ? t('Generating video…', 'در حال ساخت ویدیو…')
              : t('Generate video', 'ساخت ویدیو')}
          </button>
          {retainedJob && error && !busy && (
            <button
              type="button"
              onClick={() => setResumeAttempt((value) => value + 1)}
              className="rounded-lg border border-border-strong px-4 py-2 text-sm font-semibold"
            >
              {t('Reconnect to saved video', 'اتصال دوباره به ویدیوی ذخیره‌شده')}
            </button>
          )}
          {result && !busy && (
            <>
              <button
                type="button"
                onClick={() => void download('video')}
                disabled={saving !== null}
                className="rounded-lg border border-border-strong bg-surface px-4 py-2 text-sm font-semibold hover:bg-surface-hover disabled:opacity-60"
              >
                {t('Download MP4', 'دانلود MP4')}
              </button>
              <button
                type="button"
                onClick={() => void download('poster')}
                disabled={saving !== null}
                className="rounded-lg border border-border-strong bg-surface px-4 py-2 text-sm font-semibold hover:bg-surface-hover disabled:opacity-60"
              >
                {t('Download poster', 'دانلود پوستر')}
              </button>
            </>
          )}
        </div>
        {result && !busy && extras.length > 0 && (
          <div
            className="flex flex-wrap gap-2"
            role="group"
            aria-label={t('Subtitle and transcript files', 'فایل‌های زیرنویس و متن')}
          >
            {extras.map((file) => (
              <button
                key={file.key}
                type="button"
                onClick={() =>
                  void save(
                    file.key,
                    file.kind,
                    motionFileUrl(MOTION_API_URL, file.path),
                    file.filename,
                  )
                }
                disabled={saving !== null}
                className="rounded-lg border border-border-subtle bg-surface px-3 py-1.5 text-xs font-semibold hover:bg-surface-hover disabled:opacity-60"
              >
                {file.label[language]}
              </button>
            ))}
          </div>
        )}
      </form>

      {job?.category && job.categoryReason && (
        <div
          className="rounded-lg border border-border-subtle p-3 text-sm"
          aria-live="polite"
        >
          <p className="font-semibold">
            {t('Video category', 'دسته‌بندی ویدیو')}:{' '}
            {CATEGORY_LABELS[job.category][language]}
          </p>
          <p dir="auto" className="text-fg-subtle">
            {job.categoryReason}
          </p>
          {job.categoryConfidence < 0.6 && (
            <p>
              {t(
                'The brief is ambiguous. Add details or choose a category for a more specific result.',
                'هدف متن روشن نیست. جزئیات بیشتری بنویسید یا دسته‌بندی را انتخاب کنید.',
              )}
            </p>
          )}
        </div>
      )}
      {job?.audio && <SoundtrackPlan audio={job.audio} language={language} />}
      {job?.quality && (job.status === 'done' || job.status === 'failed') && (
        <QualityBadge quality={job.quality} language={language} />
      )}
      {busy && (
        <div className="flex flex-col gap-2" role="status">
          <p className="text-sm text-fg-subtle">{stageText}</p>
          <progress
            max={100}
            value={percent}
            aria-label={t('Video progress', 'پیشرفت ساخت ویدیو')}
            className="h-2 w-full"
          />
          <p className="text-xs text-fg-subtle">
            {t(
              'This usually takes two to five minutes. Your video is saved; you can refresh or return to this browser.',
              'معمولاً دو تا پنج دقیقه طول می‌کشد. ویدیو ذخیره شده است؛ می‌توانید صفحه را تازه کنید یا به همین مرورگر برگردید.',
            )}
          </p>
        </div>
      )}
      {error && (
        <p
          role="alert"
          className="rounded-lg bg-surface px-3 py-2 text-sm text-fg-subtle"
        >
          {ERRORS[error][language]}
        </p>
      )}
      {saveFailed && (
        <p
          role="alert"
          className="rounded-lg bg-surface px-3 py-2 text-sm text-fg-subtle"
        >
          {t(
            'The file could not be downloaded. Please try again.',
            'دانلود فایل انجام نشد. لطفاً دوباره تلاش کنید.',
          )}
        </p>
      )}
      {result && (
        <figure className="flex flex-col gap-2">
          <div
            className="mx-auto w-full overflow-hidden rounded-lg bg-surface"
            style={{
              aspectRatio: resultSpec.ratio,
              maxWidth: resultSpec.height > resultSpec.width ? '22rem' : '30rem',
            }}
          >
            <video
              key={result.id}
              src={motionVideoUrl(MOTION_API_URL, result.id)}
              poster={motionPosterUrl(MOTION_API_URL, result.id)}
              controls
              playsInline
              loop
              preload="metadata"
              aria-label={result.title || result.prompt}
              className="h-full w-full object-contain"
            />
          </div>
          <figcaption className="text-center text-sm text-fg-subtle" dir="auto">
            {result.title || result.prompt}
          </figcaption>
        </figure>
      )}
    </div>
  );
}
