import { expect, test } from 'vitest';
import { evaluateGuess, guessesToEmoji } from './logic';
import { ENGLISH_WORDS, getDailyWord, PERSIAN_WORDS } from './words';

test('scores repeated letters without reusing an answer letter', () => {
  expect(evaluateGuess('allee', 'apple').map((cell) => cell.status)).toEqual([
    'correct',
    'present',
    'absent',
    'absent',
    'correct',
  ]);
});
test('all daily answers are five letters and fixed for a date', () => {
  expect(
    [...PERSIAN_WORDS, ...ENGLISH_WORDS].every((word) => Array.from(word).length === 5),
  ).toBe(true);
  expect(getDailyWord(PERSIAN_WORDS, new Date(2026, 9, 14))).toBe(
    getDailyWord(PERSIAN_WORDS, new Date(2026, 9, 14)),
  );
});
test('shares a scored grid', () => {
  expect(guessesToEmoji([evaluateGuess('apple', 'apple')])).toBe('🟩🟩🟩🟩🟩');
});
