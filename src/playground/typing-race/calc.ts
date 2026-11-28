export function calcWpm(correctChars: number, elapsedMs: number): number {
  if (elapsedMs <= 0) return 0;
  const minutes = elapsedMs / 60000;
  const words = correctChars / 5;
  return Math.round(words / minutes);
}

export function calcAccuracy(correct: number, total: number): number {
  if (total === 0) return 100;
  return Math.round((correct / total) * 100);
}

export const EN_TEXTS = [
  'The quick brown fox jumps over the lazy dog near the riverbank.',
  'A journey of a thousand miles begins with a single step forward.',
  'Every great developer you know started exactly where you are now.',
  'The best time to plant a tree was twenty years ago. The second best time is now.',
  'Code is read much more often than it is written. Write clearly.',
];

export const FA_TEXTS = [
  'هر روز بهتر از دیروز بودن، رمز موفقیت است.',
  'برنامه‌نویسی هنر حل مسئله با ابزار دیجیتال است.',
  'یادگیری زبان برنامه‌نویسی مثل یادگیری یک زبان جدید است.',
  'بهترین کد، کدی است که نیازی به توضیح نداشته باشد.',
  'تمرین مداوم کلید تسلط بر هر مهارتی است.',
];
