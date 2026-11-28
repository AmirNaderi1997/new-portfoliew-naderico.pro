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
    className="inline-block rounded-md border border-border-subtle bg-bg-elevated px-2 py-0.5 text-xs text-fg-muted"
  >
    {children}
  </span>
);
