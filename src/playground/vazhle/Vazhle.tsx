import { useCallback, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import { evaluateGuess, guessesToEmoji } from './logic';
import type { GuessResult } from './logic';
import { getDailyWord, PERSIAN_WORDS, ENGLISH_WORDS } from './words';

const MAX_GUESSES = 6;
const WORD_LENGTH = 5;

const instructions = {
  fa: {
    heading: 'راهنمای بازی',
    intro: 'یک کلمه ۵ حرفی را از راست به چپ وارد کنید. برای حدس کلمه ۶ فرصت دارید.',
    correct: 'سبز: حرف درست و در جای درست است.',
    present: 'زرد: حرف در کلمه هست، اما جای آن درست نیست.',
    absent: 'خاکستری: حرف در کلمه نیست.',
  },
  en: {
    heading: 'How to play',
    intro: 'Enter a 5-letter word from left to right. You have 6 tries to guess it.',
    correct: 'Green: the letter is correct and in the right position.',
    present: 'Yellow: the letter is in the word but in the wrong position.',
    absent: 'Gray: the letter is not in the word.',
  },
} as const;

const statusColor: Record<string, string> = {
  correct: 'bg-green-600 text-white border-green-600',
  present: 'bg-yellow-500 text-white border-yellow-500',
  absent: 'bg-zinc-700 text-white border-zinc-700',
  empty: 'border-border-subtle bg-surface',
};

export default function Vazhle() {
  const { language } = useLanguage();
  const [mode, setMode] = useState<'fa' | 'en'>(language);
  const words = mode === 'fa' ? PERSIAN_WORDS : ENGLISH_WORDS;
  const answer = getDailyWord(words);
  const help = instructions[mode];

  const [guesses, setGuesses] = useState<GuessResult[]>([]);
  const [current, setCurrent] = useState('');
  const [gameOver, setGameOver] = useState(false);
  const [copied, setCopied] = useState(false);

  const won = guesses.some((g) => g.every((c) => c.status === 'correct'));

  const submit = useCallback(() => {
    if (current.length !== WORD_LENGTH || gameOver) return;
    const result = evaluateGuess(current, answer);
    const next = [...guesses, result];
    setGuesses(next);
    setCurrent('');
    if (result.every((c) => c.status === 'correct') || next.length >= MAX_GUESSES) {
      setGameOver(true);
    }
  }, [current, answer, guesses, gameOver]);

  const share = () => {
    const text = `Vazhle ${mode.toUpperCase()} ${won ? guesses.length : 'X'}/${MAX_GUESSES}\n${guessesToEmoji(guesses)}`;
    navigator.clipboard
      .writeText(text)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch(() => setCopied(false));
  };

  const rows = Array.from({ length: MAX_GUESSES }, (_, i) => {
    if (i < guesses.length) return guesses[i]!;
    if (i === guesses.length) {
      const chars = Array.from(current);
      return Array.from({ length: WORD_LENGTH }, (_, j) => ({
        letter: chars[j] ?? '',
        status: 'empty' as const,
      }));
    }
    return Array.from({ length: WORD_LENGTH }, () => ({
      letter: '',
      status: 'empty' as const,
    }));
  });

  return (
    <div className="flex flex-col items-center gap-6">
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => {
            setMode('fa');
            setGuesses([]);
            setCurrent('');
            setGameOver(false);
          }}
          className={`rounded px-3 py-1 text-sm font-medium ${mode === 'fa' ? 'bg-accent text-accent-contrast' : 'bg-surface-hover text-fg-muted'}`}
        >
          فارسی
        </button>
        <button
          type="button"
          onClick={() => {
            setMode('en');
            setGuesses([]);
            setCurrent('');
            setGameOver(false);
          }}
          className={`rounded px-3 py-1 text-sm font-medium ${mode === 'en' ? 'bg-accent text-accent-contrast' : 'bg-surface-hover text-fg-muted'}`}
        >
          English
        </button>
      </div>

      <div
        className="grid gap-1.5"
        dir={mode === 'fa' ? 'rtl' : 'ltr'}
        data-testid="vazhle-board"
      >
        {rows.map((row, i) => (
          <div key={i} className="flex gap-1.5">
            {row.map((cell, j) => (
              <div
                key={j}
                className={`flex h-14 w-14 items-center justify-center rounded border-2 text-xl font-bold transition-colors ${statusColor[cell.status]}`}
              >
                {cell.letter}
              </div>
            ))}
          </div>
        ))}
      </div>

      <section
        dir={mode === 'fa' ? 'rtl' : 'ltr'}
        aria-labelledby="vazhle-instructions"
        className="w-full max-w-md rounded-xl border border-border-subtle bg-surface p-4 text-start"
      >
        <h2 id="vazhle-instructions" className="font-semibold text-fg">
          {help.heading}
        </h2>
        <p className="mt-1 text-sm leading-6 text-fg-muted">{help.intro}</p>
        <ul className="mt-3 space-y-2 text-sm text-fg-muted">
          <li className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="h-4 w-4 shrink-0 rounded-sm border border-green-600 bg-green-600"
            />
            <span>{help.correct}</span>
          </li>
          <li className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="h-4 w-4 shrink-0 rounded-sm border border-yellow-500 bg-yellow-500"
            />
            <span>{help.present}</span>
          </li>
          <li className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="h-4 w-4 shrink-0 rounded-sm border border-zinc-700 bg-zinc-700"
            />
            <span>{help.absent}</span>
          </li>
        </ul>
      </section>

      {!gameOver && (
        <div className="flex items-end gap-2">
          <label className="text-sm">
            {mode === 'fa' ? 'حدس شما' : 'Your guess'}
            <input
              dir={mode === 'fa' ? 'rtl' : 'ltr'}
              value={current}
              onChange={(event) =>
                setCurrent(Array.from(event.target.value).slice(0, WORD_LENGTH).join(''))
              }
              onKeyDown={(event) => {
                if (event.key === 'Enter') submit();
              }}
              autoComplete="off"
              className="mt-1 block w-36 rounded border border-border-strong bg-surface px-2 py-1 text-lg"
            />
          </label>
          <button
            type="button"
            onClick={submit}
            disabled={Array.from(current).length !== WORD_LENGTH}
            className="rounded bg-accent px-3 py-2 text-sm font-semibold text-accent-contrast disabled:opacity-50"
          >
            {mode === 'fa' ? 'ثبت' : 'Guess'}
          </button>
        </div>
      )}

      {gameOver && (
        <div className="text-center">
          <p className="text-lg font-semibold">
            {won
              ? mode === 'fa'
                ? 'آفرین! 🎉'
                : 'Well done! 🎉'
              : `${mode === 'fa' ? 'جواب:' : 'Answer:'} ${answer}`}
          </p>
          <button
            type="button"
            onClick={share}
            className="mt-3 rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast hover:bg-accent-hover"
          >
            {copied
              ? mode === 'fa'
                ? 'کپی شد!'
                : 'Copied!'
              : mode === 'fa'
                ? 'اشتراک نتیجه'
                : 'Share result'}
          </button>
        </div>
      )}

      {!gameOver && (
        <p className="text-sm text-fg-subtle">
          {mode === 'fa'
            ? 'یک کلمه ۵ حرفی تایپ کنید و Enter بزنید'
            : 'Type a 5-letter word and press Enter'}
        </p>
      )}
    </div>
  );
}
