import { createContext } from 'react';

import type { Language, Localized } from '../content/types';

export type LanguageContextValue = {
  language: Language;
  direction: 'ltr' | 'rtl';
  setLanguage: (language: Language) => void;
  toggleLanguage: () => void;
  /** Read one side of a Localized value in the active language. */
  t: <T>(value: Localized<T>) => T;
};

/**
 * Kept in its own module, away from the provider component: a file that exports both a
 * component and a non-component breaks React Fast Refresh.
 */
export const LanguageContext = createContext<LanguageContextValue | null>(null);
