import { useCallback, useEffect, useMemo, useState } from 'react';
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

export const ThemeProvider = ({ children }: { children: ReactNode }) => {
  const [preference, setPreferenceState] = useState<ThemePreference>(
    resolveInitialPreference,
  );
  const [now, setNow] = useState(Date.now);
  const theme = preference === 'auto' ? scheduledTheme(new Date(now)) : preference;

  useEffect(() => {
    applyThemeToDocument(theme);
    document.documentElement.dataset.themePreference = preference;
  }, [theme, preference]);

  useEffect(() => {
    const refresh = () => setNow(Date.now());
    const visible = () => {
      if (!document.hidden) refresh();
    };
    const storageChanged = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY || event.key === null) {
        setPreferenceState(resolveInitialPreference());
        refresh();
      }
    };
    // Update within a minute of the boundary, and immediately after a sleeping tab returns.
    const timer = preference === 'auto' ? window.setInterval(refresh, 60_000) : undefined;
    window.addEventListener('focus', refresh);
    document.addEventListener('visibilitychange', visible);
    window.addEventListener('storage', storageChanged);
    return () => {
      if (timer !== undefined) window.clearInterval(timer);
      window.removeEventListener('focus', refresh);
      document.removeEventListener('visibilitychange', visible);
      window.removeEventListener('storage', storageChanged);
    };
  }, [preference]);

  const setPreference = useCallback((next: ThemePreference) => {
    setNow(Date.now());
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
