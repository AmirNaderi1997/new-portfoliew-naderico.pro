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
    <div className="section-heading" data-reveal>
      <div>
        <h2 id={`${id}-heading`}>{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
    <div className="section-body">{children}</div>
  </section>
);
