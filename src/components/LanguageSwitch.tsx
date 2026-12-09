import { LANGUAGES, LANGUAGE_NAME } from '../i18n/language';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';

/**
 * Two real buttons rather than a select: the choice is binary, and `aria-pressed`
 * tells a screen reader which language is active without extra description.
 */
export const LanguageSwitch = () => {
  const { language, setLanguage, t } = useLanguage();

  return (
    <div className="language-switch" role="group" aria-label={t(ui.switchLanguage)}>
      {LANGUAGES.map((option) => {
        const active = option === language;
        return (
          <button
            key={option}
            type="button"
            onClick={() => setLanguage(option)}
            aria-pressed={active}
            lang={option}
            aria-label={LANGUAGE_NAME[option]}
            className="language-switch__option"
          >
            {option === 'en' ? 'EN' : 'فا'}
          </button>
        );
      })}
    </div>
  );
};
