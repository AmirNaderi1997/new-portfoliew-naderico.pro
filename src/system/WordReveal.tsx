import { Fragment, useLayoutEffect, useRef } from 'react';

import { prefersReducedMotion } from './capability';

/**
 * A headline whose words rise in one after another (GSAP, 60 ms stagger). It splits on
 * spaces only, never into letters, so Persian joining and shaping stay intact, and the
 * element's text content is exactly the original string for assistive tech and tests.
 */
export const WordReveal = ({ text, className }: { text: string; className?: string }) => {
  const ref = useRef<HTMLHeadingElement>(null);
  const words = text.split(' ');

  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || prefersReducedMotion()) return;
    let cancelled = false;
    let revert = () => {};
    void import('gsap').then(({ gsap }) => {
      if (cancelled) return;
      const ctx = gsap.context(() => {
        gsap.fromTo(
          element.querySelectorAll('.word-reveal__inner'),
          { yPercent: 110, opacity: 0 },
          {
            yPercent: 0,
            opacity: 1,
            duration: 0.9,
            ease: 'expo.out',
            stagger: 0.06,
            delay: 0.1,
          },
        );
      }, element);
      revert = () => ctx.revert();
    });
    return () => {
      cancelled = true;
      revert();
    };
  }, [text]);

  return (
    <h1 ref={ref} className={className}>
      {words.map((word, index) => (
        // The space is a text node of the heading itself, so the accessible name keeps it.
        <Fragment key={`${word}-${index}`}>
          {index > 0 && ' '}
          <span className="word-reveal">
            <span className="word-reveal__inner">{word}</span>
          </span>
        </Fragment>
      ))}
    </h1>
  );
};
