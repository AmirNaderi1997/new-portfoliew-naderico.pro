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
    <div
      className="flex items-center gap-0.5 rounded-full border border-border-subtle bg-surface p-0.5"
      role="group"
      aria-label={t(ui.switchLanguage)}
    >
      {LANGUAGES.map((option) => {
        const active = option === language;
        return (
          <button
            key={option}
            type="button"
            onClick={() => setLanguage(option)}
            aria-pressed={active}
            lang={option}
            className={[
              'rounded-full px-2.5 py-1 text-xs font-medium transition-colors',
              active
                ? 'bg-accent text-accent-contrast'
                : 'text-fg-muted hover:bg-surface-hover hover:text-fg',
            ].join(' ')}
          >
            {LANGUAGE_NAME[option]}
          </button>
        );
      })}
    </div>
  );
};
