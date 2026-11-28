import { useEffect, useMemo, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import { calcAccuracy, calcWpm, EN_TEXTS, FA_TEXTS } from './calc';

type KeyStat = { hits: number; misses: number };

export default function TypingRace() {
  const { language } = useLanguage();
  const [raceLanguage, setRaceLanguage] = useState<'en' | 'fa'>(language);
  const [round, setRound] = useState(0);
  const [input, setInput] = useState('');
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [keys, setKeys] = useState<Record<string, KeyStat>>({});
  const texts = raceLanguage === 'fa' ? FA_TEXTS : EN_TEXTS;
  const target = texts[round % texts.length]!;
  const finished = input === target;

  useEffect(() => {
    if (startedAt === null || finished) return;
    const timer = window.setInterval(() => setElapsed(Date.now() - startedAt), 100);
    return () => window.clearInterval(timer);
  }, [startedAt, finished]);

  const reset = (nextLanguage = raceLanguage) => {
    setRaceLanguage(nextLanguage);
    setRound((value) => value + 1);
    setInput('');
    setStartedAt(null);
    setElapsed(0);
    setKeys({});
  };

  const correct = Array.from(input).filter(
    (char, index) => char === Array.from(target)[index],
  ).length;
  const heatmap = useMemo(
    () => Object.entries(keys).sort(([a], [b]) => a.localeCompare(b, raceLanguage)),
    [keys, raceLanguage],
  );

  const onChange = (value: string) => {
    if (finished || value.length > target.length) return;
    if (startedAt === null && value.length > 0) setStartedAt(Date.now());
    if (value.length > input.length) {
      const chars = Array.from(value);
      const index = chars.length - 1;
      const char = chars[index]!;
      setKeys((current) => {
        const old = current[char] ?? { hits: 0, misses: 0 };
        return {
          ...current,
          [char]: {
            hits: old.hits + Number(char === Array.from(target)[index]),
            misses: old.misses + Number(char !== Array.from(target)[index]),
          },
        };
      });
    }
    setInput(value);
    if (value === target && startedAt !== null) setElapsed(Date.now() - startedAt);
  };

  return (
    <section className="space-y-5">
      <div
        className="flex flex-wrap items-center gap-2"
        role="group"
        aria-label={language === 'fa' ? 'زبان مسابقه' : 'Race language'}
      >
        {(['en', 'fa'] as const).map((option) => (
          <button
            key={option}
            type="button"
            aria-pressed={raceLanguage === option}
            onClick={() => reset(option)}
            className={`rounded border px-3 py-1.5 text-sm ${raceLanguage === option ? 'border-accent text-accent' : 'border-border-subtle text-fg-muted'}`}
          >
            {option === 'en' ? 'English' : 'فارسی'}
          </button>
        ))}
        <button
          type="button"
          onClick={() => reset()}
          className="ms-auto rounded border border-border-subtle px-3 py-1.5 text-sm"
        >
          {language === 'fa' ? 'متن بعدی' : 'Next text'}
        </button>
      </div>
      <p
        dir={raceLanguage === 'fa' ? 'rtl' : 'ltr'}
        className="rounded border border-border-subtle bg-surface p-4 text-lg leading-loose"
        aria-label={language === 'fa' ? 'متن هدف' : 'Target text'}
      >
        {Array.from(target).map((char, index) => (
          <span
            key={index}
            className={
              index < input.length
                ? Array.from(input)[index] === char
                  ? 'text-green-500'
                  : 'bg-red-500/20 text-red-400'
                : ''
            }
          >
            {char}
          </span>
        ))}
      </p>
      <label htmlFor="race-input" className="block text-sm font-medium">
        {language === 'fa' ? 'اینجا تایپ کنید' : 'Type here'}
      </label>
      <textarea
        id="race-input"
        dir={raceLanguage === 'fa' ? 'rtl' : 'ltr'}
        value={input}
        onChange={(event) => onChange(event.target.value)}
        disabled={finished}
        autoComplete="off"
        spellCheck={false}
        rows={3}
        className="w-full rounded border border-border-strong bg-surface p-3 focus:outline-2 focus:outline-accent"
      />
      <div className="flex flex-wrap gap-6 text-sm" aria-live="polite">
        <span>
          {language === 'fa' ? 'کلمه در دقیقه' : 'WPM'}:{' '}
          <strong>{calcWpm(correct, elapsed)}</strong>
        </span>
        <span>
          {language === 'fa' ? 'دقت' : 'Accuracy'}:{' '}
          <strong>{calcAccuracy(correct, input.length)}%</strong>
        </span>
        <span>
          {language === 'fa' ? 'زمان' : 'Time'}:{' '}
          <strong>{(elapsed / 1000).toFixed(1)}s</strong>
        </span>
      </div>
      {finished && (
        <p role="status" className="font-semibold text-green-500">
          {language === 'fa' ? 'تمام شد!' : 'Finished!'}
        </p>
      )}
      <div>
        <h2 className="text-sm font-semibold">
          {language === 'fa' ? 'نقشه کلیدها' : 'Key heatmap'}
        </h2>
        <div
          className="mt-2 flex flex-wrap gap-1"
          dir={raceLanguage === 'fa' ? 'rtl' : 'ltr'}
        >
          {heatmap.map(([key, stat]) => (
            <span
              key={key}
              title={`${stat.hits} correct, ${stat.misses} errors`}
              className="inline-flex h-9 min-w-9 items-center justify-center rounded border border-border-subtle px-1 text-sm"
              style={{
                backgroundColor: `rgba(239,68,68,${Math.min(0.8, stat.misses / (stat.hits + stat.misses))})`,
              }}
            >
              {key === ' ' ? '␣' : key}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
