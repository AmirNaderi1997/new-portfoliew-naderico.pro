import { useState } from 'react';
import { useLanguage } from '../i18n/useLanguage';
import { ui } from '../i18n/ui';
import { useTheme } from '../theme/useTheme';

/** A causal pipeline: incoming data, a processing service, and an assembled product. */
export const SystemLayersVector = () => (
  <svg
    className="system-sculpture system-layers"
    viewBox="0 0 480 260"
    fill="none"
    aria-hidden="true"
  >
    <path d="M94 130H196M284 130H340" className="pipeline-line" />
    <path d="m186 125 8 5-8 5m144-10 8 5-8 5" className="pipeline-line" />
    <g className="pipeline-data">
      {[0, 1, 2].map((index) => (
        <g
          key={index}
          className="pipeline-datum"
          transform={`translate(${34 + index * 9} ${71 + index * 34})`}
        >
          <rect width="56" height="24" rx="7" className="pipeline-data-face" />
          <circle cx="11" cy="12" r="3" className="pipeline-ink" />
          <path d="M21 9h23M21 15h15" className="pipeline-detail" />
        </g>
      ))}
    </g>
    <rect x="196" y="83" width="88" height="94" rx="22" className="pipeline-service" />
    <g transform="translate(240 130)">
      <g className="pipeline-gear">
        <path
          d="m-8-29 3-7h10l3 7 9 4 7-2 7 7-2 8 4 8 7 3v10l-7 3-4 9 2 7-7 7-8-2-8 4-3 7H-5l-3-7-9-4-7 2-7-7 2-8-4-8-7-3v-10l7-3 4-9-2-7 7-7 8 2 8-4Z"
          className="pipeline-gear-face"
        />
        <circle r="12" className="pipeline-gear-hole" />
      </g>
    </g>
    <rect x="340" y="67" width="112" height="126" rx="13" className="pipeline-window" />
    <path d="M340 91h112" className="pipeline-detail" />
    <circle cx="353" cy="79" r="2.5" className="pipeline-ink" />
    <circle cx="363" cy="79" r="2.5" className="pipeline-ink" />
    <g className="pipeline-output">
      <rect
        x="352"
        y="104"
        width="88"
        height="40"
        rx="6"
        className="pipeline-product-main"
      />
      <rect
        x="352"
        y="153"
        width="39"
        height="25"
        rx="5"
        className="pipeline-product-small"
      />
      <rect
        x="400"
        y="153"
        width="40"
        height="25"
        rx="5"
        className="pipeline-product-small"
      />
    </g>
    <g className="pipeline-success">
      <circle cx="443" cy="72" r="14" className="pipeline-check-face" />
      <path d="m437 72 4 4 8-8" className="pipeline-check" />
    </g>
    <g className="pipeline-packets" />
  </svg>
);

export const SystemSculpture = () => {
  const [paused, setPaused] = useState(false);
  const { t } = useLanguage();
  const { theme } = useTheme();
  const base = `${import.meta.env.BASE_URL}illustrations/system-flow-${theme}`;
  return (
    <figure className="mosaic-object system-flow">
      <picture>
        <source media="(prefers-reduced-motion: reduce)" srcSet={`${base}.png`} />
        <img
          src={`${base}.${paused ? 'png' : 'gif'}`}
          width="480"
          height="260"
          alt={t(ui.systemLayers)}
        />
      </picture>
      <figcaption className="flow-legend">
        <span>{t(ui.flowData)}</span>
        <span>{t(ui.flowService)}</span>
        <span>{t(ui.flowProduct)}</span>
      </figcaption>
      <button type="button" onClick={() => setPaused(!paused)} className="flow-control">
        {t(paused ? ui.playAnimation : ui.pauseAnimation)}
      </button>
    </figure>
  );
};
