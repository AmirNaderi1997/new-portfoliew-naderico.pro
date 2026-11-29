import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import type Lenis from 'lenis';

import { useFinePointer, useReducedMotion } from './capability';

/**
 * Lenis smooth scrolling for mouse and trackpad users who allow motion. Touch devices
 * keep native momentum scrolling, which is already smooth and which Lenis would only
 * fight. Also returns to the top on every route change, which the router does not do.
 */
export const SmoothScroll = () => {
  const reduced = useReducedMotion();
  const fine = useFinePointer();
  const lenis = useRef<Lenis | null>(null);
  const { pathname } = useLocation();

  useEffect(() => {
    if (reduced || !fine) return;
    let frame = 0;
    let disposed = false;
    void import('lenis').then(({ default: LenisClass }) => {
      if (disposed) return;
      const instance = new LenisClass({ lerp: 0.1, wheelMultiplier: 1, anchors: true });
      lenis.current = instance;
      document.documentElement.classList.add('lenis');
      const raf = (time: number) => {
        instance.raf(time);
        frame = requestAnimationFrame(raf);
      };
      frame = requestAnimationFrame(raf);
    });
    return () => {
      disposed = true;
      cancelAnimationFrame(frame);
      lenis.current?.destroy();
      lenis.current = null;
      document.documentElement.classList.remove('lenis');
    };
  }, [reduced, fine]);

  useEffect(() => {
    if (lenis.current) lenis.current.scrollTo(0, { immediate: true });
    else if (typeof window.scrollTo === 'function' && !/jsdom/i.test(navigator.userAgent))
      window.scrollTo(0, 0);
  }, [pathname]);

  return null;
};
