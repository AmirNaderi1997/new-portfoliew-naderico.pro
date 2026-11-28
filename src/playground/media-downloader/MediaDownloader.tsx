import { useEffect, useRef, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import { ART_API_URL } from '../generative-art/artApi';

type Format = {
  kind: 'video' | 'audio' | 'image' | 'carousel';
  quality: string;
  label: string;
};
type MediaInfo = {
  source: 'youtube' | 'instagram';
  title: string;
  author: string;
  duration_s: number | null;
  thumbnail: string;
  formats: Format[];
};
type Job = {
  id: string;
  title: string;
  status: 'queued' | 'downloading' | 'done' | 'failed' | 'expired';
  progress: number;
  error?: string;
};

const text = {
  en: {
    placeholder: 'Paste a public YouTube or Instagram link',
    inspect: 'Preview',
    format: 'Format',
    start: 'Start download',
    recent: 'Recent downloads',
    save: 'Save file',
    empty: 'Your downloads will appear here.',
    note: 'Files are deleted after 1 hour. Only download media you have the right to save.',
    offline: 'The downloader is offline right now. Please try again later.',
    loading: 'Loading preview…',
    failed: 'Could not process this link.',
    invalid: 'Enter a YouTube video or Instagram post/reel link.',
    private: 'This video is private, age-restricted or requires login.',
    too_long: 'This media is longer than the allowed maximum.',
    not_found: 'This content was not found.',
    queued: 'Queued',
    downloading: 'Downloading',
    done: 'Ready',
    expired: 'Expired',
    source: 'Source',
  },
  fa: {
    placeholder: 'لینک عمومی یوتیوب یا اینستاگرام را وارد کنید',
    inspect: 'پیش‌نمایش',
    format: 'قالب',
    start: 'شروع دانلود',
    recent: 'دانلودهای اخیر',
    save: 'دریافت فایل',
    empty: 'دانلودها اینجا نمایش داده می‌شوند.',
    note: 'فایل‌ها پس از یک ساعت حذف می‌شوند. فقط رسانه‌ای را دانلود کنید که حق ذخیرهٔ آن را دارید.',
    offline: 'دانلودر فعلاً در دسترس نیست. کمی بعد دوباره تلاش کنید.',
    loading: 'در حال دریافت پیش‌نمایش…',
    failed: 'پردازش این لینک ممکن نشد.',
    invalid: 'لینک ویدیوی یوتیوب یا پست/ریلز اینستاگرام را وارد کنید.',
    private: 'این ویدیو خصوصی است، محدودیت سنی دارد یا نیاز به ورود دارد.',
    too_long: 'مدت این رسانه از حد مجاز بیشتر است.',
    not_found: 'این محتوا پیدا نشد.',
    queued: 'در صف',
    downloading: 'در حال دانلود',
    done: 'آماده',
    expired: 'منقضی شده',
    source: 'منبع',
  },
};

export default function MediaDownloader() {
  const { language } = useLanguage();
  const t = text[language];
  const [url, setUrl] = useState('');
  const [info, setInfo] = useState<MediaInfo | null>(null);
  const [choice, setChoice] = useState(0);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const eventSources = useRef<Map<string, EventSource>>(new Map());

  useEffect(
    () => () => {
      eventSources.current.forEach((source) => source.close());
      eventSources.current.clear();
    },
    [],
  );

  const updateJob = (id: string, state: Partial<Job>) =>
    setJobs((current) =>
      current.map((job) => (job.id === id ? { ...job, ...state } : job)),
    );

  async function preview() {
    if (!ART_API_URL) {
      setError(t.offline);
      return;
    }
    setBusy(true);
    setError('');
    setInfo(null);
    try {
      const response = await fetch(`${ART_API_URL}/dl/info`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { code?: string };
        const known = body.code && body.code in t ? t[body.code as keyof typeof t] : '';
        throw new Error(
          known || (response.status === 422 && !body.code ? t.invalid : t.failed),
        );
      }
      const data = (await response.json()) as MediaInfo;
      if (!Array.isArray(data.formats) || data.formats.length === 0)
        throw new Error(t.failed);
      setInfo(data);
      setChoice(0);
    } catch (cause) {
      setError(
        cause instanceof TypeError
          ? t.offline
          : cause instanceof Error
            ? cause.message
            : t.failed,
      );
    } finally {
      setBusy(false);
    }
  }

  async function start() {
    const format = info?.formats[choice];
    if (!format || !ART_API_URL) return;
    setBusy(true);
    setError('');
    try {
      const response = await fetch(`${ART_API_URL}/dl/jobs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, kind: format.kind, quality: format.quality }),
      });
      if (!response.ok)
        throw new Error(
          response.status === 429
            ? language === 'fa'
              ? 'سهمیهٔ روزانه تمام شده است.'
              : 'Daily download limit reached.'
            : t.failed,
        );
      const job = (await response.json()) as Job;
      setJobs((current) => [job, ...current].slice(0, 10));
      const source = new EventSource(
        `${ART_API_URL}/dl/jobs/${encodeURIComponent(job.id)}/events`,
      );
      eventSources.current.set(job.id, source);
      source.onmessage = (event) => {
        const state = JSON.parse(event.data) as Partial<Job>;
        updateJob(job.id, state);
        if (['done', 'failed', 'expired'].includes(state.status ?? '')) {
          source.close();
          eventSources.current.delete(job.id);
        }
      };
      source.onerror = () => {
        source.close();
        eventSources.current.delete(job.id);
        updateJob(job.id, { status: 'failed', error: t.offline });
      };
    } catch (cause) {
      setError(
        cause instanceof TypeError
          ? t.offline
          : cause instanceof Error
            ? cause.message
            : t.failed,
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 rounded-2xl border border-border-subtle bg-surface p-5 sm:p-7">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void preview();
        }}
        className="flex flex-col gap-3 sm:flex-row"
      >
        <input
          aria-label={t.placeholder}
          type="url"
          required
          value={url}
          onChange={(event) => {
            setUrl(event.target.value);
            setInfo(null);
          }}
          placeholder={t.placeholder}
          dir="ltr"
          className="min-w-0 flex-1 rounded-lg border border-border-strong bg-background px-4 py-3 text-fg"
        />
        <button
          disabled={busy}
          className="rounded-lg bg-accent px-5 py-3 font-semibold text-accent-contrast disabled:opacity-50"
        >
          {busy && !info ? t.loading : t.inspect}
        </button>
      </form>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-500/50 p-3 text-sm text-red-400"
        >
          {error}
        </p>
      )}
      {!ART_API_URL && (
        <p role="status" className="text-sm text-fg-muted">
          {t.offline}
        </p>
      )}
      {info && (
        <section className="overflow-hidden rounded-xl border border-border-subtle">
          {info.thumbnail && (
            <img
              src={`${ART_API_URL}${info.thumbnail}`}
              alt=""
              className="aspect-video w-full object-cover"
            />
          )}
          <div className="space-y-4 p-4">
            <span className="rounded-full border border-border-strong px-3 py-1 text-xs uppercase">
              {info.source}
            </span>
            <div>
              <h2 className="font-semibold" dir="auto">
                {info.title}
              </h2>
              <p className="text-sm text-fg-muted" dir="auto">
                {info.author}
              </p>
            </div>
            <label className="block text-sm">
              {t.format}
              <select
                aria-label={t.format}
                value={choice}
                onChange={(event) => setChoice(Number(event.target.value))}
                className="mt-2 w-full rounded-lg border border-border-strong bg-background px-3 py-2 text-fg"
              >
                {info.formats.map((format, index) => (
                  <option key={`${format.kind}-${format.quality}`} value={index}>
                    {format.label}
                  </option>
                ))}
              </select>
            </label>
            <button
              onClick={() => void start()}
              disabled={busy}
              className="rounded-lg bg-accent px-5 py-2.5 font-semibold text-accent-contrast disabled:opacity-50"
            >
              {t.start}
            </button>
          </div>
        </section>
      )}
      <section>
        <h2 className="mb-3 font-semibold">{t.recent}</h2>
        {jobs.length === 0 ? (
          <p className="text-sm text-fg-muted">{t.empty}</p>
        ) : (
          <ul className="space-y-3">
            {jobs.map((job) => (
              <li key={job.id} className="rounded-lg border border-border-subtle p-3">
                <div className="flex justify-between gap-3 text-sm">
                  <span dir="auto" className="truncate">
                    {job.title}
                  </span>
                  <span>{t[job.status] ?? job.status}</span>
                </div>
                <progress
                  aria-label={job.title}
                  value={Math.min(1, Math.max(0, job.progress))}
                  max="1"
                  className="mt-2 w-full accent-accent"
                />
                {job.error && (
                  <p role="alert" className="text-sm text-red-400">
                    {job.error}
                  </p>
                )}
                {job.status === 'done' && (
                  <a
                    className="text-sm font-medium text-accent underline"
                    href={`${ART_API_URL}/dl/jobs/${encodeURIComponent(job.id)}/file`}
                  >
                    {t.save}
                  </a>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      <p className="text-xs text-fg-muted">{t.note}</p>
    </div>
  );
}
