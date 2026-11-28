import { Link } from 'react-router-dom';

import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

export const NotFoundPage = () => {
  const { t } = useLanguage();
  useSeo({
    title: t(seo.notFoundTitle),
    description: t(ui.notFoundBody),
    path: '404',
  });

  return (
    <div className="motion-rise py-10">
      <p className="text-sm font-semibold text-accent">404</p>
      <h1 className="mt-3 text-3xl font-bold tracking-tight">{t(ui.notFoundTitle)}</h1>
      <p className="mt-3 text-sm text-fg-muted">{t(ui.notFoundBody)}</p>
      <Link
        to={ROUTES.home}
        className="mt-6 inline-flex items-center justify-center rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-accent-contrast transition-colors hover:bg-accent-hover"
      >
        {t(ui.backHome)}
      </Link>
    </div>
  );
};
