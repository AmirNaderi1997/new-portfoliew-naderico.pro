import { useSyncExternalStore } from 'react';

/**
 * Device and preference checks for the decorative layer (3D, smooth scroll, cursor).
 * Everything here answers "no" in jsdom and on the server, so tests and the static
 * fallback always render the plain, accessible page.
 */

const isBrowser = typeof window !== 'undefined' && typeof navigator !== 'undefined';
const isTestDom = isBrowser && /jsdom/i.test(navigator.userAgent);

const query = (media: string): MediaQueryList | null =>
  isBrowser && typeof window.matchMedia === 'function' ? window.matchMedia(media) : null;

const subscribeTo = (media: string) => (onChange: () => void) => {
  const list = query(media);
  list?.addEventListener('change', onChange);
  return () => list?.removeEventListener('change', onChange);
};

const REDUCED = '(prefers-reduced-motion: reduce)';
const FINE_POINTER = '(hover: hover) and (pointer: fine)';

export const prefersReducedMotion = (): boolean =>
  isTestDom || Boolean(query(REDUCED)?.matches);

/** Re-renders when the user flips the OS "reduce motion" setting. */
export const useReducedMotion = (): boolean =>
  useSyncExternalStore(subscribeTo(REDUCED), prefersReducedMotion, () => true);

export const hasFinePointer = (): boolean =>
  !isTestDom && Boolean(query(FINE_POINTER)?.matches);

export const useFinePointer = (): boolean =>
  useSyncExternalStore(subscribeTo(FINE_POINTER), hasFinePointer, () => false);

type NavigatorHints = Navigator & {
  deviceMemory?: number;
  connection?: { saveData?: boolean };
};

const supportsWebGL = (): boolean => {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') ?? canvas.getContext('webgl'));
  } catch {
    return false;
  }
};

/**
 * The hero's 3D only runs on devices that will hold 60 fps without draining a phone:
 * WebGL present, motion allowed, Save-Data off, and at least 4 cores / 4 GB when the
 * browser reports them. Everyone else gets the CSS orb, which carries the same idea.
 */
export const canRenderRich3D = (): boolean => {
  if (!isBrowser || isTestDom || prefersReducedMotion()) return false;
  const hints = navigator as NavigatorHints;
  if (hints.connection?.saveData) return false;
  if ((navigator.hardwareConcurrency || 8) < 4) return false;
  if ((hints.deviceMemory ?? 8) < 4) return false;
  return supportsWebGL();
};
