import { useCallback, useEffect, useState } from 'react';
import { useLanguage } from '../../i18n/useLanguage';

import { fetchGitHubData } from './api';
import type { GitHubData } from './api';

const LANG_COLORS: Record<string, string> = {
  Python: '#3572A5',
  TypeScript: '#3178c6',
  JavaScript: '#f1e05a',
  HTML: '#e34c26',
  CSS: '#563d7c',
  Shell: '#89e051',
  Go: '#00ADD8',
};

export default function GitHubStats() {
  const { language } = useLanguage();
  const [data, setData] = useState<GitHubData | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const retry = useCallback(() => {
    setLoading(true);
    setError('');
    setData(null);
    fetchGitHubData()
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    fetchGitHubData()
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (error) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-lg border border-red-500/30 bg-red-500/10 p-6 text-center text-sm text-red-400">
        <p>
          {language === 'fa'
            ? `دریافت آمار گیت‌هاب ممکن نیست: ${error}`
            : `Could not fetch GitHub stats: ${error}`}
        </p>
        <button
          type="button"
          onClick={retry}
          className="rounded border border-red-500/50 px-4 py-1.5 text-red-300 hover:bg-red-500/20"
        >
          {language === 'fa' ? 'تلاش دوباره' : 'Retry'}
        </button>
      </div>
    );
  }

  if (!data || loading) {
    return (
      <div className="py-20 text-center text-fg-subtle">
        {language === 'fa' ? 'در حال دریافت آمار گیت‌هاب…' : 'Loading GitHub data…'}
      </div>
    );
  }

  const sortedLangs = Object.entries(data.languages).sort((a, b) => b[1] - a[1]);
  const maxLang = sortedLangs[0]?.[1] ?? 1;

  return (
    <div className="space-y-8">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat
          label={language === 'fa' ? 'مخازن' : 'Repositories'}
          value={data.repos.length}
        />
        <Stat
          label={language === 'fa' ? 'ستاره‌ها' : 'Total Stars'}
          value={data.totalStars}
        />
        <Stat
          label={language === 'fa' ? 'زبان‌ها' : 'Languages'}
          value={Object.keys(data.languages).length}
        />
      </div>

      <section>
        <h2 className="mb-4 text-lg font-semibold">
          {language === 'fa' ? 'زبان‌ها' : 'Languages'}
        </h2>
        <div className="space-y-2">
          {sortedLangs.map(([lang, count]) => (
            <div key={lang} className="flex items-center gap-3">
              <span className="w-24 text-sm text-fg-muted">{lang}</span>
              <div className="flex-1">
                <div
                  className="h-5 rounded"
                  style={{
                    width: `${(count / maxLang) * 100}%`,
                    backgroundColor: LANG_COLORS[lang] ?? '#888',
                  }}
                />
              </div>
              <span className="w-8 text-end text-sm text-fg-subtle">{count}</span>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-4 text-lg font-semibold">
          {language === 'fa' ? 'مخازن عمومی' : 'Public repositories'}
        </h2>
        <ul className="grid gap-2 sm:grid-cols-2">
          {data.repos.map((repo) => (
            <li
              key={repo.name}
              className="flex min-w-0 items-center justify-between gap-3 border-b border-border-subtle py-2 text-sm"
            >
              <a
                href={repo.html_url}
                target="_blank"
                rel="noreferrer noopener"
                className="min-w-0 truncate text-accent hover:text-accent-hover"
              >
                {repo.name}
              </a>
              <span className="shrink-0 text-fg-muted">
                {repo.language ?? '—'} · ★ {repo.stargazers_count}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2 className="mb-4 text-lg font-semibold">
          {language === 'fa' ? 'فعالیت اخیر' : 'Recent activity'}
        </h2>
        <ul className="space-y-3">
          {data.events.map((event) => (
            <li
              key={event.id}
              className="flex items-start justify-between gap-4 rounded-lg border border-border-subtle p-3"
            >
              <div className="min-w-0">
                <a
                  href={`https://github.com/${event.repo}`}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="text-sm font-medium text-accent hover:text-accent-hover"
                >
                  {event.repo}
                </a>
                <p className="mt-1 text-xs text-fg-subtle">
                  {event.type.replace(/Event$/, '')}
                </p>
              </div>
              <time dateTime={event.created_at} className="text-xs text-fg-subtle">
                {new Date(event.created_at).toLocaleDateString(
                  language === 'fa' ? 'fa-IR' : 'en-US',
                )}
              </time>
            </li>
          ))}
        </ul>
        {data.events.length === 0 && (
          <p className="text-sm text-fg-muted">
            {language === 'fa'
              ? 'فعالیت عمومی تازه‌ای در دسترس نیست.'
              : 'No recent public activity available.'}
          </p>
        )}
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-border-subtle bg-surface p-4 text-center">
      <p className="text-2xl font-bold">{value}</p>
      <p className="mt-1 text-sm text-fg-muted">{label}</p>
    </div>
  );
}
