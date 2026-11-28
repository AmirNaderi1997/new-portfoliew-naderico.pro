import type { SkillGroup } from './types';

/**
 * Source: the "Technical Skills" / "مهارت‌های فنی" tables of the resumes.
 *
 * Generated from those tables rather than typed by hand, so every `name` is the English
 * cell's token character for character — the coverage test compares them directly, and a
 * typo here would read as a missing skill. One group per table row, in the resume's own
 * order; `title` is the row's "Area" cell verbatim in each language.
 *
 * Tokens are split on commas and semicolons outside parentheses, so entries that contain
 * their own commas — "RAG (chunking, embeddings, retrieval)" — survive as one skill.
 *
 * A few tools appear in more than one row (Redis, TypeScript, Vitest). That is the
 * resume's doing and is kept: the test asserts uniqueness within a group, not across the
 * table. The Persian table omits two tokens the English one has ("LLM-driven planning",
 * "Testing Library"); those carry a Persian label supplied here.
 */
export const skillGroups: readonly SkillGroup[] = [
  {
    area: 'languages',
    title: { en: 'Languages', fa: 'زبان‌ها' },
    skills: [
      { name: 'Python', label: { en: 'Python', fa: 'Python' } },
      { name: 'TypeScript', label: { en: 'TypeScript', fa: 'TypeScript' } },
      { name: 'JavaScript', label: { en: 'JavaScript', fa: 'JavaScript' } },
      { name: 'Bash', label: { en: 'Bash', fa: 'Bash' } },
      { name: 'SQL', label: { en: 'SQL', fa: 'SQL' } },
      { name: 'HTML/CSS', label: { en: 'HTML/CSS', fa: 'HTML/CSS' } },
    ],
  },
  {
    area: 'backend',
    title: { en: 'Backend', fa: 'بک‌اند' },
    skills: [
      { name: 'FastAPI', label: { en: 'FastAPI', fa: 'FastAPI' } },
      { name: 'Pydantic v2', label: { en: 'Pydantic v2', fa: 'Pydantic v2' } },
      {
        name: 'SQLAlchemy 2.0 (async)',
        label: { en: 'SQLAlchemy 2.0 (async)', fa: 'SQLAlchemy 2.0 (async)' },
      },
      { name: 'Alembic', label: { en: 'Alembic', fa: 'Alembic' } },
      { name: 'Django', label: { en: 'Django', fa: 'Django' } },
      { name: 'REST', label: { en: 'REST', fa: 'REST' } },
      { name: 'SSE', label: { en: 'SSE', fa: 'SSE' } },
      { name: 'JWT', label: { en: 'JWT', fa: 'JWT' } },
      { name: 'TOTP 2FA', label: { en: 'TOTP 2FA', fa: 'احراز هویت دومرحله‌ای TOTP' } },
      {
        name: 'rate limiting (SlowAPI)',
        label: { en: 'rate limiting (SlowAPI)', fa: 'محدودسازی نرخ درخواست' },
      },
    ],
  },
  {
    area: 'async-jobs',
    title: { en: 'Async & jobs', fa: 'پردازش پس‌زمینه' },
    skills: [
      { name: 'Celery', label: { en: 'Celery', fa: 'Celery' } },
      { name: 'Arq', label: { en: 'Arq', fa: 'Arq' } },
      { name: 'Redis', label: { en: 'Redis', fa: 'Redis' } },
      {
        name: 'task retries and job state machines',
        label: {
          en: 'task retries and job state machines',
          fa: 'مدیریت وضعیت و تلاش مجدد کارها',
        },
      },
    ],
  },
  {
    area: 'data',
    title: { en: 'Data', fa: 'داده' },
    skills: [
      { name: 'PostgreSQL', label: { en: 'PostgreSQL', fa: 'PostgreSQL' } },
      { name: 'pgvector', label: { en: 'pgvector', fa: 'pgvector' } },
      { name: 'Redis', label: { en: 'Redis', fa: 'Redis' } },
      { name: 'SQLite', label: { en: 'SQLite', fa: 'SQLite' } },
      {
        name: 'S3-compatible object storage',
        label: { en: 'S3-compatible object storage', fa: 'ذخیره‌سازی سازگار با S3' },
      },
    ],
  },
  {
    area: 'ai-llm',
    title: { en: 'AI / LLM', fa: 'هوش مصنوعی' },
    skills: [
      { name: 'OpenAI', label: { en: 'OpenAI', fa: 'OpenAI' } },
      {
        name: 'Anthropic Claude',
        label: { en: 'Anthropic Claude', fa: 'Anthropic Claude' },
      },
      { name: 'Google Gemini', label: { en: 'Google Gemini', fa: 'Google Gemini' } },
      {
        name: 'RAG (chunking, embeddings, retrieval)',
        label: {
          en: 'RAG (chunking, embeddings, retrieval)',
          fa: 'RAG (قطعه‌بندی، Embedding، بازیابی)',
        },
      },
      {
        name: 'streaming generation',
        label: { en: 'streaming generation', fa: 'تولید جریانی (Streaming)' },
      },
      {
        name: 'structured output parsing',
        label: { en: 'structured output parsing', fa: 'پردازش خروجی ساخت‌یافته' },
      },
      { name: 'prompt design', label: { en: 'prompt design', fa: 'طراحی پرامپت' } },
      {
        name: 'LLM-driven planning',
        label: { en: 'LLM-driven planning', fa: 'برنامه‌ریزی مبتنی بر LLM' },
      },
    ],
  },
  {
    area: 'speech-media',
    title: { en: 'Speech & media', fa: 'گفتار و رسانه' },
    skills: [
      { name: 'faster-whisper', label: { en: 'faster-whisper', fa: 'faster-whisper' } },
      {
        name: 'ElevenLabs (STT/TTS)',
        label: { en: 'ElevenLabs (STT/TTS)', fa: 'ElevenLabs' },
      },
      { name: 'edge-tts', label: { en: 'edge-tts', fa: 'edge-tts' } },
      { name: 'FFmpeg', label: { en: 'FFmpeg', fa: 'FFmpeg' } },
      { name: 'MLT', label: { en: 'MLT', fa: 'MLT' } },
      { name: 'OpenCV', label: { en: 'OpenCV', fa: 'OpenCV' } },
      {
        name: 'Premiere Pro interchange (FCP7 XML, CEP panels)',
        label: {
          en: 'Premiere Pro interchange (FCP7 XML, CEP panels)',
          fa: 'خروجی Premiere Pro (FCP7 XML و پنل CEP)',
        },
      },
    ],
  },
  {
    area: 'frontend',
    title: { en: 'Frontend', fa: 'فرانت‌اند' },
    skills: [
      { name: 'React 18/19', label: { en: 'React 18/19', fa: 'React 18/19' } },
      { name: 'Vite', label: { en: 'Vite', fa: 'Vite' } },
      { name: 'TypeScript', label: { en: 'TypeScript', fa: 'TypeScript' } },
      { name: 'Tailwind CSS', label: { en: 'Tailwind CSS', fa: 'Tailwind CSS' } },
      { name: 'Vitest', label: { en: 'Vitest', fa: 'Vitest' } },
      {
        name: 'Testing Library',
        label: { en: 'Testing Library', fa: 'Testing Library' },
      },
    ],
  },
  {
    area: 'devops',
    title: { en: 'DevOps', fa: 'دواپس' },
    skills: [
      { name: 'Docker', label: { en: 'Docker', fa: 'Docker' } },
      { name: 'Docker Compose', label: { en: 'Docker Compose', fa: 'Docker Compose' } },
      { name: 'Nginx', label: { en: 'Nginx', fa: 'Nginx' } },
      {
        name: 'Gunicorn/Uvicorn',
        label: { en: 'Gunicorn/Uvicorn', fa: 'Gunicorn/Uvicorn' },
      },
      { name: 'systemd', label: { en: 'systemd', fa: 'systemd' } },
      { name: "Let's Encrypt", label: { en: "Let's Encrypt", fa: "Let's Encrypt" } },
      {
        name: 'Linux (Ubuntu/Debian)',
        label: { en: 'Linux (Ubuntu/Debian)', fa: 'لینوکس (Ubuntu/Debian)' },
      },
      {
        name: 'shell installers',
        label: { en: 'shell installers', fa: 'اسکریپت‌های نصب خودکار' },
      },
    ],
  },
  {
    area: 'networking',
    title: { en: 'Networking', fa: 'شبکه' },
    skills: [
      { name: 'SSH tunneling', label: { en: 'SSH tunneling', fa: 'تونل SSH' } },
      { name: 'WireGuard', label: { en: 'WireGuard', fa: 'WireGuard' } },
      { name: 'iptables', label: { en: 'iptables', fa: 'iptables' } },
      {
        name: 'WebSocket proxies',
        label: { en: 'WebSocket proxies', fa: 'پروکسی WebSocket' },
      },
      { name: 'DNS (MX/records)', label: { en: 'DNS (MX/records)', fa: 'DNS' } },
    ],
  },
  {
    area: 'integrations',
    title: { en: 'Integrations', fa: 'یکپارچه‌سازی' },
    skills: [
      {
        name: 'Telegram Bot API (aiogram, python-telegram-bot)',
        label: {
          en: 'Telegram Bot API (aiogram, python-telegram-bot)',
          fa: 'ربات تلگرام (aiogram، python-telegram-bot)',
        },
      },
      {
        name: 'Telegram Mini Apps',
        label: { en: 'Telegram Mini Apps', fa: 'Telegram Mini App' },
      },
      {
        name: 'Instagram Graph API',
        label: { en: 'Instagram Graph API', fa: 'Instagram Graph API' },
      },
      { name: 'Stripe', label: { en: 'Stripe', fa: 'Stripe' } },
      { name: 'NOWPayments', label: { en: 'NOWPayments', fa: 'NOWPayments' } },
      { name: 'Supabase', label: { en: 'Supabase', fa: 'Supabase' } },
      {
        name: 'Daytona sandboxes',
        label: { en: 'Daytona sandboxes', fa: 'سندباکس Daytona' },
      },
    ],
  },
  {
    area: 'quality',
    title: { en: 'Quality', fa: 'کیفیت' },
    skills: [
      {
        name: 'pytest (async, mocks, integration markers)',
        label: {
          en: 'pytest (async, mocks, integration markers)',
          fa: 'pytest (async، mock، تست یکپارچگی)',
        },
      },
      { name: 'Vitest', label: { en: 'Vitest', fa: 'Vitest' } },
      { name: 'Jest', label: { en: 'Jest', fa: 'Jest' } },
      { name: 'Playwright', label: { en: 'Playwright', fa: 'Playwright' } },
      {
        name: 'test-driven release checklists',
        label: {
          en: 'test-driven release checklists',
          fa: 'چک‌لیست انتشار مبتنی بر شواهد',
        },
      },
    ],
  },
  {
    area: 'web-hosting',
    title: { en: 'Web & hosting', fa: 'وب و میزبانی' },
    skills: [
      { name: 'Flask', label: { en: 'Flask', fa: 'Flask' } },
      { name: 'SQLModel', label: { en: 'SQLModel', fa: 'SQLModel' } },
      { name: 'Jinja2', label: { en: 'Jinja2', fa: 'Jinja2' } },
      { name: 'vanilla JS', label: { en: 'vanilla JS', fa: 'جاوااسکریپت خالص' } },
      {
        name: 'Create React App',
        label: { en: 'Create React App', fa: 'Create React App' },
      },
      { name: 'GitHub Pages', label: { en: 'GitHub Pages', fa: 'GitHub Pages' } },
      { name: 'Azure Web Apps', label: { en: 'Azure Web Apps', fa: 'Azure Web Apps' } },
      {
        name: 'GitHub Actions deploy workflows',
        label: {
          en: 'GitHub Actions deploy workflows',
          fa: 'گردش‌کارهای GitHub Actions',
        },
      },
    ],
  },
  {
    area: 'scraping',
    title: { en: 'Scraping & data APIs', fa: 'اسکرپینگ و APIهای داده' },
    skills: [
      {
        name: 'requests/httpx scrapers (IMDb, news/photo sources)',
        label: {
          en: 'requests/httpx scrapers (IMDb, news/photo sources)',
          fa: 'اسکرپر با requests/httpx (IMDb، منابع خبری و تصویری)',
        },
      },
      { name: 'NASA APOD', label: { en: 'NASA APOD', fa: 'NASA APOD' } },
      { name: 'LibreTranslate', label: { en: 'LibreTranslate', fa: 'LibreTranslate' } },
      { name: 'DNS-over-HTTPS', label: { en: 'DNS-over-HTTPS', fa: 'DNS-over-HTTPS' } },
    ],
  },
  {
    area: 'blockchain',
    title: { en: 'Blockchain', fa: 'بلاکچین' },
    skills: [
      { name: 'ERC-20 ABIs', label: { en: 'ERC-20 ABIs', fa: 'ABI توکن ERC-20' } },
      { name: 'Remix', label: { en: 'Remix', fa: 'Remix' } },
      {
        name: 'token-interaction scripts in Python',
        label: {
          en: 'token-interaction scripts in Python',
          fa: 'اسکریپت‌های تعامل با توکن در پایتون',
        },
      },
    ],
  },
  {
    area: 'ai-assisted',
    title: { en: 'AI-assisted development', fa: 'توسعه با کمک هوش مصنوعی' },
    skills: [
      { name: 'Claude Code', label: { en: 'Claude Code', fa: 'Claude Code' } },
      { name: 'Codex', label: { en: 'Codex', fa: 'Codex' } },
      {
        name: 'Google AI Studio',
        label: { en: 'Google AI Studio', fa: 'Google AI Studio' },
      },
      {
        name: 'spec-first agent workflows (SKILLS / RoadMap / Prompts / GuideLine docs)',
        label: {
          en: 'spec-first agent workflows (SKILLS / RoadMap / Prompts / GuideLine docs)',
          fa: 'گردش‌کار مبتنی بر مستندات (SKILLS، RoadMap، Prompts، GuideLine)',
        },
      },
    ],
  },
];

/** Flat list, for the coverage test and for search. */
export const allSkills = skillGroups.flatMap((group) => group.skills);

/** Distinct skill names, for the project filter's tech tags and for counting. */
export const uniqueSkillNames = [...new Set(allSkills.map((skill) => skill.name))];
