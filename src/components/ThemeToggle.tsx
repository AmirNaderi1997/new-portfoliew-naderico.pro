import { Moon, Sun } from 'lucide-react';
import { LocalTime } from './LocalTime';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useTheme } from '../theme/useTheme';
import type { ThemePreference } from '../theme/theme';

/** Native selection keeps system appearance and manual overrides in one compact control. */
export const ThemeToggle = () => {
  const { t } = useLanguage();
  const { theme, preference, setPreference } = useTheme();
  const Icon = theme === 'dark' ? Moon : Sun;
  return (
    <label className="theme-picker" title={t(ui.localTime) + ' · ' + t(ui.themeSchedule)}>
      <Icon size={16} aria-hidden="true" />
      <LocalTime />
      <select
        aria-label={t(ui.switchTheme)}
        value={preference}
        onChange={(event) => setPreference(event.target.value as ThemePreference)}
      >
        <option value="auto">{t(ui.themeAuto)}</option>
        <option value="light">{t(ui.themeLight)}</option>
        <option value="dark">{t(ui.themeDark)}</option>
      </select>
    </label>
  );
};
