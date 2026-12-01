import { Clock3, Moon, Sun } from 'lucide-react';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useTheme } from '../theme/useTheme';
import type { ThemePreference } from '../theme/theme';

/** Native selection keeps automatic scheduling and manual overrides in one compact control. */
export const ThemeToggle = () => {
  const { t } = useLanguage();
  const { preference, setPreference } = useTheme();
  const Icon = preference === 'auto' ? Clock3 : preference === 'dark' ? Moon : Sun;
  return (
    <label className="theme-picker" title={t(ui.themeSchedule)}>
      <Icon size={16} aria-hidden="true" />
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
