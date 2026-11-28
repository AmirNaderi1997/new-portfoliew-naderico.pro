import { useCallback, useEffect, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import { connectLivePrices, fetchCoins, sparklinePoints } from './api';
import type { Coin } from './api';

const REFRESH_MS = 60_000;

export default function CryptoTicker() {
  const { language } = useLanguage();
  const [coins, setCoins] = useState<Coin[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [updatedAt, setUpdatedAt] = useState(0);
  const [now, setNow] = useState(0);
  const [liveStatus, setLiveStatus] = useState<'connecting' | 'live' | 'disconnected'>(
    'connecting',
  );

  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const result = await fetchCoins(signal);
      if (signal?.aborted) return;
      setCoins(result);
      setError('');
      setUpdatedAt(Date.now());
    } catch (cause) {
      if (signal?.aborted) return;
      setError(cause instanceof Error ? cause.message : 'Request failed');
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const initial = window.setTimeout(() => void refresh(controller.signal), 0);
    const reload = window.setInterval(() => void refresh(controller.signal), REFRESH_MS);
    const clock = window.setInterval(() => setNow(Date.now()), 1000);
    return () => {
      controller.abort();
      window.clearTimeout(initial);
      window.clearInterval(reload);
      window.clearInterval(clock);
    };
  }, [refresh]);

  useEffect(
    () =>
      connectLivePrices((price) => {
        setCoins((current) =>
          current.map((coin) =>
            coin.id === price.id
              ? {
                  ...coin,
                  current_price: price.current_price,
                  price_change_percentage_24h: price.price_change_percentage_24h,
                }
              : coin,
          ),
        );
      }, setLiveStatus),
    [],
  );

  const formatter = new Intl.NumberFormat(language === 'fa' ? 'fa-IR' : 'en-US', {
    maximumFractionDigits: 6,
  });
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-sm text-fg-muted">
        <span>
          {language === 'fa'
            ? 'قیمت زنده: Binance Spot (جفت‌های تتر)'
            : 'Live prices: Binance Spot (USDT pairs)'}
        </span>
        <span
          role="status"
          className={liveStatus === 'live' ? 'text-green-500' : 'text-fg-subtle'}
        >
          {liveStatus === 'live'
            ? language === 'fa'
              ? '● زنده'
              : '● Live'
            : liveStatus === 'connecting'
              ? language === 'fa'
                ? 'در حال اتصال…'
                : 'Connecting…'
              : language === 'fa'
                ? 'اتصال قطع شد؛ تلاش دوباره…'
                : 'Disconnected; reconnecting…'}
        </span>
        <span className="text-fg-subtle">
          {language === 'fa'
            ? 'اطلاعات و نمودارها: CoinGecko'
            : 'Market data and charts: CoinGecko'}
        </span>
        {updatedAt > 0 && (
          <span>
            {language === 'fa' ? 'تازه‌سازی اطلاعات' : 'Data refresh'}:{' '}
            {Math.max(0, Math.ceil((REFRESH_MS - (now - updatedAt)) / 1000))}s
          </span>
        )}
        <button
          type="button"
          onClick={() => void refresh()}
          className="ms-auto rounded border border-border-subtle px-3 py-1.5 text-fg hover:border-accent"
        >
          {language === 'fa' ? 'به‌روزرسانی' : 'Refresh'}
        </button>
      </div>
      {loading && (
        <p role="status">
          {language === 'fa' ? 'در حال دریافت قیمت‌ها…' : 'Loading prices…'}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded border border-red-500/50 p-3 text-red-400">
          {language === 'fa'
            ? 'دریافت قیمت‌ها ممکن نیست. دوباره تلاش کنید.'
            : 'Prices unavailable. Please try again.'}{' '}
          ({error})
        </p>
      )}
      {coins.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[500px] text-start text-sm">
            <thead>
              <tr className="border-b border-border-strong text-fg-muted">
                <th className="p-2 text-start">
                  {language === 'fa' ? 'رمزارز' : 'Coin'}
                </th>
                <th className="p-2 text-end">
                  {language === 'fa' ? 'قیمت (تتر)' : 'Price (USDT)'}
                </th>
                <th className="p-2 text-end">24h</th>
                <th className="p-2 text-end">7d</th>
              </tr>
            </thead>
            <tbody>
              {coins.map((coin) => (
                <tr key={coin.id} className="border-b border-border-subtle">
                  <th scope="row" className="p-2 text-start font-medium">
                    {coin.name}{' '}
                    <span className="text-fg-subtle">{coin.symbol.toUpperCase()}</span>
                  </th>
                  <td dir="ltr" className="p-2 text-end">
                    {formatter.format(coin.current_price)} USDT
                  </td>
                  <td
                    dir="ltr"
                    className={`p-2 text-end ${coin.price_change_percentage_24h != null && coin.price_change_percentage_24h < 0 ? 'text-red-400' : 'text-green-500'}`}
                  >
                    {coin.price_change_percentage_24h == null
                      ? '—'
                      : `${coin.price_change_percentage_24h.toFixed(2)}%`}
                  </td>
                  <td className="p-2">
                    <svg
                      viewBox="0 0 100 32"
                      role="img"
                      aria-label={`${coin.name} seven day price trend`}
                      className="ms-auto h-8 w-24"
                    >
                      <polyline
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        points={sparklinePoints(coin.sparkline_in_7d?.price ?? [])}
                      />
                    </svg>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
