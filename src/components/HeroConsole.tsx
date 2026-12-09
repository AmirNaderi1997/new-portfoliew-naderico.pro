import type { CSSProperties } from 'react';

import { Link } from 'react-router-dom';

import { heroCopy, highlights } from '../content/highlights';
import { ROUTES } from '../routes';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';

const STEPS = ['build', 'test', 'render'] as const;

/**
 * The hero's signature object: a release log for the flagship project.
 *
 * Every figure comes from `highlights.aiRender.metrics`, which in turn comes from the
 * resume. The lines type in once with CSS alone; under reduced motion they are simply
 * there. The log is code, so it reads left to right in both languages.
 */
export const HeroConsole = () => {
  const { t } = useLanguage();
  const metrics = [...highlights.aiRender.metrics].reverse();

  return (
    <figure className="hero-console" aria-label={t(ui.consoleTitle)}>
      <div className="hero-console__bar">
        <span className="dot dot--red" />
        <span className="dot dot--amber" />
        <span className="dot dot--green" />
        <Link
          to={ROUTES.project(highlights.aiRender.id)}
          className="hero-console__title stretched-link"
        >
          ~/ai-render · {t(ui.consoleTitle)}
        </Link>
      </div>
      <div className="hero-console__body" dir="ltr">
        <p
          className="console-line console-line--cmd"
          style={{ '--i': 0 } as CSSProperties}
        >
          <span className="console-prompt">$</span> make ship{' '}
          <span className="console-flag">--prod</span>
        </p>
        {metrics.map((metric, index) => (
          <p
            key={metric.value}
            className="console-line"
            style={{ '--i': index + 1 } as CSSProperties}
          >
            <span className="console-step">{STEPS[index] ?? 'step'}</span>
            <span className="console-ok">✓</span>
            <strong>{metric.value}</strong>
            <span dir="auto" className="console-muted">
              {t(metric.label)}
            </span>
          </p>
        ))}
        <p
          className="console-line console-line--done"
          style={{ '--i': metrics.length + 1 } as CSSProperties}
        >
          <span className="console-live" aria-hidden="true" />
          <span dir="auto">{t(ui.consoleShipped)}</span>
          <span className="console-cursor" aria-hidden="true" />
        </p>
      </div>
      <figcaption className="hero-console__pipeline" dir="auto">
        {t(heroCopy.coreCaption)}
      </figcaption>
    </figure>
  );
};
