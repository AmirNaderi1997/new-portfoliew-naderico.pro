import { useEffect, useRef } from 'react';

import { useFinePointer, useReducedMotion } from './capability';

const INTERACTIVE = 'a, button, [role="button"], input, select, textarea, label, summary';

/**
 * A soft ring that trails the mouse and grows over interactive elements. It is purely
 * decorative: the system cursor stays visible, keyboard focus is untouched, and the
 * ring never renders on touch devices or with reduced motion.
 */
export const Cursor = () => {
  const fine = useFinePointer();
  const reduced = useReducedMotion();
  const ring = useRef<HTMLDivElement>(null);
  const dot = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!fine || reduced) return;
    const r = ring.current;
    const d = dot.current;
    if (!r || !d) return;
    let x = -100;
    let y = -100;
    let rx = x;
    let ry = y;
    let frame = 0;
    const move = (event: PointerEvent) => {
      x = event.clientX;
      y = event.clientY;
      d.style.transform = `translate3d(${x}px, ${y}px, 0)`;
      const target =
        event.target instanceof Element ? event.target.closest(INTERACTIVE) : null;
      r.dataset.state = target ? 'link' : 'idle';
      r.dataset.visible = 'true';
      d.dataset.visible = 'true';
    };
    const leave = () => {
      r.dataset.visible = 'false';
      d.dataset.visible = 'false';
    };
    const down = () => (r.dataset.pressed = 'true');
    const up = () => (r.dataset.pressed = 'false');
    const loop = () => {
      rx += (x - rx) * 0.18;
      ry += (y - ry) * 0.18;
      r.style.transform = `translate3d(${rx}px, ${ry}px, 0)`;
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    window.addEventListener('pointermove', move, { passive: true });
    window.addEventListener('pointerdown', down);
    window.addEventListener('pointerup', up);
    document.documentElement.addEventListener('pointerleave', leave);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerdown', down);
      window.removeEventListener('pointerup', up);
      document.documentElement.removeEventListener('pointerleave', leave);
    };
  }, [fine, reduced]);

  if (!fine || reduced) return null;
  return (
    <>
      <div ref={ring} className="cursor-ring" data-visible="false" aria-hidden="true" />
      <div ref={dot} className="cursor-dot" data-visible="false" aria-hidden="true" />
    </>
  );
};
