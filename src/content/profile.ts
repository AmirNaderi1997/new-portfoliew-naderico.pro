import type { Profile } from './types';

/**
 * Source: the header, Summary and Languages sections of content/resume-en.md and
 * content/resume-fa.md.
 *
 * The resume brackets four values it wants confirmed — `[09134266895]`, `[Isfahan]`,
 * `[start year]`, `[professional working proficiency]`. Location and the language level
 * are shown with the brackets dropped; the phone number is deliberately not published
 * here. A portfolio is indexed by search engines and scraped, and the resume never asked
 * for the number to be on the page: add it to `contacts` if you want it there.
 */
export const profile: Profile = {
  name: {
    en: 'Amirhossein Naderi',
    fa: 'امیرحسین نادری',
  },
  title: {
    en: 'Python Backend & AI Engineer',
    fa: 'مهندس بک‌اند پایتون و هوش مصنوعی',
  },
  tagline: {
    en: ['FastAPI', 'LLM Applications', 'Linux Infrastructure'],
    fa: ['FastAPI', 'اپلیکیشن‌های مبتنی بر LLM', 'زیرساخت لینوکس'],
  },
  summary: {
    en: 'Backend engineer who builds complete AI products end to end: async Python APIs, background workers, PostgreSQL data models, React/TypeScript front ends, and the Docker/Nginx deployment that puts them on a VPS. Over the last year I have shipped an AI video editor that turns raw footage into finished vertical reels, a Lovable-style AI app builder with sandboxed code execution, and a RAG platform with semantic search, document translation and subscription billing. I integrate LLM and speech providers (OpenAI, Anthropic Claude, Gemini, ElevenLabs, faster-whisper) behind clean provider layers, and I have particular strength in Persian (RTL) language support, from ASR to PDF export. I back my work with automated tests (560+ in my largest project) and written release gates.',
    fa: 'مهندس بک‌اندی که محصولات هوش مصنوعی را از صفر تا استقرار کامل می‌سازد: APIهای ناهمگام پایتون، پردازش پس‌زمینه، مدل داده PostgreSQL، رابط کاربری React/TypeScript و استقرار با Docker و Nginx روی سرور. در یک سال گذشته یک ویرایشگر ویدیوی هوشمند ساخته‌ام که فیلم خام را به ریلز عمودی آماده انتشار تبدیل می‌کند، یک پلتفرم ساخت اپلیکیشن با هوش مصنوعی به سبک Lovable با اجرای کد در سندباکس ایزوله، و یک پلتفرم RAG با جستجوی معنایی، ترجمه اسناد و اشتراک پولی. سرویس‌های LLM و گفتار (OpenAI، Claude، Gemini، ElevenLabs، faster-whisper) را پشت لایه‌های مستقل و قابل تعویض پیاده می‌کنم و در پشتیبانی کامل از زبان فارسی (راست‌به‌چپ)، از تشخیص گفتار تا خروجی PDF، تجربه ویژه دارم. کارم را با تست خودکار (بیش از ۵۶۰ تست در بزرگ‌ترین پروژه) و چک‌لیست انتشار مکتوب پشتیبانی می‌کنم.',
  },
  /** A one-line pitch for the hero, condensed from the summary's first sentence. */
  location: {
    en: 'Isfahan, Iran',
    fa: 'اصفهان، ایران',
  },
  availability: {
    en: 'Open to remote',
    fa: 'آماده همکاری دورکاری',
  },
  languages: {
    en: ['Persian — native', 'English — professional working proficiency'],
    fa: ['فارسی — زبان مادری', 'انگلیسی — سطح کاری حرفه‌ای'],
  },
  contacts: [
    {
      kind: 'email',
      label: 'amirnaderi1997420@gmail.com',
      href: 'mailto:amirnaderi1997420@gmail.com',
    },
    {
      kind: 'github',
      label: 'github.com/AmirNaderi1997',
      href: 'https://github.com/AmirNaderi1997',
    },
  ],
};

/** The hero's one-line pitch. Shorter than `summary`, same claim. */
export const pitch = {
  en: 'I build complete AI products end to end — async Python APIs, background workers, React front ends, and the Linux deployment that puts them in production.',
  fa: 'محصولات هوش مصنوعی را کامل و سرتاسری می‌سازم: APIهای ناهمگام پایتون، پردازش پس‌زمینه، رابط React و استقرار لینوکسی که آن را به محیط عملیاتی می‌رساند.',
};
