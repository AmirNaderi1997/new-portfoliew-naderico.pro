import { useCallback, useEffect, useRef, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import { IMAGE_API_URL, ImageApiError, requestImage } from './imageApi';
import MotionVideo from './MotionVideo';
import { readGeneratorMode, writeGeneratorMode } from './motionSession';

const EXAMPLES = {
  en: [
    'A storm over a salt lake, with dark clouds reflected in the water',
    'A calm desert at dusk, warm sand and deep indigo sky',
    'Neon rain over a sleeping city',
    'A winter forest with a silver river',
  ],
  fa: [
    'طوفانی بر فراز دریاچه نمک، با بازتاب ابرهای تیره در آب',
    'غروب آرام کویر با شن‌های گرم و آسمان نیلی عمیق',
    'باران نئونی بر فراز شهری در خواب',
    'جنگلی زمستانی با رودخانه‌ای نقره‌ای',
  ],
};

type GeneratedImage = { url: string; prompt: string; extension: string };
type ErrorKind = 'unconfigured' | 'rate_limited' | 'quota' | 'unavailable';

const EXTENSIONS: Record<string, string> = {
  'image/png': 'png',
  'image/jpeg': 'jpg',
  'image/webp': 'webp',
};

const ERRORS: Record<ErrorKind, { en: string; fa: string }> = {
  unconfigured: {
    en: 'Image generation is not connected to this site yet.',
    fa: 'تولید تصویر هنوز به این سایت متصل نشده است.',
  },
  rate_limited: {
    en: 'The image limit has been reached. Please try again later.',
    fa: 'سقف تولید تصویر پر شده است. لطفاً بعداً دوباره تلاش کنید.',
  },
  quota: {
    en: 'Image generation has used its current budget. Please try again later.',
    fa: 'بودجه فعلی تولید تصویر تمام شده است. لطفاً بعداً دوباره تلاش کنید.',
  },
  unavailable: {
    en: 'The image could not be generated. Please try again.',
    fa: 'تصویر ساخته نشد. لطفاً دوباره تلاش کنید.',
  },
};

type Mode = 'image' | 'motion';

/** Image | Motion video switch. Both panels stay mounted so a render keeps going in the background. */
export default function GenerativeArt() {
  const { language } = useLanguage();
  const t = (en: string, fa: string) => (language === 'fa' ? fa : en);
  const [mode, setMode] = useState<Mode>(() =>
    new URLSearchParams(window.location.search).get('mode') === 'motion'
      ? 'motion'
      : readGeneratorMode(),
  );
  const modes: { value: Mode; label: string }[] = [
    { value: 'image', label: t('Image', 'تصویر') },
    { value: 'motion', label: t('Motion video', 'ویدیوی موشن') },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div
        role="tablist"
        aria-label={t('Generator mode', 'حالت تولید')}
        className="inline-flex w-fit gap-1 rounded-lg border border-border-subtle bg-surface p-1"
      >
        {modes.map((item) => (
          <button
            key={item.value}
            id={`art-mode-${item.value}`}
            type="button"
            role="tab"
            aria-selected={mode === item.value}
            aria-controls={`art-panel-${item.value}`}
            onClick={() => {
              setMode(item.value);
              writeGeneratorMode(item.value);
            }}
            className={`rounded-md px-4 py-1.5 text-sm font-semibold ${
              mode === item.value
                ? 'bg-accent text-accent-contrast'
                : 'hover:bg-surface-hover'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div
        role="tabpanel"
        id="art-panel-image"
        aria-labelledby="art-mode-image"
        hidden={mode !== 'image'}
      >
        <ImageStudio />
      </div>
      <div
        role="tabpanel"
        id="art-panel-motion"
        aria-labelledby="art-mode-motion"
        hidden={mode !== 'motion'}
      >
        <MotionVideo />
      </div>
    </div>
  );
}

function ImageStudio() {
  const { language } = useLanguage();
  const t = (en: string, fa: string) => (language === 'fa' ? fa : en);
  const abortRef = useRef<AbortController | null>(null);
  const [prompt, setPrompt] = useState('');
  const [lastPrompt, setLastPrompt] = useState<string | null>(null);
  const [image, setImage] = useState<GeneratedImage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ErrorKind | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(
    () => () => {
      if (image) URL.revokeObjectURL(image.url);
    },
    [image],
  );

  const generate = useCallback(async (text: string) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setImage(null);
    setError(null);
    setLoading(true);
    try {
      const blob = await requestImage(IMAGE_API_URL, text, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setImage({
        url: URL.createObjectURL(blob),
        prompt: text,
        extension: EXTENSIONS[blob.type] ?? 'png',
      });
      setLastPrompt(text);
    } catch (cause) {
      if (controller.signal.aborted) return;
      setError(
        !IMAGE_API_URL
          ? 'unconfigured'
          : cause instanceof ImageApiError && cause.status === 429
            ? 'rate_limited'
            : cause instanceof ImageApiError && cause.code === 'image_quota'
              ? 'quota'
              : 'unavailable',
      );
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setLoading(false);
      }
    }
  }, []);

  return (
    <div className="flex flex-col gap-4">
      <form
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          const text = prompt.trim();
          if (!loading && text.length >= 3) void generate(text);
        }}
      >
        <label className="flex flex-col gap-2 text-sm font-semibold">
          {t('Describe the image you want', 'تصویری را که می‌خواهید توصیف کنید')}
          <textarea
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            maxLength={300}
            rows={2}
            dir={language === 'fa' ? 'rtl' : 'ltr'}
            placeholder={t(
              'e.g. a storm over a salt lake',
              'مثلاً طوفانی بالای دریاچه نمک',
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

        <div className="flex flex-wrap gap-2">
          <button
            type="submit"
            disabled={loading || prompt.trim().length < 3}
            aria-busy={loading}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast hover:bg-accent-hover disabled:opacity-60"
          >
            {loading
              ? t('Generating image…', 'در حال ساخت تصویر…')
              : t('Generate image', 'ساخت تصویر')}
          </button>
          <button
            type="button"
            onClick={() => {
              if (lastPrompt && !loading) void generate(lastPrompt);
            }}
            disabled={loading || !lastPrompt}
            className="rounded-lg border border-border-strong bg-surface px-4 py-2 text-sm font-semibold hover:bg-surface-hover disabled:opacity-60"
          >
            {t('Regenerate', 'تولید مجدد')}
          </button>
          {image && !loading && (
            <a
              href={image.url}
              download={`generated-image.${image.extension}`}
              className="rounded-lg border border-border-strong bg-surface px-4 py-2 text-sm font-semibold hover:bg-surface-hover"
            >
              {t(
                `Download ${image.extension.toUpperCase()}`,
                `دانلود ${image.extension.toUpperCase()}`,
              )}
            </a>
          )}
        </div>
      </form>

      {loading && (
        <p role="status" className="text-sm text-fg-subtle">
          {t(
            'Creating your image from the description…',
            'در حال ساخت تصویر از توصیف شما…',
          )}
        </p>
      )}
      {error && (
        <p
          role="alert"
          className="rounded-lg bg-surface px-3 py-2 text-sm text-fg-subtle"
        >
          {ERRORS[error][language]}
        </p>
      )}
      {image && (
        <figure className="flex flex-col gap-2">
          <img
            src={image.url}
            alt={image.prompt}
            className="w-full rounded-lg bg-surface object-contain"
          />
          <figcaption className="text-sm text-fg-subtle" dir="auto">
            {image.prompt}
          </figcaption>
        </figure>
      )}
    </div>
  );
}
