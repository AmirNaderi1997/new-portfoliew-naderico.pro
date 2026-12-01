import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

import resumeEn from '../../content/resume-en.md?raw';
import resumeFa from '../../content/resume-fa.md?raw';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

const RESUME: Record<'en' | 'fa', string> = { en: resumeEn, fa: resumeFa };

const hideBrackets = (md: string): string =>
  md
    .replace(/`\[.*?\]`/g, '')
    .replace(/[ ·]+$/gm, '')
    .replace(/\n{3,}/g, '\n\n');
export const ResumePage = () => {
  const { t, language } = useLanguage();
  useSeo({
    title: t(seo.resumeTitle),
    description: t(seo.resumeDescription),
    path: 'resume',
  });

  return (
    <>
      <header
        data-print="hide"
        className="page-intro flex flex-wrap items-end justify-between gap-4"
      >
        <div>
          <h1 className="page-title">{t(ui.resumeHeading)}</h1>
          <p className="mt-2 text-sm text-fg-subtle">{t(ui.printHint)}</p>
        </div>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center justify-center rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-accent-contrast transition-colors hover:bg-accent-hover"
        >
          {t(ui.downloadPdf)}
        </button>
      </header>

      {/*
        Typographic styles are applied here rather than inside the markdown, so the same
        file renders as a document on screen and as a CV on paper. `prose-table` keeps
        the skills table readable at 360px by letting it scroll rather than squashing.
      */}
      <div className="resume mt-10">
        <Markdown
          remarkPlugins={[remarkGfm]}
          components={{
            h1: ({ children }) => <h2 className="resume-name">{children}</h2>,
          }}
        >
          {hideBrackets(RESUME[language])}
        </Markdown>
      </div>
    </>
  );
};
