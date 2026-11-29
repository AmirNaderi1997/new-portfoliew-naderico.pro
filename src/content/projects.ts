import type { Project } from './types';

/**
 * Source: the "Selected Projects" / "پروژه‌های منتخب" sections of the resumes, including
 * every entry under "All other projects" / "سایر پروژه‌ها".
 *
 * `resumeName` is the join key the coverage test uses: the `### ` heading text, or the
 * bold label of the bullet, exactly as the English resume writes it. `name` is the short
 * display name used in the UI.
 *
 * `repoUrl` follows the resume: the five detailed projects link (or declare themselves
 * private) explicitly, and every other entry is named after its repository under
 * github.com/AmirNaderi1997. Nothing here is invented — where the resume says "private
 * repo", there is no URL at all, and the UI says so instead of offering a dead link.
 */
const GH = 'https://github.com/AmirNaderi1997';

export const projects: readonly Project[] = [
  {
    slug: 'ai-render',
    resumeName: 'AI Render: AI video editor for vertical reels',
    name: { en: 'AI Render', fa: 'AI Render' },
    category: 'flagship',
    summary: {
      en: 'An AI video editor that renders a JSON "Edit Plan" into finished 1080×1920 vertical reels, with transcription, a 100-preset effect catalog and Premiere Pro handoff.',
      fa: 'ویرایشگر ویدیوی هوشمند که یک «طرح تدوین» JSON را به ریلز عمودی ۱۰۸۰×۱۹۲۰ تبدیل می‌کند؛ با تبدیل گفتار به متن، کاتالوگ ۱۰۰ افکت و خروجی Premiere Pro.',
    },
    description: {
      en: 'A local-first video pipeline that turns raw footage into publish-ready vertical reels. A JSON "Edit Plan" contract drives rendering, an AI layer transcribes and lets editors correct the transcript before the plan is regenerated, and finished work can be handed to Premiere Pro as an editable package. Productionized with Celery workers, Alembic migrations and written VPS release gates: roughly 180 Python modules behind 560+ pytest tests.',
      fa: 'پایپ‌لاین ویدیویی محلی که فیلم خام را به ریلز عمودی آماده انتشار تبدیل می‌کند. قرارداد «طرح تدوین» JSON فرآیند رندر را هدایت می‌کند، لایه هوش مصنوعی گفتار را به متن تبدیل می‌کند و تدوینگر پیش از تولید مجدد طرح، متن را اصلاح می‌کند؛ خروجی نهایی به‌صورت بسته قابل ویرایش به Premiere Pro تحویل می‌شود. آماده‌سازی عملیاتی با ورکرهای Celery، مایگریشن Alembic و چک‌لیست انتشار روی VPS؛ حدود ۱۸۰ ماژول پایتون و بیش از ۵۶۰ تست.',
    },
    bullets: {
      en: [
        'Built a local-first video pipeline that renders a JSON "Edit Plan" contract into 1080×1920, 30 fps MP4 reels, with a CLI (validate, build, render --preview) and a FastAPI + React web app on top.',
        'Added an AI layer that transcribes speech (faster-whisper tuned for Persian, plus ElevenLabs), lets editors correct words and timing, then regenerates the edit plan from the reviewed transcript; transcripts are cached by video hash, model and decoding settings.',
        'Designed a 100-preset visual-effect catalog (10 framing motions × 10 light treatments), frame-accurate transitions, captions (ASS), music ducking and loudness QC.',
        'Generated editable Premiere Pro packages (FCP7 XML, SRT, compatibility report) and a Premiere CEP bridge panel so editors can finish work in Premiere.',
        'Built "Hermes", a separate FastAPI service for publishing to Instagram professional accounts with per-user credentials.',
        'Productionized with Celery workers, Alembic migrations, Docker Compose, Nginx and written VPS release gates; ~180 Python modules and 560+ pytest tests.',
      ],
      fa: [
        'طراحی پایپ‌لاین رندری که یک «طرح تدوین» JSON را به ویدیوی MP4 با ابعاد ۱۰۸۰×۱۹۲۰ و ۳۰ فریم در ثانیه تبدیل می‌کند، همراه با ابزار خط فرمان و وب‌اپلیکیشن FastAPI + React.',
        'افزودن لایه هوش مصنوعی: پیاده‌سازی متن گفتار با faster-whisper بهینه‌شده برای فارسی و ElevenLabs، امکان اصلاح کلمه و زمان‌بندی توسط تدوینگر و تولید مجدد طرح تدوین از متن بازبینی‌شده؛ کش متن بر اساس هش ویدیو، مدل و تنظیمات.',
        'طراحی کاتالوگ ۱۰۰ افکت تصویری (۱۰ حرکت کادربندی × ۱۰ نورپردازی)، ترنزیشن با دقت فریم، زیرنویس ASS، کاهش خودکار صدای موسیقی و کنترل کیفیت بلندی صدا.',
        'تولید بسته قابل ویرایش برای Premiere Pro (FCP7 XML، زیرنویس SRT و گزارش سازگاری) و ساخت پنل CEP برای اتصال مستقیم به Premiere.',
        'ساخت سرویس مستقل «Hermes» برای انتشار محتوا در حساب‌های حرفه‌ای اینستاگرام.',
        'آماده‌سازی برای محیط عملیاتی با Celery، مایگریشن Alembic، Docker Compose، Nginx و چک‌لیست انتشار روی VPS؛ حدود ۱۸۰ ماژول پایتون و بیش از ۵۶۰ تست.',
      ],
    },
    tech: [
      'Python',
      'FastAPI',
      'Celery',
      'PostgreSQL',
      'React',
      'TypeScript',
      'FFmpeg',
      'MLT',
      'OpenAI',
      'Anthropic Claude',
      'faster-whisper',
      'ElevenLabs',
    ],
    repoUrl: `${GH}/AI_render`,
    featured: true,
  },
  {
    slug: 'ai-app-builder',
    resumeName: 'AI App Builder (Lovable-style platform)',
    name: { en: 'AI App Builder', fa: 'AI App Builder' },
    category: 'flagship',
    summary: {
      en: 'A chat-driven web app builder: an LLM orchestrator streams code edits and the result runs live in an isolated Daytona sandbox.',
      fa: 'سازنده وب‌اپلیکیشن مبتنی بر چت: ارکستریتور LLM تغییرات کد را جریانی تولید می‌کند و نتیجه در سندباکس ایزوله Daytona زنده اجرا می‌شود.',
    },
    description: {
      en: 'The backend for a Lovable-style platform where users describe an app in chat, an LLM orchestrator streams code edits, and the result runs live in an isolated sandbox. Includes an incremental diff parser, content-addressed file versioning with rollback, background workers for generation and deployment, and a Telegram bot interface. Hardened with JWT auth, Argon2 hashing, encrypted secrets and rate limiting, behind 440+ pytest tests.',
      fa: 'بک‌اند پلتفرمی به سبک Lovable که در آن کاربر اپلیکیشن را در چت توصیف می‌کند، ارکستریتور LLM تغییرات کد را به‌صورت جریانی تولید می‌کند و نتیجه در سندباکس ایزوله زنده اجرا می‌شود. شامل پارسر افزایشی تغییرات، نسخه‌بندی فایل بر اساس هش محتوا با امکان بازگشت، ورکرهای پس‌زمینه برای تولید و استقرار و رابط ربات تلگرام. امنیت با JWT، هش Argon2، رمزنگاری اسرار و محدودسازی نرخ، پشت بیش از ۴۴۰ تست pytest.',
    },
    bullets: {
      en: [
        'Built the backend for a chat-driven web app builder: users describe an app, an LLM orchestrator streams code edits, and the result runs live in an isolated Daytona sandbox.',
        'Implemented an incremental search/replace diff parser, content-addressed file versioning with rollback, and context building for large projects.',
        'Added background workers for generation, deployment, asset extraction and sandbox cleanup; a Telegram bot interface; custom domains; and Supabase project provisioning.',
        'Hardened with JWT auth, Argon2 hashing, encrypted secrets and rate limiting; 440+ pytest tests with live-service tests isolated behind an integration marker.',
      ],
      fa: [
        'ساخت بک‌اند سازنده وب‌اپلیکیشن مبتنی بر چت: کاربر اپلیکیشن را توصیف می‌کند، ارکستریتور LLM تغییرات کد را به‌صورت جریانی تولید می‌کند و نتیجه در سندباکس ایزوله Daytona به‌صورت زنده اجرا می‌شود.',
        'پیاده‌سازی پارسر افزایشی تغییرات Search/Replace، نسخه‌بندی فایل‌ها بر اساس هش محتوا با امکان بازگشت به نسخه قبل و ساخت کانتکست برای پروژه‌های بزرگ.',
        'ورکرهای پس‌زمینه برای تولید کد، استقرار، استخراج دارایی‌ها و پاک‌سازی سندباکس‌ها؛ رابط ربات تلگرام، دامنه اختصاصی و راه‌اندازی خودکار پروژه Supabase.',
        'امنیت با JWT، هش Argon2، رمزنگاری اسرار و محدودسازی نرخ؛ بیش از ۴۴۰ تست pytest.',
      ],
    },
    tech: [
      'Python',
      'FastAPI',
      'SQLAlchemy 2.0 (async)',
      'Arq',
      'Redis',
      'Daytona sandboxes',
      'React',
      'Tailwind CSS',
      'Supabase',
    ],
    private: true,
    featured: true,
  },
  {
    slug: 'rag-platform',
    resumeName: 'RAG Platform: document search, chat and translation',
    name: { en: 'RAG Platform', fa: 'RAG Platform' },
    category: 'flagship',
    summary: {
      en: 'Retrieval-augmented document search, grounded chat and a document translation pipeline, with Stripe subscriptions and correct Persian PDF output.',
      fa: 'جستجوی اسناد مبتنی بر بازیابی، گفت‌وگوی مستند به منابع و پایپ‌لاین ترجمه اسناد، با اشتراک Stripe و خروجی صحیح PDF فارسی.',
    },
    description: {
      en: 'A retrieval-augmented generation platform built around document ingestion: PDF and DOCX cleaning and chunking, embeddings in pgvector, multi-query semantic search and chat grounded in the retrieved sources. A second pipeline translates whole documents with a glossary, translation memory and quality metrics, exporting DOCX and PDF with correct Persian shaping. Subscriptions and usage metering run on Stripe webhooks.',
      fa: 'پلتفرم تولید مبتنی بر بازیابی که حول پردازش اسناد ساخته شده است: پاک‌سازی و قطعه‌بندی PDF و DOCX، ذخیره Embedding در pgvector، جستجوی معنایی چندپرسشی و گفت‌وگوی مستند به منابع بازیابی‌شده. پایپ‌لاین دومی اسناد کامل را با واژه‌نامه، حافظه ترجمه و معیارهای کیفیت ترجمه می‌کند و خروجی DOCX و PDF را با نمایش صحیح فارسی تولید می‌کند. اشتراک و اندازه‌گیری مصرف روی Stripe اجرا می‌شود.',
    },
    bullets: {
      en: [
        'Built a retrieval-augmented generation platform: PDF/DOCX ingestion, cleaning and chunking, embeddings in pgvector, multi-query semantic search and grounded chat.',
        'Built a document translation pipeline with glossary, translation memory and quality metrics; exports to DOCX and PDF with correct Persian shaping (Vazirmatn, arabic-reshaper, python-bidi).',
        'Added subscriptions and usage metering with Stripe webhooks, an admin API, Gunicorn production config and staging/deployment documentation.',
      ],
      fa: [
        'دریافت و پردازش PDF و DOCX، پاک‌سازی و قطعه‌بندی متن، ذخیره Embedding در pgvector، جستجوی معنایی چندپرسشی و گفت‌وگوی مستند به منابع.',
        'پایپ‌لاین ترجمه اسناد با واژه‌نامه، حافظه ترجمه و معیارهای کیفیت؛ خروجی DOCX و PDF با نمایش صحیح متن فارسی (فونت وزیرمتن، arabic-reshaper و python-bidi).',
        'سیستم اشتراک و اندازه‌گیری مصرف با Stripe، API مدیریتی و مستندات استقرار.',
      ],
    },
    tech: [
      'FastAPI',
      'PostgreSQL',
      'pgvector',
      'Celery',
      'Redis',
      'React',
      'Vite',
      'Stripe',
      'S3-compatible object storage',
    ],
    private: true,
    featured: true,
  },
  {
    slug: 'ssh-manager-pro',
    resumeName: 'SSH Manager Pro: multi-node SSH VPN management panel',
    name: { en: 'SSH Manager Pro', fa: 'SSH Manager Pro' },
    category: 'flagship',
    summary: {
      en: 'A multi-node SSH VPN panel that manages remote nodes through a lightweight systemd agent, with per-user traffic accounting and 2FA.',
      fa: 'پنل چندسروره SSH VPN که سرورهای راه دور را از طریق ایجنت سبک systemd مدیریت می‌کند، با محاسبه ترافیک هر کاربر و ورود دومرحله‌ای.',
    },
    description: {
      en: 'A central dashboard for operating many remote nodes at once. A lightweight systemd agent on each node creates, suspends and migrates accounts, tracks per-user traffic, auto-suspends over quota and force-disconnects sessions. Operations are covered too: TOTP 2FA, a reseller credit system, Let’s Encrypt automation with Nginx reload, gzip backup/restore, a one-line installer and an optional WireGuard tunnel for split panel/exit-node topology.',
      fa: 'داشبورد مرکزی برای بهره‌برداری هم‌زمان از چندین سرور راه دور. یک ایجنت سبک systemd روی هر سرور حساب‌ها را می‌سازد، تعلیق و منتقل می‌کند، ترافیک هر کاربر را می‌سنجد، پس از اتمام سهمیه به‌صورت خودکار تعلیق می‌کند و نشست‌ها را قطع می‌کند. بخش عملیات نیز پوشش داده شده است: ورود دومرحله‌ای TOTP، سیستم اعتبار نمایندگان، صدور خودکار گواهی Let’s Encrypt با بازخوانی Nginx، پشتیبان‌گیری و بازیابی، نصب با یک دستور و تونل اختیاری WireGuard.',
    },
    bullets: {
      en: [
        'Central dashboard that manages remote nodes through a lightweight systemd agent: create, suspend and migrate accounts, track per-user traffic, auto-suspend over quota and force-disconnect sessions.',
        'Included TOTP 2FA, reseller credit system, Let’s Encrypt automation with Nginx reload, gzip backup/restore and a one-line installer; optional WireGuard tunnel script for split panel/exit-node topology.',
      ],
      fa: [
        'داشبورد مرکزی برای مدیریت سرورهای راه دور از طریق ایجنت سبک systemd: ساخت، تعلیق و انتقال حساب‌ها، محاسبه ترافیک هر کاربر، تعلیق خودکار پس از اتمام سهمیه و قطع اجباری نشست‌ها.',
        'احراز هویت دومرحله‌ای، سیستم اعتبار نمایندگان فروش، صدور خودکار گواهی Let’s Encrypt، پشتیبان‌گیری و بازیابی، نصب با یک دستور و اسکریپت تونل WireGuard.',
      ],
    },
    tech: [
      'FastAPI',
      'React',
      'TypeScript',
      'Celery',
      'PostgreSQL',
      'Redis',
      'Docker',
      'WireGuard',
      'TOTP 2FA',
      'systemd',
    ],
    repoUrl: `${GH}/ssh_panel`,
    featured: true,
  },
  {
    slug: 'openroute',
    resumeName: 'OpenRoute: automated VPN provisioning with a Telegram storefront',
    name: { en: 'OpenRoute', fa: 'OpenRoute' },
    category: 'flagship',
    summary: {
      en: 'A Telegram bot and Mini App storefront that provisions SSH and V2Ray accounts automatically, with crypto and card-to-card checkout.',
      fa: 'ربات و Mini App تلگرام برای فروش، که حساب SSH و V2Ray را به‌صورت خودکار می‌سازد، با پرداخت رمزارزی و کارت‌به‌کارت.',
    },
    description: {
      en: 'A Telegram-native storefront for selling and managing subscriptions. Buying a plan provisions SSH and V2Ray (VLESS Reality) accounts automatically. Checkout runs two ways: crypto payments settled through NOWPayments webhooks, and a card-to-card flow where admins approve receipts inside a Telegram group. Documented in both English and Persian.',
      fa: 'فروشگاهی مبتنی بر تلگرام برای فروش و مدیریت اشتراک. خرید هر پلن به‌صورت خودکار حساب SSH و V2Ray (VLESS Reality) می‌سازد. پرداخت از دو مسیر انجام می‌شود: پرداخت رمزارزی با وب‌هوک NOWPayments و جریان کارت‌به‌کارت با تأیید رسید توسط مدیران در گروه تلگرام. مستندات به دو زبان انگلیسی و فارسی.',
    },
    bullets: {
      en: [
        'Telegram bot and Mini App for buying and managing subscriptions, with automatic provisioning of SSH and V2Ray (VLESS Reality) accounts.',
        'Automated crypto checkout through NOWPayments webhooks plus a card-to-card flow where admins approve receipts inside a Telegram group; bilingual (EN/FA) documentation.',
      ],
      fa: [
        'ربات و Mini App تلگرام برای خرید و مدیریت اشتراک با ساخت خودکار حساب SSH و V2Ray (VLESS Reality).',
        'پرداخت خودکار رمزارزی با NOWPayments و جریان کارت‌به‌کارت با تأیید رسید توسط مدیران در گروه تلگرام؛ مستندات دوزبانه.',
      ],
    },
    tech: [
      'Telegram Bot API (aiogram, python-telegram-bot)',
      'Telegram Mini Apps',
      'FastAPI',
      'SQLAlchemy 2.0 (async)',
      'PostgreSQL',
      'Redis',
      'Docker',
      'NOWPayments',
    ],
    repoUrl: `${GH}/OpenRoute`,
    featured: true,
  },
  {
    slug: 'portfolew',
    resumeName: 'Portfolew: personal portfolio platform',
    name: { en: 'Portfolew', fa: 'Portfolew' },
    category: 'in-progress',
    summary: {
      en: 'This site: a bilingual (EN/FA, LTR/RTL) portfolio that presents every project and skill on the resume, with the resume as a living document.',
      fa: 'همین سایت: نمونه‌کار دوزبانه (فارسی/انگلیسی، راست‌به‌چپ و چپ‌به‌راست) که همه پروژه‌ها و مهارت‌های رزومه را نمایش می‌دهد.',
    },
    description: {
      en: 'Bilingual (English/Persian, LTR/RTL) portfolio presenting every project and skill on the resume, with the resume as a living document. The resume markdown is the single source of truth: a test parses it at build time and fails if the site and the resume disagree in either direction.',
      fa: 'وب‌سایت نمونه‌کار دوزبانه (فارسی/انگلیسی، راست‌به‌چپ و چپ‌به‌راست) که همه پروژه‌ها و مهارت‌های رزومه را به‌صورت زنده نمایش می‌دهد. فایل رزومه یگانه منبع حقیقت است: یک تست در زمان ساخت آن را تحلیل می‌کند و اگر سایت و رزومه با هم اختلاف داشته باشند، شکست می‌خورد.',
    },
    tech: [
      'React',
      'TypeScript',
      'Vite',
      'Tailwind CSS',
      'Vitest',
      'Playwright',
      'GitHub Pages',
    ],
    repoUrl: `${GH}/portfolew`,
  },

  // ---- Backend & full-stack ----
  {
    slug: 'fastapi',
    resumeName: 'fastapi',
    name: { en: 'fastapi', fa: 'fastapi' },
    category: 'backend',
    summary: {
      en: 'A multi-tool portfolio site in FastAPI + Jinja2: crypto dashboard, scraper, media downloader, server monitor and image feeds.',
      fa: 'سایت نمونه‌کار چندابزاره با FastAPI و Jinja2: داشبورد رمزارز، اسکرپر، دانلودر رسانه، مانیتور سرور و گالری تصاویر.',
    },
    description: {
      en: 'Multi-tool portfolio site in FastAPI + Jinja2 with routers for a crypto dashboard, web scraper, media downloader, server monitor, game dashboard, NASA and NatGeo image feeds and comments; SQLModel + SQLite user model, deployed with systemd + Nginx via a deploy script.',
      fa: 'سایت نمونه‌کار چندابزاره با FastAPI و Jinja2 شامل داشبورد رمزارز، اسکرپر وب، دانلودر رسانه، مانیتور سرور، داشبورد بازی، تصاویر NASA و NatGeo و بخش نظرات؛ مدل کاربر با SQLModel و SQLite و استقرار با systemd و Nginx.',
    },
    tech: ['FastAPI', 'Jinja2', 'SQLModel', 'SQLite', 'systemd', 'Nginx'],
    repoUrl: `${GH}/fastapi`,
  },
  {
    slug: 'fastapi-portfolio',
    resumeName: 'fastapi_portfolio',
    name: { en: 'fastapi_portfolio', fa: 'fastapi_portfolio' },
    category: 'backend',
    summary: {
      en: 'An earlier FastAPI + Jinja2 portfolio with a contact page.',
      fa: 'نسخه اولیه سایت نمونه‌کار با FastAPI و Jinja2.',
    },
    description: {
      en: 'Earlier FastAPI + Jinja2 portfolio with contact page.',
      fa: 'نسخه اولیه سایت نمونه‌کار با FastAPI و Jinja2.',
    },
    tech: ['FastAPI', 'Jinja2'],
    repoUrl: `${GH}/fastapi_portfolio`,
  },
  {
    slug: 'portfolio-django',
    resumeName: 'portfolio_django',
    name: { en: 'portfolio_django', fa: 'portfolio_django' },
    category: 'backend',
    summary: {
      en: 'A Django portfolio site with an IMDb scraper app, models, admin and templates.',
      fa: 'سایت نمونه‌کار با Django همراه با اسکرپر IMDb، مدل‌ها و پنل ادمین.',
    },
    description: {
      en: 'Django portfolio site with an IMDb scraper app, models, admin and templates.',
      fa: 'سایت نمونه‌کار با Django همراه با اسکرپر IMDb، مدل‌ها و پنل ادمین.',
    },
    tech: ['Django', 'Python', 'SQL'],
    repoUrl: `${GH}/portfolio_django`,
  },
  {
    slug: 'chatbot1',
    resumeName: 'chatbot1',
    name: { en: 'chatbot1', fa: 'chatbot1' },
    category: 'backend',
    summary: {
      en: 'A Flask web chatbot that proxies Gemini 2.5 Flash through a server-side endpoint.',
      fa: 'چت‌بات وب با Flask که درخواست‌ها را از سمت سرور به Gemini 2.5 Flash می‌فرستد.',
    },
    description: {
      en: 'Flask + Flask-CORS web chatbot that proxies Gemini 2.5 Flash through a server-side endpoint.',
      fa: 'چت‌بات وب با Flask که درخواست‌ها را از سمت سرور به Gemini 2.5 Flash می‌فرستد.',
    },
    tech: ['Flask', 'Python', 'Google Gemini'],
    repoUrl: `${GH}/chatbot1`,
  },

  // ---- Linux, networking & infrastructure ----
  {
    slug: 'ssh-vpn-webpanel',
    resumeName: 'SSH-VPN-WebPanel',
    name: { en: 'SSH-VPN-WebPanel', fa: 'SSH-VPN-WebPanel' },
    category: 'infrastructure',
    summary: {
      en: 'A complete SSH VPN user-management system for Ubuntu/Debian, with a WebSocket proxy to get past DPI.',
      fa: 'سامانه کامل مدیریت کاربران SSH VPN روی اوبونتو/دبیان، با پروکسی WebSocket برای عبور از DPI.',
    },
    description: {
      en: 'Complete SSH VPN user-management system for Ubuntu/Debian: dark glassmorphism web panel, WebSocket proxy to get past DPI, per-user traffic monitoring (Python), single-login enforcement, iptables rules, PostgreSQL setup and systemd services (Persian docs).',
      fa: 'سامانه کامل مدیریت کاربران SSH VPN روی اوبونتو/دبیان: وب‌پنل دارک با طراحی Glassmorphism، پروکسی WebSocket برای عبور از DPI، مانیتورینگ ترافیک هر کاربر با پایتون، محدودسازی ورود همزمان، قوانین iptables، راه‌اندازی PostgreSQL و سرویس‌های systemd.',
    },
    tech: [
      'Python',
      'PostgreSQL',
      'iptables',
      'systemd',
      'WebSocket proxies',
      'Linux (Ubuntu/Debian)',
    ],
    repoUrl: `${GH}/SSH-VPN-WebPanel`,
  },
  {
    slug: 'install-tunnels-from-source',
    resumeName: 'install-tunnels-from-source',
    name: { en: 'install-tunnels-from-source', fa: 'install-tunnels-from-source' },
    category: 'infrastructure',
    summary: {
      en: 'A root-safe Bash installer that builds tunnel software from source, adding swap automatically on low-memory VPSs.',
      fa: 'اسکریپت Bash برای کامپایل و نصب نرم‌افزارهای تونل از سورس، با ساخت خودکار Swap روی سرورهای کم‌حافظه.',
    },
    description: {
      en: 'Root-safe Bash installer that builds tunnel software from source, adding swap automatically on low-memory VPSs to avoid OOM during compilation.',
      fa: 'اسکریپت Bash برای کامپایل و نصب نرم‌افزارهای تونل از سورس، با ساخت خودکار Swap روی سرورهای کم‌حافظه برای جلوگیری از خطای OOM.',
    },
    tech: ['Bash', 'Linux (Ubuntu/Debian)', 'shell installers'],
    repoUrl: `${GH}/install-tunnels-from-source`,
  },
  {
    slug: 'dns-recorder',
    resumeName: 'DNS-Recorder',
    name: { en: 'DNS-Recorder', fa: 'DNS-Recorder' },
    category: 'infrastructure',
    summary: {
      en: 'An MX DNS lookup tool built on Google’s DNS-over-HTTPS API.',
      fa: 'ابزار جستجوی رکورد MX با API ‏DNS-over-HTTPS گوگل.',
    },
    description: {
      en: 'MX DNS lookup tool using Google’s DNS-over-HTTPS API.',
      fa: 'ابزار جستجوی رکورد MX با API ‏DNS-over-HTTPS گوگل.',
    },
    tech: ['Python', 'DNS-over-HTTPS', 'DNS (MX/records)'],
    repoUrl: `${GH}/DNS-Recorder`,
  },
  // ---- AI front-end apps ----
  {
    slug: 'ytdl',
    resumeName: 'ytdl',
    name: { en: 'ytdl', fa: 'ytdl' },
    category: 'ai-apps',
    summary: {
      en: 'A React + TypeScript video downloader UI with a Gemini-powered "AI optimizer", deployed to Azure Web Apps.',
      fa: 'رابط دانلودر ویدیو با React و TypeScript همراه با «بهینه‌ساز هوشمند» مبتنی بر Gemini، مستقر روی Azure Web Apps.',
    },
    description: {
      en: 'React + TypeScript video downloader UI with a Gemini-powered "AI optimizer"; CI deploy workflow to Azure Web Apps.',
      fa: 'رابط دانلودر ویدیو با React و TypeScript همراه با «بهینه‌ساز هوشمند» مبتنی بر Gemini؛ استقرار خودکار روی Azure Web Apps.',
    },
    tech: [
      'React',
      'TypeScript',
      'Google Gemini',
      'Azure Web Apps',
      'GitHub Actions deploy workflows',
    ],
    repoUrl: `${GH}/ytdl`,
  },
  {
    slug: 'temp-email-api-finder',
    resumeName: 'temp-email-api-finder',
    name: { en: 'temp-email-api-finder', fa: 'temp-email-api-finder' },
    category: 'ai-apps',
    summary: {
      en: 'A React + TypeScript tool that uses Gemini to find and describe temporary-email APIs.',
      fa: 'ابزار React و TypeScript برای یافتن و معرفی APIهای ایمیل موقت با Gemini.',
    },
    description: {
      en: 'React + TypeScript tool that uses Gemini to find and describe temporary-email APIs; GitHub Pages + npm publish workflows.',
      fa: 'ابزار React و TypeScript برای یافتن و معرفی APIهای ایمیل موقت با Gemini؛ گردش‌کار GitHub Pages و انتشار npm.',
    },
    tech: [
      'React',
      'TypeScript',
      'Google Gemini',
      'GitHub Pages',
      'GitHub Actions deploy workflows',
    ],
    repoUrl: `${GH}/temp-email-api-finder`,
  },
  {
    slug: 'aichatbot',
    resumeName: 'AIchatbot (GlowAI)',
    name: { en: 'AIchatbot (GlowAI)', fa: 'AIchatbot (GlowAI)' },
    category: 'ai-apps',
    summary: {
      en: 'A vanilla-JS chatbot on Gemini 1.5 Flash with Markdown rendering and syntax highlighting.',
      fa: 'چت‌بات با جاوااسکریپت خالص روی Gemini 1.5 Flash با نمایش Markdown و رنگ‌بندی کد.',
    },
    description: {
      en: 'Vanilla JS chatbot on Gemini 1.5 Flash with Markdown rendering, syntax highlighting and client-side key storage, hosted on GitHub Pages.',
      fa: 'چت‌بات با جاوااسکریپت خالص روی Gemini 1.5 Flash با نمایش Markdown و رنگ‌بندی کد، میزبانی روی GitHub Pages.',
    },
    tech: ['vanilla JS', 'Google Gemini', 'GitHub Pages'],
    repoUrl: `${GH}/AIchatbot`,
  },
  {
    slug: 'translator',
    resumeName: 'Translator (SwiftLingo)',
    name: { en: 'Translator (SwiftLingo)', fa: 'Translator (SwiftLingo)' },
    category: 'ai-apps',
    summary: {
      en: 'A Google-Translate-style static app on the LibreTranslate API, with an offline fallback.',
      fa: 'مترجم استاتیک به سبک Google Translate روی LibreTranslate با حالت جایگزین آفلاین.',
    },
    description: {
      en: 'Google-Translate-style static app on the LibreTranslate API with offline fallback.',
      fa: 'مترجم استاتیک به سبک Google Translate روی LibreTranslate با حالت جایگزین آفلاین.',
    },
    tech: ['vanilla JS', 'LibreTranslate', 'GitHub Pages'],
    repoUrl: `${GH}/Translator`,
  },

  // ---- Web & front-end ----
  {
    slug: 'imdb',
    resumeName: 'imdb (CineScope)',
    name: { en: 'imdb (CineScope)', fa: 'imdb (CineScope)' },
    category: 'web',
    summary: {
      en: 'A movie search engine UI over a public movie API.',
      fa: 'موتور جستجوی فیلم روی API عمومی فیلم.',
    },
    description: {
      en: 'Movie search engine UI over a public movie API.',
      fa: 'موتور جستجوی فیلم روی API عمومی فیلم.',
    },
    tech: ['JavaScript', 'HTML/CSS'],
    repoUrl: `${GH}/imdb`,
  },
  {
    slug: 'pictures',
    resumeName: 'Pictures',
    name: { en: 'Pictures', fa: 'Pictures' },
    category: 'web',
    summary: {
      en: 'A daily photo gallery aggregating NASA APOD, BBC, NatGeo, Unsplash, Pexels, Pixabay and Getty.',
      fa: 'گالری تصاویر روزانه از NASA APOD، BBC، NatGeo، Unsplash، Pexels، Pixabay و Getty.',
    },
    description: {
      en: 'Daily photo gallery aggregating NASA APOD, BBC, NatGeo, Unsplash, Pexels, Pixabay and Getty, with source filters, search and modal viewer.',
      fa: 'گالری تصاویر روزانه از NASA APOD، BBC، NatGeo، Unsplash، Pexels، Pixabay و Getty با فیلتر منبع، جستجو و نمای بزرگ.',
    },
    tech: ['JavaScript', 'NASA APOD', 'HTML/CSS'],
    repoUrl: `${GH}/Pictures`,
  },
  {
    slug: 'weather',
    resumeName: 'weather',
    name: { en: 'weather', fa: 'weather' },
    category: 'web',
    summary: {
      en: 'A React weather app with live API fetches and Jest tests.',
      fa: 'اپلیکیشن آب‌وهوا با React و دریافت زنده داده، همراه با تست Jest.',
    },
    description: {
      en: 'React weather app (Create React App) with live API fetches and Jest tests.',
      fa: 'اپلیکیشن آب‌وهوا با React و دریافت زنده داده، همراه با تست Jest.',
    },
    tech: ['React', 'Create React App', 'Jest'],
    repoUrl: `${GH}/weather`,
  },
  {
    slug: 'wikipedia',
    resumeName: 'wikipedia',
    name: { en: 'wikipedia', fa: 'wikipedia' },
    category: 'web',
    summary: {
      en: 'A Wikipedia article link finder.',
      fa: 'ابزار یافتن لینک مقالات ویکی‌پدیا.',
    },
    description: {
      en: 'Wikipedia article link finder.',
      fa: 'ابزار یافتن لینک مقالات ویکی‌پدیا.',
    },
    tech: ['JavaScript', 'HTML/CSS'],
    repoUrl: `${GH}/wikipedia`,
  },

  // ---- Blockchain ----
  {
    slug: 'ab',
    resumeName: 'AB',
    name: { en: 'AB', fa: 'AB' },
    category: 'blockchain',
    summary: {
      en: 'Python ERC-20 ABI definitions for a token-interaction bot.',
      fa: 'تعریف ABI توکن ERC-20 با پایتون برای ربات تعامل با توکن.',
    },
    description: {
      en: 'Python ERC-20 ABI definitions for a token-interaction bot.',
      fa: 'تعریف ABI توکن ERC-20 با پایتون برای ربات تعامل با توکن.',
    },
    tech: ['Python', 'ERC-20 ABIs', 'token-interaction scripts in Python'],
    repoUrl: `${GH}/AB`,
  },
];

export const playgroundProjects: readonly Project[] = [
  {
    slug: 'media-downloader',
    resumeName: '',
    name: { en: 'Media Downloader', fa: 'دانلودر رسانه' },
    category: 'playground',
    summary: {
      en: 'Download public YouTube and Instagram media you have permission to save.',
      fa: 'رسانه‌های عمومی یوتیوب و اینستاگرام را که مجاز به ذخیره‌شان هستید دانلود کنید.',
    },
    description: {
      en: 'Paste a public video, reel or post URL, preview it, and choose an available download format. Files expire after one hour.',
      fa: 'پیوند ویدیو، ریلز یا پست عمومی را وارد کنید، پیش‌نمایش ببینید و قالب دلخواه را برگزینید. فایل‌ها پس از یک ساعت حذف می‌شوند.',
    },
    tech: ['React', 'FastAPI', 'yt-dlp', 'Instaloader'],
  },
  {
    slug: 'ai-chatbot',
    resumeName: '',
    name: { en: 'AI Chatbot', fa: 'گفت‌وگو با هوش مصنوعی' },
    category: 'playground',
    summary: {
      en: 'Ask about my projects and skills in English or Persian.',
      fa: 'درباره پروژه‌ها و مهارت‌های من به فارسی یا انگلیسی بپرسید.',
    },
    description: {
      en: 'A bilingual assistant grounded in this portfolio and resume, with sources for portfolio answers.',
      fa: 'دستیار دوزبانه با پاسخ‌های مستند به محتوای این نمونه‌کار و رزومه.',
    },
    tech: ['React', 'FastAPI', 'Jarvis API', 'SQLite'],
  },
  {
    slug: 'vazhle',
    resumeName: '',
    name: { en: 'Vazhle', fa: 'واژل' },
    category: 'playground',
    summary: {
      en: 'Persian Wordle — guess a 5-letter word in 6 tries, share your result as an emoji grid.',
      fa: 'واژل فارسی — یک کلمه ۵ حرفی را در ۶ تلاش حدس بزنید و نتیجه را به‌صورت شبکه ایموجی به اشتراک بگذارید.',
    },
    description: {
      en: 'A bilingual word-guessing game inspired by Wordle. Guess a five-letter word in six tries with color-coded feedback. Includes a Persian mode with RTL support and an English mode. Daily words rotate by date; share your result as an emoji grid.',
      fa: 'بازی حدس کلمه دوزبانه الهام‌گرفته از Wordle. یک کلمه پنج حرفی را در شش تلاش با بازخورد رنگی حدس بزنید. شامل حالت فارسی با پشتیبانی RTL و حالت انگلیسی. کلمه روزانه بر اساس تاریخ تغییر می‌کند؛ نتیجه را به‌صورت شبکه ایموجی به اشتراک بگذارید.',
    },
    tech: ['React', 'TypeScript'],
  },
  {
    slug: 'terminal',
    resumeName: '',
    name: { en: 'Terminal', fa: 'ترمینال' },
    category: 'playground',
    summary: {
      en: 'A fake shell to explore my portfolio — type help to start.',
      fa: 'یک شِل مجازی برای کاوش نمونه‌کار من — help را تایپ کنید.',
    },
    description: {
      en: 'An interactive terminal emulator that lets visitors explore the portfolio through a command-line interface. Supports commands like ls, cat, less, echo, skills, contact and theme. Data comes from src/content. Try "sudo hire-me" for an easter egg.',
      fa: 'شبیه‌ساز ترمینال تعاملی که بازدیدکنندگان می‌توانند نمونه‌کار را از طریق خط فرمان کاوش کنند. دستوراتی مانند ls، cat، less، echo، skills، contact و theme را پشتیبانی می‌کند. داده‌ها از src/content می‌آیند. «sudo hire-me» را امتحان کنید.',
    },
    tech: ['React', 'TypeScript'],
  },
  {
    slug: 'github-stats',
    resumeName: '',
    name: { en: 'GitHub Stats', fa: 'آمار گیت‌هاب' },
    category: 'playground',
    summary: {
      en: 'Live public repos, languages chart, recent activity and stars.',
      fa: 'مخازن عمومی، نمودار زبان‌ها، فعالیت اخیر و ستاره‌ها به‌صورت زنده.',
    },
    description: {
      en: 'A live dashboard showing public GitHub stats for AmirNaderi1997: repository list, language distribution chart, recent activity feed and star counts. Uses the public GitHub API with sessionStorage caching and graceful rate-limit handling.',
      fa: 'داشبورد زنده آمار عمومی گیت‌هاب برای AmirNaderi1997: لیست مخازن، نمودار توزیع زبان‌ها، فید فعالیت اخیر و تعداد ستاره‌ها. از API عمومی گیت‌هاب با کش sessionStorage و مدیریت محدودیت نرخ استفاده می‌کند.',
    },
    tech: ['React', 'TypeScript'],
  },
  {
    slug: 'object-detector',
    resumeName: '',
    name: { en: 'Object Detector', fa: 'تشخیص اشیا' },
    category: 'playground',
    summary: {
      en: 'Webcam object detection with TensorFlow.js — everything runs on-device.',
      fa: 'تشخیص اشیا با وب‌کم و TensorFlow.js — همه چیز روی دستگاه شما اجرا می‌شود.',
    },
    description: {
      en: 'Real-time object detection using TensorFlow.js COCO-SSD model running entirely on-device. Draws bounding boxes and labels over the webcam feed. Camera access is requested only after a button press with a clear explanation. Nothing is uploaded.',
      fa: 'تشخیص اشیا بلادرنگ با مدل COCO-SSD در TensorFlow.js که کاملاً روی دستگاه اجرا می‌شود. کادرهای محصورکننده و برچسب‌ها روی تصویر وب‌کم رسم می‌شوند. دسترسی دوربین فقط پس از فشردن دکمه و توضیح واضح درخواست می‌شود. هیچ چیز آپلود نمی‌شود.',
    },
    tech: ['React', 'TypeScript', 'TensorFlow.js'],
  },
  {
    slug: 'audio-visualizer',
    resumeName: '',
    name: { en: 'Audio Visualizer', fa: 'تجسم صدا' },
    category: 'playground',
    summary: {
      en: 'Web Audio API visualizer with mic or file input — bars, waveform and radial modes.',
      fa: 'تجسم صوتی با Web Audio API از میکروفون یا فایل — حالت‌های میله‌ای، موج و شعاعی.',
    },
    description: {
      en: 'An audio visualizer using the Web Audio API. Feed it from your microphone or an uploaded audio file. Three visualization modes: frequency bars, waveform and radial. Microphone access is requested only after a button press.',
      fa: 'تجسم‌گر صوتی با Web Audio API. ورودی از میکروفون یا فایل صوتی بارگذاری‌شده. سه حالت: میله‌های فرکانسی، شکل موج و شعاعی. دسترسی میکروفون فقط پس از فشردن دکمه درخواست می‌شود.',
    },
    tech: ['React', 'TypeScript'],
  },
  {
    slug: 'generative-art',
    resumeName: '',
    name: { en: 'AI Image Studio', fa: 'استودیوی تصویر هوشمند' },
    category: 'playground',
    summary: {
      en: 'Describe a scene and generate a downloadable AI image.',
      fa: 'صحنه‌ای را توصیف کنید و تصویر ساخته‌شده با هوش مصنوعی را دانلود کنید.',
    },
    description: {
      en: 'Describe the image you want in English or Persian. A server-side image model generates a scene from your prompt; preview it and download the PNG. The API key stays on the server.',
      fa: 'تصویر دلخواه را به فارسی یا انگلیسی توصیف کنید. مدل ساخت تصویر در سرور از متن شما صحنه می‌سازد؛ آن را ببینید و فایل PNG را دانلود کنید. کلید API در سرور می‌ماند.',
    },
    tech: ['React', 'TypeScript', 'FastAPI', 'Jarvis API'],
  },
  {
    slug: 'tech-globe',
    resumeName: '',
    name: { en: '3D Tech Globe', fa: 'کره فناوری' },
    category: 'playground',
    summary: {
      en: 'A Three.js globe of my skills as floating tags — drag to rotate, click to explore.',
      fa: 'کره Three.js از مهارت‌های من به‌صورت برچسب‌های شناور — بکشید و بچرخانید، کلیک کنید.',
    },
    description: {
      en: 'A 3D globe built with Three.js showing a selection of resume skills as floating tags, with the complete skill list below. Drag to rotate, scroll to zoom, or select a skill to see projects that use it.',
      fa: 'کره سه‌بعدی ساخته‌شده با Three.js که گزیده‌ای از مهارت‌های رزومه را به‌صورت برچسب شناور نشان می‌دهد و فهرست کامل مهارت‌ها زیر آن قرار دارد. بکشید، بچرخانید یا مهارتی را انتخاب کنید تا پروژه‌های مرتبط را ببینید.',
    },
    tech: ['React', 'TypeScript', 'Three.js'],
  },
  {
    slug: 'neon-snake',
    resumeName: '',
    name: { en: 'Neon Snake', fa: 'مار نئونی' },
    category: 'playground',
    summary: {
      en: 'Arcade snake with neon style, keyboard + swipe controls and local high score.',
      fa: 'بازی مار آرکید با استایل نئونی، کنترل کیبورد و سوایپ و امتیاز بالای محلی.',
    },
    description: {
      en: 'Classic Snake with a neon arcade aesthetic. Keyboard arrows and touch swipe controls. Local high score saved in localStorage. Respects prefers-reduced-motion by toning down glow effects.',
      fa: 'بازی مار کلاسیک با ظاهر نئون آرکید. کنترل با کلیدهای جهتی و سوایپ لمسی. امتیاز بالا در localStorage ذخیره می‌شود. افکت‌های درخشش در حالت prefers-reduced-motion کاهش می‌یابند.',
    },
    tech: ['React', 'TypeScript', 'Canvas'],
  },
  {
    slug: 'typing-race',
    resumeName: '',
    name: { en: 'Typing Race', fa: 'مسابقه تایپ' },
    category: 'playground',
    summary: {
      en: 'Typing speed test in English or Persian — WPM, accuracy and a per-key heatmap.',
      fa: 'تست سرعت تایپ فارسی و انگلیسی — کلمه در دقیقه، دقت و نقشه حرارتی کلیدها.',
    },
    description: {
      en: 'A typing speed test supporting both English and Persian text. Measures words per minute and accuracy, with a per-key heatmap showing which keys slow you down. Switch languages mid-session.',
      fa: 'تست سرعت تایپ با پشتیبانی از متن فارسی و انگلیسی. سرعت (کلمه در دقیقه) و دقت را اندازه‌گیری می‌کند و نقشه حرارتی کلیدها را نشان می‌دهد. امکان تغییر زبان در جلسه.',
    },
    tech: ['React', 'TypeScript'],
  },
  {
    slug: 'crypto-ticker',
    resumeName: '',
    name: { en: 'Crypto Ticker', fa: 'تیکر رمزارز' },
    category: 'playground',
    summary: {
      en: 'Live Binance Spot prices with CoinGecko market data, sparklines and auto-refresh.',
      fa: 'قیمت زنده Binance Spot با اطلاعات بازار، نمودار خطی و تازه‌سازی خودکار از CoinGecko.',
    },
    description: {
      en: 'A live cryptocurrency ticker showing top coins from CoinGecko market data, with USDT-quoted prices and 24-hour changes streamed from Binance Spot over a public WebSocket. Seven-day sparklines and coin details refresh every 60 seconds; live prices update as Binance publishes ticker events. Shows connection and API error states.',
      fa: 'تیکر رمزارز زنده با فهرست و نمودارهای هفت‌روزه از داده‌های CoinGecko و قیمت‌های بر مبنای USDT و تغییر ۲۴ ساعته از جریان عمومی WebSocket صرافی Binance Spot. قیمت‌ها با انتشار رویدادهای تیکر Binance به‌روز می‌شوند و اطلاعات بازار و نمودارها هر ۶۰ ثانیه تازه‌سازی می‌شوند. وضعیت اتصال و خطای API نیز نمایش داده می‌شود.',
    },
    tech: ['React', 'TypeScript'],
  },
];

export const allProjects: readonly Project[] = [...projects, ...playgroundProjects];

export const featuredProjects = projects.filter((project) => project.featured);

export const projectsByCategory = (category: Project['category']) =>
  allProjects.filter((project) => project.category === category);

export const projectBySlug = (slug: string) =>
  allProjects.find((project) => project.slug === slug);

/** Every distinct tech tag across all projects, for the Projects page filter. */
export const allTechTags = [
  ...new Set(allProjects.flatMap((project) => project.tech)),
].sort((a, b) => a.localeCompare(b, 'en'));

/** Categories that actually have projects, in the resume's own order. */
export const usedCategories = [
  ...new Set(allProjects.map((project) => project.category)),
];
