import type { ReactNode } from 'react';

type SectionProps = {
  id: string;
  title: string;
  /** A line under the heading, for context. */
  description?: string;
  /** A link or button placed opposite the heading. */
  action?: ReactNode;
  children: ReactNode;
};

export const Section = ({ id, title, description, action, children }: SectionProps) => (
  <section aria-labelledby={`${id}-heading`} className="portfolio-section">
    <div className="section-heading flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2
          id={`${id}-heading`}
          className="text-xl font-semibold tracking-tight sm:text-2xl"
        >
          {title}
        </h2>
        {description && (
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-fg-muted">
            {description}
          </p>
        )}
      </div>
      {action}
    </div>
    <div className="mt-7">{children}</div>
  </section>
);
