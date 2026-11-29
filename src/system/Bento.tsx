import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  Blocks,
  FlaskConical,
  Languages,
  Layers,
  SearchCode,
  Sparkles,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { caseStudyLink, highlights, stackLine } from '../content/highlights';
import type { Highlight } from '../content/highlights';
import { playgroundProjects } from '../content/projects';
import { ROUTES } from '../routes';
import { useLanguage } from '../i18n/useLanguage';
import { Reveal } from './Reveal';
import { Tilt } from './Tilt';

type TileProps = {
  highlight: Highlight;
  icon: LucideIcon;
  size: 'hero' | 'wide' | 'tall' | 'small';
  to?: string;
  linkLabel?: string;
  delay: number;
  children?: ReactNode;
};

/**
 * One bento tile. When it links somewhere, the link's name is a short action
 * ("Read case study") described by the tile title, so each project keeps exactly one
 * link that carries its name — the project card below.
 */
const Tile = ({
  highlight,
  icon: Icon,
  size,
  to,
  linkLabel,
  delay,
  children,
}: TileProps) => {
  const { t } = useLanguage();
  const titleId = `bento-${highlight.id}-title`;
  return (
    <Reveal className={`bento__cell bento__cell--${size}`} delay={delay}>
      <Tilt className="bento-tile glass" max={size === 'hero' ? 4 : 6}>
        <p className="telemetry">
          <Icon aria-hidden="true" size={14} strokeWidth={2} />
          {t(highlight.eyebrow)}
        </p>
        <h3 id={titleId} className="bento-tile__title">
          {t(highlight.title)}
        </h3>
        <p className="bento-tile__body">{t(highlight.body)}</p>
        {highlight.metrics && (
          <dl className="bento-metrics">
            {highlight.metrics.map((metric) => (
              <div key={metric.value}>
                <dt>{t(metric.label)}</dt>
                <dd dir="ltr">{metric.value}</dd>
              </div>
            ))}
          </dl>
        )}
        {children}
        {to && linkLabel && (
          <Link to={to} className="bento-tile__link" aria-describedby={titleId}>
            {linkLabel}
            <ArrowUpRight aria-hidden="true" size={16} className="flip-rtl" />
          </Link>
        )}
      </Tilt>
    </Reveal>
  );
};

export const Bento = () => {
  const { t } = useLanguage();
  const read = t(caseStudyLink);
  return (
    <div className="bento">
      <Tile
        highlight={highlights.aiRender}
        icon={Layers}
        size="hero"
        to={ROUTES.project('ai-render')}
        linkLabel={read}
        delay={0}
      >
        <div className="reel-strip" aria-hidden="true">
          {Array.from({ length: 7 }, (_, index) => (
            <span key={index} style={{ animationDelay: `${index * -0.6}s` }} />
          ))}
        </div>
      </Tile>
      <Tile
        highlight={highlights.builder}
        icon={Blocks}
        size="small"
        to={ROUTES.project('ai-app-builder')}
        linkLabel={read}
        delay={0.06}
      />
      <Tile
        highlight={highlights.rag}
        icon={SearchCode}
        size="small"
        to={ROUTES.project('rag-platform')}
        linkLabel={read}
        delay={0.12}
      />
      <Tile highlight={highlights.persian} icon={Languages} size="tall" delay={0.18}>
        <p className="glyph" aria-hidden="true" lang="fa" dir="rtl">
          فا
        </p>
      </Tile>
      {/* Quality before the wide playground tile, so the 4-column grid packs with no hole. */}
      <Tile highlight={highlights.quality} icon={FlaskConical} size="tall" delay={0.24}>
        <div className="ticker" aria-hidden="true">
          <div className="ticker__track">
            {[...stackLine, ...stackLine].map((item, index) => (
              <span key={`${item}-${index}`}>{item}</span>
            ))}
          </div>
        </div>
      </Tile>
      <Tile
        highlight={highlights.playground}
        icon={Sparkles}
        size="wide"
        to={ROUTES.playground}
        linkLabel={t({
          en: `Open ${playgroundProjects.length} live tools`,
          fa: `${playgroundProjects.length.toLocaleString('fa-IR')} ابزار زنده`,
        })}
        delay={0.3}
      />
    </div>
  );
};
