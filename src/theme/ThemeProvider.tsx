import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import type { ReactNode } from 'react';
import { ThemeContext } from './ThemeContext';
import type { ThemeContextValue } from './ThemeContext';
import {
  applyThemeToDocument,
  persistTheme,
  resolveInitialPreference,
  scheduledTheme,
  STORAGE_KEY,
} from './theme';
import type { Theme, ThemePreference } from './theme';

const subscribeAppearance = (refresh: () => void) => {
  const media = window.matchMedia?.('(prefers-color-scheme: dark)');
  media?.addEventListener('change', refresh);
  window.addEventListener('focus', refresh);
  document.addEventListener('visibilitychange', refresh);
  return () => {
    media?.removeEventListener('change', refresh);
    window.removeEventListener('focus', refresh);
    document.removeEventListener('visibilitychange', refresh);
  };
};

export const ThemeProvider = ({ children }: { children: ReactNode }) => {
  const [preference, setPreferenceState] = useState<ThemePreference>(
    resolveInitialPreference,
  );
  const appearance = useSyncExternalStore(
    subscribeAppearance,
    scheduledTheme,
    scheduledTheme,
  );
  const theme = preference === 'auto' ? appearance : preference;

  useEffect(() => {
    applyThemeToDocument(theme);
    document.documentElement.dataset.themePreference = preference;
  }, [theme, preference]);

  useEffect(() => {
    const storageChanged = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY || event.key === null) {
        setPreferenceState(resolveInitialPreference());
      }
    };
    window.addEventListener('storage', storageChanged);
    return () => window.removeEventListener('storage', storageChanged);
  }, []);

  const setPreference = useCallback((next: ThemePreference) => {
    setPreferenceState(next);
    persistTheme(next);
  }, []);
  const setTheme = useCallback((next: Theme) => setPreference(next), [setPreference]);
  const toggleTheme = useCallback(
    () => setTheme(theme === 'dark' ? 'light' : 'dark'),
    [theme, setTheme],
  );
  const value = useMemo<ThemeContextValue>(
    () => ({ theme, preference, setPreference, setTheme, toggleTheme }),
    [theme, preference, setPreference, setTheme, toggleTheme],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};
