/** A quiet geometric landscape shared by every route. Pure SVG, with no animation. */
export const MosaicBackdrop = () => (
  <div className="mosaic-backdrop" aria-hidden="true" data-print="hide">
    <svg viewBox="0 0 1600 1200" preserveAspectRatio="xMidYMid slice" fill="none">
      <g className="backdrop-lilac">
        <path d="M1160 0h200v200h-200zM1360 200h200v200h-200z" />
        <path d="M1360 0a200 200 0 0 1 200 200h-200zM1160 200h200v200a200 200 0 0 1-200-200Z" />
      </g>
      <g className="backdrop-peach" transform="translate(-140 430)">
        <circle cx="200" cy="200" r="178" stroke="currentColor" strokeWidth="44" />
        <circle cx="200" cy="200" r="105" stroke="currentColor" strokeWidth="18" />
        <path d="M200 0v400M0 200h400" stroke="currentColor" strokeWidth="2" />
      </g>
      <g className="backdrop-sage" transform="translate(1300 790)">
        <path d="M0 0h260v260H0z" stroke="currentColor" strokeWidth="2" />
        <path d="M0 0a260 260 0 0 1 260 260H0z" />
        <path
          d="M0 65h260M0 130h260M0 195h260M65 0v260M130 0v260M195 0v260"
          stroke="var(--bg)"
          strokeWidth="3"
        />
      </g>
    </svg>
  </div>
);
