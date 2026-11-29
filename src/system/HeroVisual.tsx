import { Suspense, lazy, useEffect, useRef, useState } from 'react';

import { useTheme } from '../theme/useTheme';
import { canRenderRich3D } from './capability';
import type { SignalPalette } from './SignalCore';

const SignalCore = lazy(() => import('./SignalCore'));

const readPalette = (): SignalPalette => {
  const styles = getComputedStyle(document.documentElement);
  const token = (name: string, fallback: string) =>
    styles.getPropertyValue(name).trim() || fallback;
  return {
    signal: token('--accent', '#8de8c1'),
    heat: token('--accent-2', '#ffb86b'),
    ice: token('--accent-3', '#7cc4ff'),
  };
};

/**
 * The hero's visual. On capable devices it lazy-loads the WebGL signal core once the
 * hero is on screen and the browser is idle; the render loop pauses whenever the hero
 * scrolls away or the tab is hidden. Everywhere else, and until the 3D is ready, a CSS
 * orb with the same palette stands in, so there is never an empty box.
 */
export const HeroVisual = () => {
  const host = useRef<HTMLDivElement>(null);
  const { theme } = useTheme();
  const [rich] = useState(canRenderRich3D);
  const [load, setLoad] = useState(false);
  const [onScreen, setOnScreen] = useState(true);
  const [tabVisible, setTabVisible] = useState(true);
  const [ready, setReady] = useState(false);
  const [palette, setPalette] = useState<SignalPalette | null>(null);

  useEffect(() => {
    if (!rich) return;
    // Wait one frame so the token values reflect the theme that was just applied.
    const id = requestAnimationFrame(() => setPalette(readPalette()));
    return () => cancelAnimationFrame(id);
  }, [rich, theme]);

  useEffect(() => {
    const element = host.current;
    if (!rich || !element) return;
    const observer = new IntersectionObserver(([entry]) => {
      setOnScreen(Boolean(entry?.isIntersecting));
      if (entry?.isIntersecting) setLoad(true);
    });
    observer.observe(element);
    const onVisibility = () => setTabVisible(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      observer.disconnect();
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [rich]);

  return (
    <div
      ref={host}
      className={`signal-stage${ready ? ' signal-stage--ready' : ''}`}
      aria-hidden="true"
    >
      <div className="signal-orb">
        <span className="signal-orb__ring" />
        <span className="signal-orb__ring signal-orb__ring--two" />
        <span className="signal-orb__core" />
      </div>
      {rich && load && palette && (
        <Suspense fallback={null}>
          <div className="signal-canvas">
            <SignalCore
              palette={palette}
              light={theme === 'light'}
              active={onScreen && tabVisible}
              onReady={() => setReady(true)}
            />
          </div>
        </Suspense>
      )}
    </div>
  );
};
