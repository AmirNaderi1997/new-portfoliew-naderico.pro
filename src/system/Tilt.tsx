import { useRef } from 'react';
import type { PointerEvent, ReactNode } from 'react';
import { motion, useMotionTemplate, useMotionValue, useSpring } from 'motion/react';

import { useFinePointer, useReducedMotion } from './capability';

type TiltProps = {
  children: ReactNode;
  className?: string;
  /** Maximum rotation in degrees. */
  max?: number;
};

const SPRING = { stiffness: 180, damping: 18, mass: 0.6 };

/**
 * A card that tilts toward the pointer and carries a soft spotlight under it. Mouse
 * only; touch and reduced-motion users get the static card. Purely presentational:
 * the child keeps its own semantics (links, headings) untouched.
 */
export const Tilt = ({ children, className = '', max = 7 }: TiltProps) => {
  const fine = useFinePointer();
  const reduced = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const rx = useSpring(useMotionValue(0), SPRING);
  const ry = useSpring(useMotionValue(0), SPRING);
  const mx = useMotionValue(50);
  const my = useMotionValue(50);
  const spotlight = useMotionTemplate`radial-gradient(420px circle at ${mx}% ${my}%, var(--spotlight), transparent 60%)`;

  if (!fine || reduced) {
    return <div className={`tilt ${className}`}>{children}</div>;
  }

  const move = (event: PointerEvent<HTMLDivElement>) => {
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return;
    const px = (event.clientX - rect.left) / rect.width;
    const py = (event.clientY - rect.top) / rect.height;
    // `dir` does not change physics: the edge under the pointer always dips.
    ry.set((px - 0.5) * max * 2);
    rx.set((0.5 - py) * max * 2);
    mx.set(px * 100);
    my.set(py * 100);
  };
  const leave = () => {
    rx.set(0);
    ry.set(0);
  };

  return (
    <motion.div
      ref={ref}
      className={`tilt tilt--live ${className}`}
      onPointerMove={move}
      onPointerLeave={leave}
      style={{ rotateX: rx, rotateY: ry, transformPerspective: 900 }}
    >
      {children}
      <motion.span
        className="tilt__spotlight"
        style={{ background: spotlight }}
        aria-hidden="true"
      />
    </motion.div>
  );
};
