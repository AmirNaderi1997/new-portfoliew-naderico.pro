import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { motion } from 'motion/react';

import { useReducedMotion } from './capability';

type RevealProps = {
  children: ReactNode;
  className?: string;
  /** Seconds; use multiples of 0.06 for the shared stagger rhythm. */
  delay?: number;
  as?: 'div' | 'section' | 'li';
};

const EASE = [0.16, 1, 0.3, 1] as const;

/**
 * Rises into place the first time it scrolls into view. The content is in the DOM and
 * readable from the start; only opacity and a short translate animate, and nothing
 * animates at all for reduced-motion users or in tests.
 *
 * A fast fling can carry an element through the viewport between two observer ticks,
 * so anything that is already above the viewport also counts as seen. Content is never
 * left hidden because an animation trigger was missed.
 */
export const Reveal = ({ children, className, delay = 0, as = 'div' }: RevealProps) => {
  const reduced = useReducedMotion();
  const ref = useRef<HTMLElement>(null);
  // Without IntersectionObserver there is no trigger, so show the content at once.
  const [shown, setShown] = useState(() => typeof IntersectionObserver === 'undefined');

  useEffect(() => {
    const element = ref.current;
    if (reduced || shown || !element) return;
    const observer = new IntersectionObserver((entries) => {
      if (
        entries.some((entry) => entry.isIntersecting || entry.boundingClientRect.top < 0)
      ) {
        setShown(true);
        observer.disconnect();
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [reduced, shown]);

  if (reduced) {
    const Tag = as;
    return <Tag className={className}>{children}</Tag>;
  }
  const Tag = motion[as];
  return (
    <Tag
      ref={ref as never}
      className={className}
      initial={{ opacity: 0, y: 24 }}
      animate={shown ? { opacity: 1, y: 0 } : { opacity: 0, y: 24 }}
      transition={{ duration: 0.64, ease: EASE, delay: shown ? delay : 0 }}
    >
      {children}
    </Tag>
  );
};
