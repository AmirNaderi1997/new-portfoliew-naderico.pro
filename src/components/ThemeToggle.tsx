import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useTheme } from '../theme/useTheme';

/**
 * One button, not a three-way control: dark is the design's default, and the only
 * question a visitor has is "can I make it light". `aria-pressed` carries the state, so
 * the icon is decorative and hidden from assistive technology.
 */
export const ThemeToggle = () => {
  const { t } = useLanguage();
  const { theme, toggleTheme } = useTheme();
  const nextIsLight = theme === 'dark';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-pressed={!nextIsLight}
      aria-label={`${t(ui.switchTheme)}: ${nextIsLight ? t(ui.themeLight) : t(ui.themeDark)}`}
      title={t(ui.switchTheme)}
      className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-border-subtle bg-surface text-fg-muted transition-colors hover:bg-surface-hover hover:text-fg"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="h-[1.1rem] w-[1.1rem]"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
      >
        {nextIsLight ? (
          <>
            <circle cx="12" cy="12" r="4.2" />
            <path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6" />
          </>
        ) : (
          <path d="M20 14.2A8.2 8.2 0 1 1 9.8 4a6.6 6.6 0 0 0 10.2 10.2Z" />
        )}
      </svg>
    </button>
  );
};
