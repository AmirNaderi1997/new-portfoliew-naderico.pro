import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';

/**
 * Two page-wide touches, wired once from the layout:
 *
 * - Spotlight: any `[data-spotlight]` element gets `--mx`/`--my` set to the pointer, so
 *   its CSS can draw a soft glow that follows the cursor.
 * - Reveal: `[data-reveal]` elements fade up the first time they scroll into view.
 *   Without IntersectionObserver, or under reduced motion, they are shown at once.
 */
export const useInteractions = () => {
  const { pathname } = useLocation();

  useEffect(() => {
    const onMove = (event: PointerEvent) => {
      const target = (event.target as Element | null)?.closest?.<HTMLElement>(
        '[data-spotlight]',
      );
      if (!target) return;
      const rect = target.getBoundingClientRect();
      target.style.setProperty('--mx', `${event.clientX - rect.left}px`);
      target.style.setProperty('--my', `${event.clientY - rect.top}px`);
    };
    document.addEventListener('pointermove', onMove, { passive: true });
    return () => document.removeEventListener('pointermove', onMove);
  }, []);

  useEffect(() => {
    const items = Array.from(
      document.querySelectorAll<HTMLElement>('[data-reveal]:not(.is-revealed)'),
    );
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (typeof IntersectionObserver === 'undefined' || reduced) {
      items.forEach((item) => item.classList.add('is-revealed'));
      return;
    }
    document.documentElement.classList.add('reveal-ready');
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-revealed');
            observer.unobserve(entry.target);
          }
        });
      },
      { rootMargin: '0px 0px -8% 0px', threshold: 0.08 },
    );
    items.forEach((item) => observer.observe(item));
    // Printing never scrolls, so show everything first.
    const revealAll = () =>
      document
        .querySelectorAll('[data-reveal]')
        .forEach((item) => item.classList.add('is-revealed'));
    window.addEventListener('beforeprint', revealAll);
    return () => {
      observer.disconnect();
      window.removeEventListener('beforeprint', revealAll);
    };
  }, [pathname]);
};
