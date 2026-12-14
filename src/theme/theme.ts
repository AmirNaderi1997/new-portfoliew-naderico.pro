export type Theme = 'dark' | 'light';
export type ThemePreference = Theme | 'auto';

export const THEMES: readonly Theme[] = ['dark', 'light'];

export const STORAGE_KEY = 'portfolew:theme';

/** Fallback for non-browser callers; browser defaults follow the system appearance. */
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

export const scheduledTheme = (): Theme =>
  typeof window !== 'undefined' &&
  window.matchMedia?.('(prefers-color-scheme: dark)').matches
    ? 'dark'
    : 'light';

export const resolveInitialPreference = (): ThemePreference => {
  try {
    const stored = storage()?.getItem(STORAGE_KEY);
    if (isTheme(stored) || stored === 'auto') return stored;
  } catch {
    /* Unavailable storage still gets the system appearance. */
  }
  return 'auto';
};

export const resolveInitialTheme = (): Theme => {
  const preference = resolveInitialPreference();
  return preference === 'auto' ? scheduledTheme() : preference;
};

/** `data-theme` drives the token overrides in index.css. */
export const applyThemeToDocument = (theme: Theme): void => {
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', theme);
};

export const persistTheme = (theme: ThemePreference): void => {
  try {
    storage()?.setItem(STORAGE_KEY, theme);
  } catch {
    // Storage unavailable: the choice simply will not survive a reload.
  }
};
