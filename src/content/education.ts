import type { EducationEntry } from './types';

/**
 * Source: content/resume-en.md / resume-fa.md (Education / تحصیلات).
 *
 * The resume gives the degree inside brackets and no dates. The degree is shown with the
 * brackets dropped; the period keeps the resume's bracket convention, because the resume
 * does not state it and a portfolio must not invent one.
 */
export const education: readonly EducationEntry[] = [
  {
    id: 'arak',
    degree: {
      en: 'Materials and Metallurgical Engineering',
      fa: 'مهندسی مواد و متالورژی',
    },
    institution: {
      en: 'Arak University',
      fa: 'دانشگاه اراک',
    },
    period: {
      en: '[dates not stated in the resume]',
      fa: '[تاریخ در رزومه ذکر نشده]',
    },
  },
];

/** True while `education` holds nothing but placeholders, so the UI can hide the section. */
export const educationIsPlaceholder = education.every((entry) =>
  entry.degree.en.includes('[placeholder]'),
);
