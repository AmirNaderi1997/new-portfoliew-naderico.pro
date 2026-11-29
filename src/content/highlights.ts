import type { Localized } from './types';

/**
 * Copy for the home page's "Live System" hero and bento grid.
 *
 * Every number and claim here is taken from content/resume-en.md and resume-fa.md:
 * 1080×1920 / 30 fps reels, ~180 modules and 560+ tests (AI Render), 440+ tests
 * (AI App Builder), pgvector search and Persian PDF export (RAG Platform). Nothing is
 * rounded up or invented. Change the resume first, then this file.
 */

export type Metric = { readonly value: string; readonly label: Localized };

export type Highlight = {
  /** Project slug the tile links to, or a route key for non-project tiles. */
  readonly id: string;
  readonly eyebrow: Localized;
  readonly title: Localized;
  readonly body: Localized;
  readonly metrics?: readonly Metric[];
};

export const heroCopy = {
  headline: {
    en: 'Ideas, engineered into real products.',
    fa: 'از یک ایده، تا محصولی واقعی.',
  },
  status: { en: 'status: shipping', fa: 'وضعیت: در حال ساخت' },
  explore: { en: 'Explore the playground', fa: 'کشف آزمایشگاه' },
  coreCaption: {
    en: 'request → api → worker → model → release',
    fa: 'درخواست ← API ← ورکر ← مدل ← انتشار',
  },
} as const;

export const bentoHeading: Localized = { en: 'What I ship', fa: 'آنچه می‌سازم' };
export const bentoNote: Localized = {
  en: 'Production systems, measured by what runs, not by what demos.',
  fa: 'سیستم‌های عملیاتی؛ معیار، چیزی است که واقعاً اجرا می‌شود، نه دمو.',
};

export const caseStudyLink: Localized = { en: 'Read case study', fa: 'مطالعه پروژه' };

export const highlights = {
  aiRender: {
    id: 'ai-render',
    eyebrow: { en: 'flagship · video AI', fa: 'پروژه شاخص · ویدیوی هوشمند' },
    title: {
      en: 'Raw footage in, finished vertical reels out.',
      fa: 'فیلم خام وارد، ریلز عمودی آماده خارج.',
    },
    body: {
      en: 'A JSON Edit Plan drives the render; Persian-tuned transcription, a 100-preset effect catalog and Premiere Pro handoff sit on top.',
      fa: 'یک «طرح تدوین» JSON رندر را هدایت می‌کند؛ تبدیل گفتار بهینه‌شده برای فارسی، کاتالوگ ۱۰۰ افکت و خروجی Premiere Pro روی آن قرار دارد.',
    },
    metrics: [
      { value: '1080×1920', label: { en: '30 fps reels', fa: 'ریلز ۳۰ فریم' } },
      { value: '560+', label: { en: 'pytest tests', fa: 'تست خودکار' } },
      { value: '~180', label: { en: 'Python modules', fa: 'ماژول پایتون' } },
    ],
  },
  builder: {
    id: 'ai-app-builder',
    eyebrow: { en: 'platform · llm agents', fa: 'پلتفرم · عامل‌های LLM' },
    title: {
      en: 'Describe an app. Watch it run.',
      fa: 'اپ را توصیف کنید. اجرایش را ببینید.',
    },
    body: {
      en: 'Streamed code edits from an LLM orchestrator, run live in isolated Daytona sandboxes.',
      fa: 'ویرایش‌های کد به‌صورت جریانی از ارکستراتور LLM، اجرای زنده در سندباکس ایزوله Daytona.',
    },
    metrics: [{ value: '440+', label: { en: 'tests', fa: 'تست' } }],
  },
  rag: {
    id: 'rag-platform',
    eyebrow: { en: 'search · rag', fa: 'جستجو · RAG' },
    title: { en: 'Documents that answer back.', fa: 'اسنادی که پاسخ می‌دهند.' },
    body: {
      en: 'pgvector semantic search, grounded chat and translation with correct Persian PDF shaping.',
      fa: 'جستجوی معنایی با pgvector، گفت‌وگوی مستند و ترجمه با شکل‌دهی درست فارسی در PDF.',
    },
  },
  persian: {
    id: 'persian',
    eyebrow: { en: 'rtl · i18n', fa: 'راست‌به‌چپ · چندزبانه' },
    title: { en: 'Persian-first, end to end.', fa: 'فارسی، از ابتدا تا انتها.' },
    body: {
      en: 'From speech recognition to PDF export: RTL is designed in, not bolted on.',
      fa: 'از تشخیص گفتار تا خروجی PDF: راست‌به‌چپ از ابتدا طراحی شده، نه وصله‌شده.',
    },
  },
  quality: {
    id: 'quality',
    eyebrow: { en: 'quality · release', fa: 'کیفیت · انتشار' },
    title: { en: 'Tested, then shipped.', fa: 'اول تست، بعد انتشار.' },
    body: {
      en: 'Automated tests and written release gates on every production system.',
      fa: 'تست خودکار و چک‌لیست مکتوب انتشار برای هر سیستم عملیاتی.',
    },
  },
  playground: {
    id: 'playground',
    eyebrow: { en: 'live · try it', fa: 'زنده · امتحان کنید' },
    title: { en: 'Less talking. More trying.', fa: 'کمتر حرف. بیشتر تجربه.' },
    body: {
      en: 'Chat, create, download. Explore the tools I build, right here.',
      fa: 'گفت‌وگو، ساختن، دانلود. ابزارهایی که می‌سازم را همین‌جا امتحان کنید.',
    },
  },
} satisfies Record<string, Highlight>;

export const stackLine = [
  'Python',
  'FastAPI',
  'Celery',
  'PostgreSQL',
  'pgvector',
  'Redis',
  'React',
  'TypeScript',
  'Docker',
  'Nginx',
  'OpenAI',
  'Claude',
  'Gemini',
  'faster-whisper',
  'FFmpeg',
] as const;
