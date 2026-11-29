import { NavLink, Link } from 'react-router-dom';
import type { ReactNode } from 'react';

import { profile } from '../content/profile';
import { ROUTES } from '../routes';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { LanguageSwitch } from './LanguageSwitch';
import { ThemeToggle } from './ThemeToggle';
import { Cursor } from '../system/Cursor';
import { SmoothScroll } from '../system/SmoothScroll';

const navItemClass = ({ isActive }: { isActive: boolean }): string =>
  [
    'site-nav__link rounded-full px-3 py-1.5 text-sm font-medium transition-colors',
    isActive
      ? 'bg-accent-soft text-accent'
      : 'text-fg-muted hover:bg-surface-hover hover:text-fg',
  ].join(' ');

/**
 * The page shell: skip link, sticky header, nav, footer.
 *
 * Layout uses logical properties throughout (start/end, ms/me, text-start) so Persian
 * mirrors from the `dir` attribute alone — there is no second stylesheet and no
 * `language === 'fa'` branch anywhere in the layout.
 */
export const Layout = ({ children }: { children: ReactNode }) => {
  const { t } = useLanguage();

  return (
    <div className="flex min-h-screen flex-col text-start">
      <div className="ambient" aria-hidden="true" data-print="hide">
        <span className="ambient__blob ambient__blob--signal" />
        <span className="ambient__blob ambient__blob--ice" />
        <span className="ambient__blob ambient__blob--heat" />
      </div>
      <div className="grain" aria-hidden="true" data-print="hide" />
      <SmoothScroll />
      <Cursor />
      <a
        href="#main"
        data-print="hide"
        className="absolute start-3 top-3 z-50 -translate-y-24 rounded-md bg-accent px-3 py-2 text-sm font-medium text-accent-contrast transition-transform focus:translate-y-0"
      >
        {t(ui.skipToContent)}
      </a>

      <header data-print="hide" className="site-header sticky top-0 z-40">
        <div className="site-header__inner mx-auto flex w-full flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
          <Link
            to={ROUTES.home}
            aria-label={t(profile.name)}
            className="site-brand me-auto inline-flex items-center gap-2.5 text-sm font-semibold tracking-tight"
          >
            <span className="site-brand__mark" aria-hidden="true">
              AN
            </span>
            <span className="site-brand__name">{t(profile.name)}</span>
          </Link>

          <nav
            aria-label={t(ui.mainNavigation)}
            className="site-nav order-last w-full sm:order-none sm:w-auto"
          >
            <ul className="site-nav__list -ms-2 flex flex-wrap items-center gap-0.5">
              <li>
                <NavLink to={ROUTES.home} end className={navItemClass}>
                  {t(ui.navHome)}
                </NavLink>
              </li>
              <li>
                <NavLink to={ROUTES.projects} className={navItemClass}>
                  {t(ui.navProjects)}
                </NavLink>
              </li>
              <li>
                <NavLink to={ROUTES.skills} className={navItemClass}>
                  {t(ui.navSkills)}
                </NavLink>
              </li>
              <li>
                <NavLink to={ROUTES.resume} className={navItemClass}>
                  {t(ui.navResume)}
                </NavLink>
              </li>
              <li>
                <NavLink to={ROUTES.playground} className={navItemClass}>
                  {t(ui.navPlayground)}
                </NavLink>
              </li>
            </ul>
          </nav>

          <div className="site-controls flex items-center gap-2">
            <LanguageSwitch />
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main
        id="main"
        className="site-main relative z-10 mx-auto w-full max-w-6xl grow px-4 py-8 sm:px-6 sm:py-12"
      >
        {children}
      </main>

      <footer
        data-print="hide"
        className="site-footer relative z-10 mt-12 border-t border-border-subtle py-8 text-sm text-fg-muted"
      >
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-4 sm:px-6">
          <p>
            © {new Date().getFullYear()} {t(profile.name)}
          </p>
          <p className="telemetry" aria-hidden="true">
            <span className="pulse" /> naderico.pro · v2026.11
          </p>
          <p>{t(ui.footerBuiltWith)}</p>
        </div>
      </footer>
    </div>
  );
};
