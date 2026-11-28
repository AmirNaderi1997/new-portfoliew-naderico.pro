# Amirhossein Naderi
**Python Backend & AI Engineer** · FastAPI · LLM Applications · Linux Infrastructure

GitHub: [github.com/AmirNaderi1997](https://github.com/AmirNaderi1997) · Email: amirnaderi1997420@gmail.com · Phone: `[09134266895]`  · Location: `[Isfahan]` · Open to remote

---

## Summary

Backend engineer who builds complete AI products end to end: async Python APIs, background workers, PostgreSQL data models, React/TypeScript front ends, and the Docker/Nginx deployment that puts them on a VPS. Over the last year I have shipped an AI video editor that turns raw footage into finished vertical reels, a Lovable-style AI app builder with sandboxed code execution, and a RAG platform with semantic search, document translation and subscription billing. I integrate LLM and speech providers (OpenAI, Anthropic Claude, Gemini, ElevenLabs, faster-whisper) behind clean provider layers, and I have particular strength in Persian (RTL) language support, from ASR to PDF export. I back my work with automated tests (560+ in my largest project) and written release gates.

---

## Technical Skills

| Area | Tools |
| --- | --- |
| **Languages** | Python, TypeScript, JavaScript, Bash, SQL, HTML/CSS |
| **Backend** | FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, Django, REST, SSE, JWT, TOTP 2FA, rate limiting (SlowAPI) |
| **Async & jobs** | Celery, Arq, Redis, task retries and job state machines |
| **Data** | PostgreSQL, pgvector, Redis, SQLite, S3-compatible object storage |
| **AI / LLM** | OpenAI, Anthropic Claude, Google Gemini, RAG (chunking, embeddings, retrieval), streaming generation, structured output parsing, prompt design, LLM-driven planning |
| **Speech & media** | faster-whisper, ElevenLabs (STT/TTS), edge-tts, FFmpeg, MLT, OpenCV, Premiere Pro interchange (FCP7 XML, CEP panels) |
| **Frontend** | React 18/19, Vite, TypeScript, Tailwind CSS, Vitest, Testing Library |
| **DevOps** | Docker, Docker Compose, Nginx, Gunicorn/Uvicorn, systemd, Let's Encrypt, Linux (Ubuntu/Debian), shell installers |
| **Networking** | SSH tunneling, WireGuard, iptables, WebSocket proxies, DNS (MX/records) |
| **Integrations** | Telegram Bot API (aiogram, python-telegram-bot), Telegram Mini Apps, Instagram Graph API, Stripe, NOWPayments, Supabase, Daytona sandboxes |
| **Quality** | pytest (async, mocks, integration markers), Vitest, Jest, Playwright, test-driven release checklists |
| **Web & hosting** | Flask, SQLModel, Jinja2, vanilla JS, Create React App, GitHub Pages, Azure Web Apps, GitHub Actions deploy workflows |
| **Scraping & data APIs** | requests/httpx scrapers (IMDb, news/photo sources), NASA APOD, LibreTranslate, DNS-over-HTTPS |
| **Blockchain** | ERC-20 ABIs, Remix, token-interaction scripts in Python |
| **AI-assisted development** | Claude Code, Codex, Google AI Studio; spec-first agent workflows (SKILLS / RoadMap / Prompts / GuideLine docs) |

---

## Selected Projects

### AI Render: AI video editor for vertical reels
*Python, FastAPI, Celery, PostgreSQL, React + TypeScript, FFmpeg/MLT, OpenAI/Anthropic, faster-whisper, ElevenLabs* · [repo](https://github.com/AmirNaderi1997/AI_render)

- Built a local-first video pipeline that renders a JSON "Edit Plan" contract into 1080×1920, 30 fps MP4 reels, with a CLI (`validate`, `build`, `render --preview`) and a FastAPI + React web app on top.
- Added an AI layer that transcribes speech (faster-whisper tuned for Persian, plus ElevenLabs), lets editors correct words and timing, then regenerates the edit plan from the reviewed transcript; transcripts are cached by video hash, model and decoding settings.
- Designed a 100-preset visual-effect catalog (10 framing motions × 10 light treatments), frame-accurate transitions, captions (ASS), music ducking and loudness QC.
- Generated editable Premiere Pro packages (FCP7 XML, SRT, compatibility report) and a Premiere CEP bridge panel so editors can finish work in Premiere.
- Built "Hermes", a separate FastAPI service for publishing to Instagram professional accounts with per-user credentials.
- Productionized with Celery workers, Alembic migrations, Docker Compose, Nginx and written VPS release gates; ~180 Python modules and 560+ pytest tests.

### AI App Builder (Lovable-style platform)
*Python, FastAPI, async SQLAlchemy, Arq/Redis, Daytona sandboxes, React 19 + Tailwind, Supabase* · private repo

- Built the backend for a chat-driven web app builder: users describe an app, an LLM orchestrator streams code edits, and the result runs live in an isolated Daytona sandbox.
- Implemented an incremental search/replace diff parser, content-addressed file versioning with rollback, and context building for large projects.
- Added background workers for generation, deployment, asset extraction and sandbox cleanup; a Telegram bot interface; custom domains; and Supabase project provisioning.
- Hardened with JWT auth, Argon2 hashing, encrypted secrets and rate limiting; 440+ pytest tests with live-service tests isolated behind an `integration` marker.

### RAG Platform: document search, chat and translation
*FastAPI, PostgreSQL + pgvector, Celery, Redis, React + Vite, Stripe, S3 (boto3)* · private repo

- Built a retrieval-augmented generation platform: PDF/DOCX ingestion, cleaning and chunking, embeddings in pgvector, multi-query semantic search and grounded chat.
- Built a document translation pipeline with glossary, translation memory and quality metrics; exports to DOCX and PDF with correct Persian shaping (Vazirmatn, arabic-reshaper, python-bidi).
- Added subscriptions and usage metering with Stripe webhooks, an admin API, Gunicorn production config and staging/deployment documentation.

### SSH Manager Pro: multi-node SSH VPN management panel
*FastAPI, React + TypeScript, Celery, PostgreSQL, Redis, Docker, WireGuard* · [repo](https://github.com/AmirNaderi1997/ssh_panel)

- Central dashboard that manages remote nodes through a lightweight systemd agent: create, suspend and migrate accounts, track per-user traffic, auto-suspend over quota and force-disconnect sessions.
- Included TOTP 2FA, reseller credit system, Let's Encrypt automation with Nginx reload, gzip backup/restore and a one-line installer; optional WireGuard tunnel script for split panel/exit-node topology.

### OpenRoute: automated VPN provisioning with a Telegram storefront
*aiogram, FastAPI, async SQLAlchemy, PostgreSQL, Redis, Docker* · [repo](https://github.com/AmirNaderi1997/OpenRoute)

- Telegram bot and Mini App for buying and managing subscriptions, with automatic provisioning of SSH and V2Ray (VLESS Reality) accounts.
- Automated crypto checkout through NOWPayments webhooks plus a card-to-card flow where admins approve receipts inside a Telegram group; bilingual (EN/FA) documentation.

### Portfolew: personal portfolio platform *(in progress)*
- Bilingual (English/Persian, LTR/RTL) portfolio presenting every project and skill on this page, with the resume as a living document.

### All other projects

**Backend & full-stack**
- **fastapi**: multi-tool portfolio site in FastAPI + Jinja2 with routers for a crypto dashboard, web scraper, media downloader, server monitor, game dashboard, NASA and NatGeo image feeds and comments; SQLModel + SQLite user model, deployed with systemd + Nginx via a deploy script.
- **fastapi_portfolio**: earlier FastAPI + Jinja2 portfolio with contact page.
- **portfolio_django**: Django portfolio site with an IMDb scraper app, models, admin and templates.
- **chatbot1**: Flask + Flask-CORS web chatbot that proxies Gemini 2.5 Flash through a server-side endpoint.

**Linux, networking & infrastructure**
- **SSH-VPN-WebPanel**: complete SSH VPN user-management system for Ubuntu/Debian: dark glassmorphism web panel, WebSocket proxy to get past DPI, per-user traffic monitoring (Python), single-login enforcement, iptables rules, PostgreSQL setup and systemd services (Persian docs).
- **install-tunnels-from-source**: root-safe Bash installer that builds tunnel software from source, adding swap automatically on low-memory VPSs to avoid OOM during compilation.
- **DNS-Recorder**: MX DNS lookup tool using Google's DNS-over-HTTPS API.

**AI front-end apps**
- **ytdl**: React + TypeScript video downloader UI with a Gemini-powered "AI optimizer"; CI deploy workflow to Azure Web Apps.
- **temp-email-api-finder**: React + TypeScript tool that uses Gemini to find and describe temporary-email APIs; GitHub Pages + npm publish workflows.
- **AIchatbot (GlowAI)**: vanilla JS chatbot on Gemini 1.5 Flash with Markdown rendering, syntax highlighting and client-side key storage, hosted on GitHub Pages.
- **Translator (SwiftLingo)**: Google-Translate-style static app on the LibreTranslate API with offline fallback.

**Web & front-end**
- **imdb (CineScope)**: movie search engine UI over a public movie API.
- **Pictures**: daily photo gallery aggregating NASA APOD, BBC, NatGeo, Unsplash, Pexels, Pixabay and Getty, with source filters, search and modal viewer.
- **weather**: React weather app (Create React App) with live API fetches and Jest tests.
- **wikipedia**: Wikipedia article link finder.

**Blockchain**
- **AB**: Python ERC-20 ABI definitions for a token-interaction bot.

---

## Experience

**Independent Software Engineer: AI products & backend systems** · `[start year]`–Present · Remote
- Design, build and deploy full-stack products for clients and my own ventures, from data model to VPS, including the projects above.
- Typical engagement: FastAPI service + PostgreSQL + Redis workers, React/TypeScript UI, LLM/speech integration, Dockerized deploy behind Nginx with TLS.
- Write the planning layer alongside the code (skills map, roadmap, release checklist, task prompts) so AI coding agents and collaborators can pick up work safely.

`[Add any employed roles here: company, title, dates, 2–3 outcome bullets each]`

---

## Education
`[ Materials and Metallurgical Engineer, ARAK university]`

## Languages
Persian (native) · English (`[professional working proficiency]`)
