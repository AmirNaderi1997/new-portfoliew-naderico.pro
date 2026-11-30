import { useState } from 'react';
import { useLanguage } from '../i18n/useLanguage';
import { ui } from '../i18n/ui';
import { useTheme } from '../theme/useTheme';
/** Three connected product layers: data, services and an application, in one small system. */
export const SystemLayersVector = () => (
  <svg
    className="system-sculpture system-layers"
    viewBox="0 0 360 320"
    fill="none"
    aria-hidden="true"
  >
    <ellipse cx="180" cy="279" rx="109" ry="18" className="layers-shadow" />
    <path d="M82 207 180 261 278 207M180 103v158" className="layers-connector" />

    <g transform="translate(180 220)">
      <path
        d="m0-67 119 64v13L0 76-119 10V-3L0-67Z"
        className="layer-edge layer-edge-data"
      />
      <rect
        x="-72"
        y="-72"
        width="144"
        height="144"
        rx="13"
        transform="matrix(.83 .45 -.83 .45 0 -3)"
        className="layer-face layer-data"
      />
      <path d="m-38 0 38 20L38 0" className="layer-detail" />
      <circle cy="20" r="5" className="layer-node" />
      <circle cx="-38" r="5" className="layer-node" />
      <circle cx="38" r="5" className="layer-node" />
    </g>

    <path d="M85 153v42M275 153v42" className="layers-connector" />
    <g transform="translate(180 159)">
      <path
        d="m0-67 119 64v13L0 76-119 10V-3L0-67Z"
        className="layer-edge layer-edge-service"
      />
      <rect
        x="-72"
        y="-72"
        width="144"
        height="144"
        rx="13"
        transform="matrix(.83 .45 -.83 .45 0 -3)"
        className="layer-face layer-service"
      />
      <path d="m-31-9 42 23m-23-33 43 23" className="layer-detail" />
    </g>

    <path d="M85 92v42M275 92v42" className="layers-connector" />
    <g transform="translate(180 98)">
      <path
        d="m0-67 119 64v13L0 76-119 10V-3L0-67Z"
        className="layer-edge layer-edge-app"
      />
      <rect
        x="-72"
        y="-72"
        width="144"
        height="144"
        rx="13"
        transform="matrix(.83 .45 -.83 .45 0 -3)"
        className="layer-face layer-app"
      />
      <rect
        x="-29"
        y="-29"
        width="58"
        height="58"
        rx="8"
        transform="matrix(.83 .45 -.83 .45 0 -3)"
        className="layer-core"
      />
      <path d="m-13-3 13 7 13-7" className="layer-core-mark" />
    </g>
    <circle cx="180" cy="19" r="5" className="layer-node" />
    <path d="M180 29v9" className="layers-connector" />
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
          width="360"
          height="320"
          alt={t(ui.systemLayers)}
        />
      </picture>
      <figcaption>{t(ui.systemLayers)}</figcaption>
      <button type="button" onClick={() => setPaused(!paused)} className="flow-control">
        {t(paused ? ui.playAnimation : ui.pauseAnimation)}
      </button>
    </figure>
  );
};
