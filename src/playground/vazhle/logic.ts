export type LetterStatus = 'correct' | 'present' | 'absent';

export type GuessResult = { letter: string; status: LetterStatus }[];

export function evaluateGuess(guess: string, answer: string): GuessResult {
  const result: GuessResult = Array.from(guess).map((letter) => ({
    letter,
    status: 'absent' as LetterStatus,
  }));

  const answerChars = Array.from(answer);
  const remaining = [...answerChars];

  for (let i = 0; i < result.length; i++) {
    if (result[i]!.letter === answerChars[i]) {
      result[i]!.status = 'correct';
      remaining[i] = '';
    }
  }

  for (let i = 0; i < result.length; i++) {
    if (result[i]!.status === 'correct') continue;
    const idx = remaining.indexOf(result[i]!.letter);
    if (idx !== -1) {
      result[i]!.status = 'present';
      remaining[idx] = '';
    }
  }

  return result;
}

export function guessesToEmoji(guesses: GuessResult[]): string {
  return guesses
    .map((guess) =>
      guess
        .map((g) =>
          g.status === 'correct' ? '🟩' : g.status === 'present' ? '🟨' : '⬛',
        )
        .join(''),
    )
    .join('\n');
}
