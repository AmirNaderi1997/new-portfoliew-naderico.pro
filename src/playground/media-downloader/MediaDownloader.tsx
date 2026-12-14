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

const field =
  'min-w-0 flex-1 rounded-lg border border-border-strong bg-background px-4 py-3 text-fg';
const primary =
  'rounded-lg bg-accent px-5 py-3 font-semibold text-accent-contrast disabled:opacity-50';
type Playlist = {
  title: string;
  items: { id: string; title: string }[];
  more: boolean;
};

function Instagram({ fa }: { fa: boolean }) {
  const tr = (en: string, faText: string) => (fa ? faText : en);
  const [state, setState] = useState('off');
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState('');
  const [file, setFile] = useState<{ url: string; name: string } | null>(null);
  useEffect(
    () => () => {
      if (file) URL.revokeObjectURL(file.url);
    },
    [file],
  );
  async function send(action: string, body: Record<string, string> = {}) {
    setBusy(true);
    setMessage('');
    setFile(null);
    try {
      const r = await fetch('/api/dl/instagram/' + action, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-DL': '1' },
        body: JSON.stringify(body),
      });
      if (!r.ok) {
        const detail = (await r.json().catch(() => ({}))).detail;
        if (r.status === 401) setState('off');
        throw Error(
          detail === 'follow'
            ? tr(
                'Follow this account on Instagram and wait for approval first.',
                'ابتدا حساب را دنبال کنید و منتظر تأیید بمانید.',
              )
            : detail === 'live'
              ? tr(
                  'No supported live broadcast is available.',
                  'پخش زندهٔ قابل ضبط در دسترس نیست.',
                )
              : detail === 'story'
                ? tr(
                    'Story unavailable or expired.',
                    'استوری در دسترس نیست یا منقضی شده است.',
                  )
                : r.status === 429
                  ? tr(
                      'Limit reached. Try later.',
                      'به سقف مجاز رسیدید. بعداً تلاش کنید.',
                    )
                  : r.status === 401
                    ? tr(
                        'Session expired. Sign in again.',
                        'نشست منقضی شد. دوباره وارد شوید.',
                      )
                    : action === 'download'
                      ? tr(
                          'Cannot save this link. Check access and the link type.',
                          'ذخیره ممکن نشد. دسترسی و نوع لینک را بررسی کنید.',
                        )
                      : tr(
                          'Sign-in failed. Check Instagram for a security prompt and try again.',
                          'ورود ناموفق بود. پیام امنیتی اینستاگرام را بررسی کنید و دوباره تلاش کنید.',
                        ),
        );
      }
      if (action === 'download') {
        const blob = await r.blob();
        const name =
          r.headers.get('content-disposition')?.match(/instagram\.(mp4|jpg|zip)/)?.[0] ||
          'instagram';
        setFile({ url: URL.createObjectURL(blob), name });
      } else setState(action === 'logout' ? 'off' : (await r.json()).state);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : tr('Try again.', 'دوباره تلاش کنید.'));
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    const controller = new AbortController();
    void fetch('/api/dl/instagram/status', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-DL': '1' },
      body: '{}',
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) return;
        const { state } = await response.json();
        if (!controller.signal.aborted) setState(state);
      })
      .catch(() => {
        // Keep the sign-in form available if the status request fails.
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, []);
  const ready = state === 'ready';
  return (
    <div className="space-y-4">
      <p className="text-sm text-fg-muted">
        {tr(
          'Instaloader signs in through this server for 15 minutes. Your password is sent to Instagram and is not saved. Only save media you have permission to keep.',
          'ورود با Instaloader از طریق این سرور برای ۱۵ دقیقه است. گذرواژه به اینستاگرام فرستاده می‌شود و ذخیره نمی‌شود. فقط محتوایی را که اجازه دارید ذخیره کنید.',
        )}
      </p>
      <form
        method="post"
        key={state}
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const data = Object.fromEntries(new FormData(form)) as Record<string, string>;
          if (!ready) form.reset();
          if (busy) return;
          void send(ready ? 'download' : state === 'verify' ? 'verify' : 'login', data);
        }}
      >
        {ready ? (
          <>
            <p className="text-sm">
              {tr(
                'Paste a Story, post or Reel link from an account you follow. For a 30-second recording, use the live address below.',
                'لینک استوری، پست یا ریلز حسابی را که دنبال می‌کنید وارد کنید. برای ضبط ۳۰ ثانیه از نشانی لایو زیر استفاده کنید.',
              )}
            </p>
            <input
              required
              name="url"
              type="url"
              className={field + ' w-full'}
              dir="ltr"
              placeholder="https://www.instagram.com/username/live/"
              aria-label="Instagram URL"
            />
          </>
        ) : state === 'verify' ? (
          <label className="block text-sm">
            {tr('Two-factor code', 'کد تأیید دومرحله‌ای')}
            <input
              className={field + ' w-full mt-2'}
              name="code"
              autoComplete="one-time-code"
              inputMode="numeric"
              pattern="[0-9]{6,8}"
              required
            />
          </label>
        ) : (
          <>
            <label className="block text-sm">
              {tr('Instagram username', 'نام کاربری اینستاگرام')}
              <input
                name="username"
                className={field + ' w-full mt-2'}
                dir="ltr"
                autoComplete="username"
                required
                maxLength={30}
              />
            </label>
            <label className="block text-sm">
              {tr('Password', 'گذرواژه')}
              <input
                name="password"
                className={field + ' w-full mt-2'}
                type="password"
                dir="ltr"
                autoComplete="current-password"
                required
              />
            </label>
          </>
        )}
        <div className="flex gap-3">
          <button className={primary} disabled={busy}>
            {busy
              ? tr('Please wait…', 'در حال پردازش…')
              : ready
                ? tr('Prepare download', 'آماده‌سازی دانلود')
                : state === 'verify'
                  ? tr('Verify', 'تأیید')
                  : tr('Sign in', 'ورود')}
          </button>
          {state !== 'off' && (
            <button type="button" disabled={busy} onClick={() => void send('logout')}>
              {tr('Sign out', 'خروج')}
            </button>
          )}
        </div>
      </form>
      {message && <p role="alert">{message}</p>}
      {file && (
        <a
          className="font-semibold text-accent underline"
          download={file.name}
          href={file.url}
        >
          {tr('Save file', 'دریافت فایل')} · {file.name}
        </a>
      )}
    </div>
  );
}

export default function MediaDownloader() {
  const { language } = useLanguage();
  const t = text[language];
  const fa = language === 'fa';
  const [privateMode, setPrivateMode] = useState(false);
  const [list, setList] = useState<Playlist | null>(null);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<string[]>([]);
  const [batch, setBatch] = useState('mp3');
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

  async function preview(next = 1) {
    if (!ART_API_URL) {
      setError(t.offline);
      return;
    }
    setBusy(true);
    setError('');
    setInfo(null);
    try {
      const response = await fetch(
        `${ART_API_URL}/dl/info${next === 1 ? '' : '?page=' + next}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url }),
        },
      );
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as {
          code?: string;
        };
        const known = body.code && body.code in t ? t[body.code as keyof typeof t] : '';
        throw new Error(
          known || (response.status === 422 && !body.code ? t.invalid : t.failed),
        );
      }
      const data = (await response.json()) as MediaInfo;
      if ('items' in data) {
        setList(data as unknown as Playlist);
        setPage(next);
        setSelected([]);
        return;
      }
      setList(null);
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

  async function start(target = url, format = info?.formats[choice]): Promise<void> {
    if (!format || !ART_API_URL) return;
    const response = await fetch(`${ART_API_URL}/dl/jobs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url: target,
        kind: format.kind,
        quality: format.quality,
      }),
    });
    if (
      list &&
      response.status === 422 &&
      format.kind === 'video' &&
      (await response.clone().json()).detail === 'Choose an available format.'
    ) {
      const probe = await fetch(ART_API_URL + '/dl/info', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: target }),
      });
      if (probe.ok) {
        const video = ((await probe.json()) as MediaInfo).formats.find(
          (x) => x.kind === 'video' && Number(x.quality) < Number(format.quality),
        );
        if (video) {
          await start(target, video);
          return;
        }
      }
    }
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
      // EventSource reconnects after brief interruptions. The server replays job state.
      if (source.readyState === EventSource.CONNECTING) return;
      source.close();
      eventSources.current.delete(job.id);
      updateJob(job.id, { status: 'failed', error: t.offline });
    };
  }
  async function queue() {
    setBusy(true);
    setError('');
    try {
      if (!list) await start();
      else {
        for (const id of selected) {
          await start('https://youtu.be/' + id, {
            kind: batch === '720' || batch === '360' ? 'video' : 'audio',
            quality: batch,
            label: batch,
          });
          setSelected((ids) => ids.filter((x) => x !== id));
        }
      }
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
      <div className="flex gap-3 text-sm" style={{ flexWrap: 'wrap' }}>
        {[
          fa ? 'لینک عمومی' : 'Public link',
          fa ? 'اینستاگرام خصوصی' : 'Private Instagram',
        ].map((name, i) => (
          <button
            type="button"
            key={name}
            disabled={busy}
            aria-pressed={privateMode === !!i}
            onClick={() => setPrivateMode(!!i)}
            className={
              privateMode === !!i ? 'font-semibold text-accent' : 'text-fg-muted'
            }
            style={{
              padding: '8px 0',
              borderBottom:
                privateMode === !!i ? '2px solid currentColor' : '2px solid transparent',
            }}
          >
            {name}
          </button>
        ))}
      </div>
      {privateMode ? (
        <Instagram fa={fa} />
      ) : (
        <>
          <p className="text-sm text-fg-muted">
            {fa
              ? 'یوتیوب، پلی‌لیست و پخش زنده · ویدیو یا صدای MP3 و WAV · پست و ریلز عمومی اینستاگرام'
              : 'YouTube videos, playlists and live recordings · MP3 or WAV audio · Public Instagram posts and Reels'}
          </p>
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
              disabled={busy}
              value={url}
              onChange={(event) => {
                setUrl(event.target.value);
                setList(null);
                setSelected([]);
                setError('');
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
          {list && (
            <section className="space-y-3">
              <h2 className="font-semibold" dir="auto">
                {list.title}
              </h2>
              <p className="text-sm text-fg-muted">
                {fa
                  ? 'حداکثر ۱۰ مورد در روز، هر ویدیو یک سهمیه دارد.'
                  : 'Choose up to 10 per day. Each video counts as one download.'}
              </p>
              <div style={{ maxHeight: 290, overflowY: 'auto' }}>
                {list.items.map((item, index) => (
                  <label
                    key={item.id + index}
                    className="flex gap-3 text-sm"
                    style={{ padding: '10px 0' }}
                  >
                    <input
                      type="checkbox"
                      checked={selected.includes(item.id)}
                      disabled={
                        busy || (!selected.includes(item.id) && selected.length >= 10)
                      }
                      onChange={() =>
                        setSelected((xs) =>
                          xs.includes(item.id)
                            ? xs.filter((x) => x !== item.id)
                            : [...xs, item.id],
                        )
                      }
                    />
                    <span dir="auto">{item.title}</span>
                  </label>
                ))}
              </div>
              <div className="flex gap-3 text-sm" style={{ flexWrap: 'wrap' }}>
                <button
                  disabled={busy}
                  onClick={() =>
                    setSelected(
                      selected.length
                        ? []
                        : [...new Set(list.items.map((x) => x.id))].slice(0, 10),
                    )
                  }
                >
                  {selected.length
                    ? fa
                      ? 'لغو انتخاب'
                      : 'Clear selection'
                    : fa
                      ? 'انتخاب تا ۱۰ مورد'
                      : 'Select up to 10'}
                </button>
                {page > 1 && (
                  <button disabled={busy} onClick={() => void preview(page - 1)}>
                    {fa ? 'قبلی' : 'Previous'}
                  </button>
                )}
                <span>{page}</span>
                {list.more && (
                  <button disabled={busy} onClick={() => void preview(page + 1)}>
                    {fa ? 'بعدی' : 'Next'}
                  </button>
                )}
              </div>
              <select
                aria-label={t.format}
                className={field + ' w-full'}
                disabled={busy}
                value={batch}
                onChange={(e) => setBatch(e.target.value)}
              >
                <option value="mp3">MP3</option>
                <option value="wav">WAV</option>
                <option value="720">MP4 ≤ 720p</option>
                <option value="360">MP4 ≤ 360p</option>
              </select>
              <button
                className={primary}
                disabled={busy || !selected.length}
                onClick={() => void queue()}
              >
                {busy ? t.queued : t.start} ({selected.length})
              </button>
            </section>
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
                  onClick={() => void queue()}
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
        </>
      )}
    </div>
  );
}
