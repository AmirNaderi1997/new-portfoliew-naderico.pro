import type { ExperienceEntry } from './types';

/**
 * Source: content/resume-en.md / resume-fa.md (Experience / سوابق کاری).
 *
 * The resume carries one role, with its start year bracketed as `[start year]` and a
 * trailing note asking for employed roles to be added. Both are preserved: the bracket
 * is shown as written rather than guessed at, because inventing a date on a CV is the
 * one unforgivable error in a portfolio.
 *
 * To add employment history: put it in both resumes first, then mirror it here.
 */
export const experience: readonly ExperienceEntry[] = [
  {
    id: 'independent',
    role: {
      en: 'Independent Software Engineer: AI products & backend systems',
      fa: 'مهندس نرم‌افزار مستقل: محصولات هوش مصنوعی و سیستم‌های بک‌اند',
    },
    organization: {
      en: 'Self-employed · Remote',
      fa: 'مستقل · دورکاری',
    },
    period: {
      en: '[start year] – Present',
      fa: '[سال شروع] تاکنون',
    },
    highlights: {
      en: [
        'Design, build and deploy full-stack products for clients and my own ventures, from data model to VPS, including the projects above.',
        'Typical engagement: FastAPI service + PostgreSQL + Redis workers, React/TypeScript UI, LLM/speech integration, Dockerized deploy behind Nginx with TLS.',
        'Write the planning layer alongside the code (skills map, roadmap, release checklist, task prompts) so AI coding agents and collaborators can pick up work safely.',
      ],
      fa: [
        'طراحی، توسعه و استقرار محصولات فول‌استک برای کارفرمایان و پروژه‌های شخصی، از مدل داده تا سرور، شامل پروژه‌های بالا.',
        'الگوی رایج: سرویس FastAPI + PostgreSQL + ورکرهای Redis، رابط React/TypeScript، یکپارچه‌سازی LLM و گفتار، و استقرار Docker پشت Nginx با TLS.',
        'نگارش لایه برنامه‌ریزی در کنار کد (نقشه مهارت، نقشه راه، چک‌لیست انتشار و پرامپت‌های تسک) تا ایجنت‌های هوش مصنوعی و همکاران بتوانند با اطمینان کار را ادامه دهند.',
      ],
    },
  },
];

/** True while `experience` holds nothing but placeholders, so the UI can hide the section. */
export const experienceIsPlaceholder = experience.every((entry) =>
  entry.role.en.includes('[placeholder]'),
);
