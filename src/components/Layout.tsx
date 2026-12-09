import { NavLink, Link } from 'react-router-dom';
import type { ReactNode } from 'react';
import { ArrowUp, Search } from 'lucide-react';

import { profile } from '../content/profile';
import { ROUTES } from '../routes';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { LanguageSwitch } from './LanguageSwitch';
import { ThemeToggle } from './ThemeToggle';
import { Aurora } from './Aurora';
import { CommandPalette } from './CommandPalette';
import { openCommandPalette } from './paletteEvents';
import { useInteractions } from './useInteractions';

const navItemClass = ({ isActive }: { isActive: boolean }): string =>
  ['site-nav__link', isActive ? 'is-active' : ''].join(' ');

const NAV = [
  { to: ROUTES.home, label: ui.navHome, end: true },
  { to: ROUTES.projects, label: ui.navProjects },
  { to: ROUTES.skills, label: ui.navSkills },
  { to: ROUTES.resume, label: ui.navResume },
  { to: ROUTES.playground, label: ui.navPlayground },
] as const;

/**
 * The page shell: skip link, a floating glass header, the command palette, and the footer.
 *
 * Layout uses logical properties throughout (start/end, inline/block) so Persian mirrors
 * from the `dir` attribute alone — there is no second stylesheet and no
 * `language === 'fa'` branch anywhere in the layout.
 */
export const Layout = ({ children }: { children: ReactNode }) => {
  const { t } = useLanguage();
  useInteractions();
  const isMac =
    typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform);

  return (
    <div className="site-shell">
      <Aurora />
      <a href="#main" data-print="hide" className="skip-link">
        {t(ui.skipToContent)}
      </a>

      <header data-print="hide" className="site-header">
        <div className="site-header__inner">
          <Link to={ROUTES.home} aria-label={t(profile.name)} className="site-brand">
            <span className="site-brand__mark" aria-hidden="true">
              AN
            </span>
            <span className="site-brand__name">{t(profile.name)}</span>
          </Link>

          <nav aria-label={t(ui.mainNavigation)} className="site-nav">
            <ul className="site-nav__list">
              {NAV.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={'end' in item ? item.end : false}
                    className={navItemClass}
                  >
                    {t(item.label)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>

          <div className="site-controls">
            <button
              type="button"
              className="palette-trigger"
              onClick={openCommandPalette}
              aria-label={t(ui.paletteOpen)}
              aria-keyshortcuts="Control+K Meta+K"
            >
              <Search size={16} aria-hidden="true" />
              <span className="palette-trigger__text">{t(ui.paletteOpen)}</span>
              <kbd aria-hidden="true">{isMac ? '⌘K' : 'Ctrl K'}</kbd>
            </button>
            <LanguageSwitch />
            <ThemeToggle />
          </div>
        </div>
      </header>

      <CommandPalette />

      <main id="main" className="site-main">
        {children}
      </main>

      <footer data-print="hide" className="site-footer">
        <div className="site-footer__inner">
          <p className="site-footer__name">
            <span className="site-brand__mark" aria-hidden="true">
              AN
            </span>
            © {new Date().getFullYear()} {t(profile.name)}
          </p>
          <p className="site-footer__built">{t(ui.footerBuiltWith)}</p>
          <a href="#main" className="site-footer__top">
            <ArrowUp size={16} aria-hidden="true" />
            {t(ui.backToTop)}
          </a>
        </div>
      </footer>
    </div>
  );
};
