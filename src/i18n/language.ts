import type { Language, Localized } from '../content/types';

export const LANGUAGES: readonly Language[] = ['en', 'fa'];

export const STORAGE_KEY = 'portfolew:language';

export const DIRECTION: Record<Language, 'ltr' | 'rtl'> = {
  en: 'ltr',
  fa: 'rtl',
};

/** The language's own name, shown on the switch — never translated. */
export const LANGUAGE_NAME: Record<Language, string> = {
  en: 'English',
  fa: 'فارسی',
};

/**
 * The browser's storage, or null when there is none.
 *
 * Read off `window` deliberately rather than as a bare global: Node 22+ exposes its own
 * experimental `localStorage` global, which shadows jsdom's in tests and does not
 * implement the full Web Storage interface.
 */
const storage = (): Storage | null => {
  try {
    return typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    return null;
  }
};

export const isLanguage = (value: unknown): value is Language =>
  typeof value === 'string' && (LANGUAGES as readonly string[]).includes(value);

/** Pick one side of a Localized value. Keeps components free of `lang === 'fa'` noise. */
export const pick = <T>(value: Localized<T>, language: Language): T => value[language];

/**
 * First visit: follow the browser. `navigator.languages` is checked in order, so a
 * visitor whose list is ['fa-IR', 'en'] gets Persian, and anyone else gets English.
 */
export const detectBrowserLanguage = (
  navigatorLanguages: readonly string[] = typeof navigator === 'undefined'
    ? []
    : (navigator.languages ?? [navigator.language]),
): Language => {
  for (const tag of navigatorLanguages) {
    const primary = tag.toLowerCase().split('-')[0];
    if (primary === 'fa') return 'fa';
    if (primary === 'en') return 'en';
  }
  return 'en';
};

/** The stored choice if there is a valid one, otherwise the browser's preference. */
export const resolveInitialLanguage = (): Language => {
  try {
    const stored = storage()?.getItem(STORAGE_KEY);
    if (isLanguage(stored)) return stored;
  } catch {
    // Private browsing or blocked storage: fall through to detection.
  }
  return detectBrowserLanguage();
};

/**
 * Apply the language to the document. `lang` drives the font stack and screen-reader
 * pronunciation; `dir` drives the whole mirrored layout.
 */
export const applyLanguageToDocument = (language: Language): void => {
  const root = document.documentElement;
  root.lang = language;
  root.dir = DIRECTION[language];
};

export const persistLanguage = (language: Language): void => {
  try {
    storage()?.setItem(STORAGE_KEY, language);
  } catch {
    // Storage unavailable: the choice simply will not survive a reload.
  }
};
