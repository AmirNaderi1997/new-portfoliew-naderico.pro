import { useContext } from 'react';

import { ThemeContext } from './ThemeContext';
import type { ThemeContextValue } from './ThemeContext';

export const useTheme = (): ThemeContextValue => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used inside a <ThemeProvider>');
  }
  return context;
};
