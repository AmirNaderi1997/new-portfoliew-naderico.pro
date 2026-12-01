import { createContext } from 'react';

import type { Theme, ThemePreference } from './theme';

export type ThemeContextValue = {
  theme: Theme;
  preference: ThemePreference;
  setPreference: (preference: ThemePreference) => void;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
};

/** Kept apart from the provider: one module must not export both a component and a hook. */
export const ThemeContext = createContext<ThemeContextValue | null>(null);
