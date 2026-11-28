/** Project-specific, lightweight illustrations; decorative, with no duplicate accessible content. */
export const ProjectArtwork = ({ slug }: { slug: string }) => {
  const kind = slug.includes('render')
    ? 'film'
    : slug.includes('builder')
      ? 'builder'
      : slug.includes('rag')
        ? 'search'
        : slug.includes('ssh')
          ? 'network'
          : 'route';
  return (
    <div className={`project-art project-art--${kind}`} aria-hidden="true" dir="ltr">
      {kind === 'film' ? (
        <>
          <div className="art-film">
            <span>AI Render</span>
            <i />
            <b>▶</b>
          </div>
          <div className="art-timeline">
            <i />
            <i />
            <i />
            <i />
          </div>
        </>
      ) : kind === 'builder' ? (
        <>
          <div className="art-window">
            <span />
            <span />
            <span />
            <div className="art-window-body">
              <i />
              <i />
              <i />
            </div>
          </div>
          <div className="art-command">Build something.</div>
        </>
      ) : kind === 'search' ? (
        <>
          <div className="art-document art-document--back" />
          <div className="art-document">
            <i />
            <i />
            <i />
            <i />
          </div>
          <div className="art-search">⌕</div>
        </>
      ) : (
        <>
          <svg viewBox="0 0 320 170">
            <path
              d="M60 85H160M160 85L250 35M160 85L250 135"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeDasharray="5 6"
            />
            <circle cx="60" cy="85" r="28" />
            <circle cx="160" cy="85" r="18" />
            <circle cx="250" cy="35" r="16" />
            <circle cx="250" cy="135" r="16" />
          </svg>
          <span className="art-network-label">
            {kind === 'network' ? 'Secure by design' : 'Connected, everywhere'}
          </span>
        </>
      )}
    </div>
  );
};
