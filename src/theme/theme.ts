export type Theme = 'dark' | 'light';

export const THEMES: readonly Theme[] = ['dark', 'light'];

export const STORAGE_KEY = 'portfolew:theme';

/** A bright studio by default; returning visitors keep their chosen theme. */
export const DEFAULT_THEME: Theme = 'light';

/**
 * Read off `window` rather than as a bare global: Node exposes its own experimental
 * `localStorage`, which shadows jsdom's in tests and is not a conformant Storage.
 */
const storage = (): Storage | null => {
  try {
    return typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    return null;
  }
};

export const isTheme = (value: unknown): value is Theme =>
  typeof value === 'string' && (THEMES as readonly string[]).includes(value);

export const resolveInitialTheme = (): Theme => {
  try {
    const stored = storage()?.getItem(STORAGE_KEY);
    if (isTheme(stored)) return stored;
  } catch {
    // Private browsing or blocked storage: fall through to the default.
  }
  return DEFAULT_THEME;
};

/** `data-theme` drives the token overrides in index.css. */
export const applyThemeToDocument = (theme: Theme): void => {
  document.documentElement.dataset.theme = theme;
};

export const persistTheme = (theme: Theme): void => {
  try {
    storage()?.setItem(STORAGE_KEY, theme);
  } catch {
    // Storage unavailable: the choice simply will not survive a reload.
  }
};
