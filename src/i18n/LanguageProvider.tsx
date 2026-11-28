import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';

import type { Language, Localized } from '../content/types';
import { LanguageContext } from './LanguageContext';
import type { LanguageContextValue } from './LanguageContext';
import {
  DIRECTION,
  applyLanguageToDocument,
  persistLanguage,
  resolveInitialLanguage,
} from './language';

export const LanguageProvider = ({ children }: { children: ReactNode }) => {
  const [language, setLanguageState] = useState<Language>(resolveInitialLanguage);

  // The document element is the single source of truth for lang/dir, so the font stack
  // and the mirrored layout follow from one place.
  useEffect(() => {
    applyLanguageToDocument(language);
  }, [language]);

  const setLanguage = useCallback((next: Language) => {
    setLanguageState(next);
    persistLanguage(next);
  }, []);

  const toggleLanguage = useCallback(() => {
    setLanguageState((current) => {
      const next: Language = current === 'en' ? 'fa' : 'en';
      persistLanguage(next);
      return next;
    });
  }, []);

  const value = useMemo<LanguageContextValue>(
    () => ({
      language,
      direction: DIRECTION[language],
      setLanguage,
      toggleLanguage,
      t: <T,>(localized: Localized<T>) => localized[language],
    }),
    [language, setLanguage, toggleLanguage],
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
};
