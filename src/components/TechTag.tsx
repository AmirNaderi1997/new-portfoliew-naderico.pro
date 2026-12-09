/**
 * A technology name or skill label.
 *
 * `dir="auto"` rather than a hard-coded direction: the browser takes the direction from
 * the first strong character, so "FastAPI" stays LTR inside Persian prose while a
 * genuinely Persian label like "احراز هویت دومرحله‌ای TOTP" still reads right-to-left.
 */
export const TechTag = ({ children }: { children: string }) => (
  <span
    dir="auto"
    className="tech-tag"
  >
    {children}
  </span>
);
