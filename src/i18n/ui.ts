import type { Localized } from '../content/types';

/**
 * Chrome strings — labels that belong to the interface rather than to the resume.
 * Resume content lives in src/content; nothing here duplicates it.
 */
export const ui = {
  flowData: { en: 'Data', fa: 'داده' },
  flowService: { en: 'Service', fa: 'سرویس' },
  flowProduct: { en: 'Product', fa: 'محصول' },
  startHere: { en: 'Start with this project', fa: 'از این پروژه شروع کنید' },
  readCaseStudy: { en: 'Explore the project', fa: 'دیدن جزئیات پروژه' },
  tryTools: { en: 'Try something I built', fa: 'چیزی که ساخته‌ام را امتحان کنید' },
  tryChat: { en: 'AI chat', fa: 'گفت‌وگو با هوش مصنوعی' },
  tryDownloader: { en: 'Media downloader', fa: 'دانلودر رسانه' },
  talkProject: { en: 'Talk about a project', fa: 'دربارهٔ یک پروژه صحبت کنیم' },
  pauseAnimation: { en: 'Pause animation', fa: 'توقف حرکت' },
  playAnimation: { en: 'Play animation', fa: 'پخش حرکت' },
  playPreview: { en: 'Play preview', fa: 'پخش پیش‌نمایش' },
  pausePreview: { en: 'Pause preview', fa: 'توقف پیش‌نمایش' },
  motionNote: {
    en: 'A five-second study made with my motion tool.',
    fa: 'یک نمونهٔ پنج‌ثانیه‌ای، ساخته‌شده با ابزار موشن من.',
  },
  motionData: { en: 'Pieces finding their place', fa: 'از پراکندگی تا نظم' },
  motionDuration: { en: '5 seconds', fa: '۵ ثانیه' },
  motionCreate: { en: 'Make your own motion', fa: 'موشن خودت را بساز' },
  motionGalleryHeading: { en: 'More motion studies', fa: 'نمونه‌های موشن بیشتر' },
  motionGalleryNote: {
    en: 'Three eight-second films composed and rendered by the same motion pipeline.',
    fa: 'سه فیلم هشت‌ثانیه‌ای که با همین موتور موشن طراحی و رندر شده‌اند.',
  },
  motionEightSeconds: { en: '8 seconds', fa: '۸ ثانیه' },
  motionDawn: { en: 'Sketch to launch at dawn', fa: 'از طرح تا انتشار، در سپیده‌دم' },
  motionNight: { en: 'Dream to ship by night', fa: 'از رؤیا تا انتشار، در شب' },
  motionType: { en: 'Think, design, ship', fa: 'فکر، طراحی، انتشار' },
  motionPlaybackError: {
    en: 'The preview could not play. Try the play button again.',
    fa: 'پیش‌نمایش پخش نشد. دکمهٔ پخش را دوباره بزنید.',
  },
  systemLayers: { en: 'Data, services, product', fa: 'داده، سرویس، محصول' },
  askAi: { en: 'Ask AI', fa: 'از هوش مصنوعی بپرسید' },
  loading: { en: 'Loading…', fa: 'در حال بارگذاری…' },
  skipToContent: { en: 'Skip to content', fa: 'پرش به محتوا' },
  switchLanguage: { en: 'Change language', fa: 'تغییر زبان' },
  switchTheme: { en: 'Change theme', fa: 'تغییر پوسته' },
  themeAuto: { en: 'Auto', fa: 'خودکار' },
  themeSchedule: {
    en: 'Local time: light 07:00–19:00, dark at night',
    fa: 'ساعت محلی: ۷ تا ۱۹ روشن، شب‌ها تاریک',
  },
  themeDark: { en: 'Dark', fa: 'تاریک' },
  themeLight: { en: 'Light', fa: 'روشن' },

  // Navigation
  navHome: { en: 'Home', fa: 'خانه' },
  navProjects: { en: 'Projects', fa: 'پروژه‌ها' },
  navSkills: { en: 'Skills', fa: 'مهارت‌ها' },
  navResume: { en: 'Resume', fa: 'رزومه' },
  navPlayground: { en: 'Playground', fa: 'آزمایشگاه' },
  comingSoon: { en: 'Soon', fa: 'به‌زودی' },
  mainNavigation: { en: 'Main navigation', fa: 'ناوبری اصلی' },

  // Home
  heroViewProjects: { en: 'View projects', fa: 'دیدن پروژه‌ها' },
  heroViewResume: { en: 'Read the resume', fa: 'خواندن رزومه' },
  heroGithub: { en: 'GitHub', fa: 'گیت‌هاب' },
  location: { en: 'Location', fa: 'موقعیت مکانی' },
  skillAreas: { en: 'Skill areas', fa: 'حوزه‌های مهارتی' },
  heroSystemsTitle: { en: 'Product stack', fa: 'پشته محصول' },
  heroArchitectureLabel: {
    en: 'A typical product stack: FastAPI for APIs, Celery for background jobs, and PostgreSQL for data.',
    fa: 'نمونه‌ای از پشته یک محصول: FastAPI برای API، ‏Celery برای پردازش پس‌زمینه و PostgreSQL برای داده.',
  },
  heroArchitectureSummary: { en: 'API · jobs · data', fa: 'API · پردازش · داده' },
  heroLayerApi: { en: 'API layer', fa: 'لایه API' },
  heroLayerJobs: { en: 'Background jobs', fa: 'پردازش پس‌زمینه' },
  heroLayerData: { en: 'Data layer', fa: 'لایه داده' },
  featuredHeading: { en: 'Featured work', fa: 'کارهای منتخب' },
  featuredNote: {
    en: 'Five projects that show the range: AI pipelines, sandboxed code execution, retrieval, and the Linux operations under all of it.',
    fa: 'پنج پروژه که گستره کار را نشان می‌دهد: پایپ‌لاین هوش مصنوعی، اجرای کد در سندباکس، بازیابی اطلاعات و عملیات لینوکسی زیر همه آن‌ها.',
  },
  skillsOverviewHeading: { en: 'Skills', fa: 'مهارت‌ها' },
  allProjectsLink: { en: 'All projects', fa: 'همه پروژه‌ها' },
  allSkillsLink: { en: 'All skills', fa: 'همه مهارت‌ها' },
  contactHeading: { en: 'Contact', fa: 'تماس' },
  contactNote: {
    en: 'Open to remote backend and AI engineering work. The fastest way to reach me is email.',
    fa: 'آماده همکاری دورکاری در حوزه بک‌اند و هوش مصنوعی. سریع‌ترین راه ارتباط، ایمیل است.',
  },

  // Projects
  projectsHeading: { en: 'Projects', fa: 'پروژه‌ها' },
  projectsIntro: {
    en: 'Everything on the resume, public and private. Filter by category or technology, or search by name.',
    fa: 'همه آنچه در رزومه آمده است، عمومی و خصوصی. با دسته‌بندی یا فناوری فیلتر کنید، یا نام را جستجو کنید.',
  },
  searchLabel: { en: 'Search projects', fa: 'جستجوی پروژه‌ها' },
  searchPlaceholder: {
    en: 'Search by name or technology…',
    fa: 'جستجو بر اساس نام یا فناوری…',
  },
  filterCategory: { en: 'Category', fa: 'دسته‌بندی' },
  filterTech: { en: 'Technology', fa: 'فناوری' },
  filterAll: { en: 'All', fa: 'همه' },
  clearFilters: { en: 'Clear filters', fa: 'پاک کردن فیلترها' },
  resultCount: { en: 'projects', fa: 'پروژه' },
  noResults: {
    en: 'No project matches these filters.',
    fa: 'هیچ پروژه‌ای با این فیلترها مطابقت ندارد.',
  },

  // Project cards and detail
  privateSource: { en: 'Private, demo on request', fa: 'خصوصی، دمو در صورت درخواست' },
  inProgressSource: { en: 'In progress', fa: 'در حال توسعه' },
  viewSource: { en: 'View source', fa: 'مشاهده کد منبع' },
  openRepo: { en: 'Open repository', fa: 'باز کردن مخزن' },
  featured: { en: 'Featured', fa: 'منتخب' },
  forkNote: { en: 'Fork, studied', fa: 'فورک، مطالعه‌شده' },
  stackHeading: { en: 'Stack', fa: 'فناوری‌ها' },
  highlightsHeading: { en: 'What it does', fa: 'چه می‌کند' },
  backToProjects: { en: 'Back to projects', fa: 'بازگشت به پروژه‌ها' },
  readMore: { en: 'Details', fa: 'جزئیات' },

  // Skills
  skillsHeading: { en: 'Skills', fa: 'مهارت‌ها' },
  skillsIntro: {
    en: 'The Technical Skills table from the resume, grouped as the resume groups it.',
    fa: 'جدول مهارت‌های فنی رزومه، با همان گروه‌بندی رزومه.',
  },
  skillCount: { en: 'tools', fa: 'ابزار' },

  // Resume
  resumeHeading: { en: 'Resume', fa: 'رزومه' },
  downloadPdf: { en: 'Download PDF', fa: 'دریافت PDF' },
  printHint: {
    en: 'Opens your browser’s print dialog — choose "Save as PDF".',
    fa: 'پنجره چاپ مرورگر باز می‌شود — گزینه «ذخیره به‌صورت PDF» را انتخاب کنید.',
  },

  // Playground
  playgroundHeading: { en: 'Playground', fa: 'آزمایشگاه' },
  playgroundIntro: {
    en: 'Try AI chat, media tools, games and browser experiments.',
    fa: 'گفت‌وگو با هوش مصنوعی، ابزارهای رسانه، بازی‌ها و تجربه‌های مرورگری را امتحان کنید.',
  },
  backToPlayground: { en: 'Back to playground', fa: 'بازگشت به آزمایشگاه' },

  // Footer and errors
  footerBuiltWith: {
    en: 'Built with React, TypeScript and Tailwind. Source on GitHub.',
    fa: 'ساخته‌شده با React، TypeScript و Tailwind. کد منبع در گیت‌هاب.',
  },
  notFoundTitle: { en: 'Page not found', fa: 'صفحه پیدا نشد' },
  notFoundBody: {
    en: 'That URL does not exist on this site.',
    fa: 'این نشانی در سایت وجود ندارد.',
  },
  backHome: { en: 'Back home', fa: 'بازگشت به خانه' },
  // Redesign: command palette, hero, bento and contact
  paletteOpen: { en: 'Search or jump to…', fa: 'جستجو یا رفتن به…' },
  paletteLabel: { en: 'Command menu', fa: 'منوی فرمان' },
  paletteInput: {
    en: 'Type a page, project or action',
    fa: 'نام صفحه، پروژه یا فرمان را بنویسید',
  },
  paletteEmpty: { en: 'Nothing matches that.', fa: 'موردی پیدا نشد.' },
  paletteHint: {
    en: '↑↓ to move · Enter to open · Esc to close',
    fa: '↑↓ جابه‌جایی · Enter باز کردن · Esc بستن',
  },
  paletteGroupPages: { en: 'Pages', fa: 'صفحه‌ها' },
  paletteGroupProjects: { en: 'Projects', fa: 'پروژه‌ها' },
  paletteGroupPlayground: { en: 'Playground', fa: 'آزمایشگاه' },
  paletteGroupActions: { en: 'Actions', fa: 'فرمان‌ها' },
  paletteSwitchLanguage: { en: 'Switch to Persian', fa: 'تغییر به انگلیسی' },
  paletteThemeLight: { en: 'Use light theme', fa: 'پوسته روشن' },
  paletteThemeDark: { en: 'Use dark theme', fa: 'پوسته تاریک' },
  paletteThemeAuto: { en: 'Follow local time for theme', fa: 'پوسته بر اساس ساعت محلی' },
  paletteCopyEmail: { en: 'Copy email address', fa: 'کپی نشانی ایمیل' },
  consoleTitle: { en: 'release log', fa: 'گزارش انتشار' },
  consoleShipped: { en: 'shipped to production', fa: 'منتشرشده در محیط عملیاتی' },
  localTime: { en: 'Local time in Isfahan', fa: 'ساعت محلی اصفهان' },
  bentoAskTitle: {
    en: 'Ask my AI anything about my work.',
    fa: 'هر سؤالی دربارهٔ کارهایم دارید، از هوش مصنوعی‌ام بپرسید.',
  },
  bentoMotionEyebrow: { en: 'motion · made by my tool', fa: 'موشن · ساخت ابزار خودم' },
  contactTitle: { en: 'Have a product to build?', fa: 'محصولی برای ساختن دارید؟' },
  copyEmail: { en: 'Copy email', fa: 'کپی ایمیل' },
  copied: { en: 'Copied', fa: 'کپی شد' },
  emailMe: { en: 'Email me', fa: 'ایمیل بزنید' },
  backToTop: { en: 'Back to top', fa: 'بازگشت به بالا' },
  pressToSearch: { en: 'to search', fa: 'برای جستجو' },
} satisfies Record<string, Localized>;

/** Per-page SEO copy. Kept beside the UI strings so a new page cannot forget it. */
export const seo = {
  homeTitle: { en: '', fa: '' },
  homeDescription: {
    en: 'Amirhossein Naderi — Python Backend & AI Engineer. FastAPI, LLM applications and Linux infrastructure: AI video rendering, sandboxed app generation, RAG platforms.',
    fa: 'امیرحسین نادری — مهندس بک‌اند پایتون و هوش مصنوعی. FastAPI، اپلیکیشن‌های مبتنی بر LLM و زیرساخت لینوکس: رندر ویدیوی هوشمند، تولید اپلیکیشن در سندباکس و پلتفرم‌های RAG.',
  },
  projectsTitle: { en: 'Projects', fa: 'پروژه‌ها' },
  projectsDescription: {
    en: 'Every project from the resume: AI pipelines, backend platforms, Linux and networking tooling, and front-end apps. Filter by category, technology or name.',
    fa: 'همه پروژه‌های رزومه: پایپ‌لاین‌های هوش مصنوعی، پلتفرم‌های بک‌اند، ابزارهای لینوکس و شبکه و اپلیکیشن‌های فرانت‌اند. با دسته، فناوری یا نام فیلتر کنید.',
  },
  skillsTitle: { en: 'Skills', fa: 'مهارت‌ها' },
  skillsDescription: {
    en: 'Technical skills grouped by area: Python and TypeScript, FastAPI, async jobs, PostgreSQL and pgvector, LLM and speech providers, DevOps and networking.',
    fa: 'مهارت‌های فنی به‌تفکیک حوزه: Python و TypeScript، FastAPI، پردازش پس‌زمینه، PostgreSQL و pgvector، سرویس‌های LLM و گفتار، دواپس و شبکه.',
  },
  resumeTitle: { en: 'Resume', fa: 'رزومه' },
  resumeDescription: {
    en: 'The full resume of Amirhossein Naderi, Python Backend & AI Engineer, in English and Persian, printable to PDF.',
    fa: 'رزومه کامل امیرحسین نادری، مهندس بک‌اند پایتون و هوش مصنوعی، به انگلیسی و فارسی، با قابلیت چاپ در PDF.',
  },
  playgroundTitle: { en: 'Playground', fa: 'آزمایشگاه' },
  playgroundDescription: {
    en: 'Ten interactive browser experiments: a Persian Wordle, terminal portfolio, GitHub stats, object detection, audio visualizer, generative art, 3D globe, Snake, typing race and crypto ticker.',
    fa: 'ده آزمایش تعاملی مرورگری: واژل فارسی، ترمینال نمونه‌کار، آمار گیت‌هاب، تشخیص اشیا، تجسم صدا، هنر مولد، کره سه‌بعدی، مار، مسابقه تایپ و تیکر رمزارز.',
  },
  notFoundTitle: { en: 'Page not found', fa: 'صفحه پیدا نشد' },
} satisfies Record<string, Localized>;

export const categoryLabel = {
  flagship: { en: 'Flagship', fa: 'شاخص' },
  'in-progress': { en: 'In progress', fa: 'در حال توسعه' },
  backend: { en: 'Backend & full-stack', fa: 'بک‌اند و فول‌استک' },
  infrastructure: { en: 'Linux & networking', fa: 'لینوکس و شبکه' },
  'ai-apps': { en: 'AI apps', fa: 'اپلیکیشن‌های هوش مصنوعی' },
  web: { en: 'Web & front-end', fa: 'وب و فرانت‌اند' },
  blockchain: { en: 'Blockchain', fa: 'بلاکچین' },
  playground: { en: 'Playground', fa: 'آزمایشگاه' },
} satisfies Record<string, Localized>;
