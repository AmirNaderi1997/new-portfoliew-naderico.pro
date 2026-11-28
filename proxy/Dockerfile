FROM node:22-bookworm-slim AS node
FROM python:3.12-slim-bookworm

COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && npm install --global hyperframes@0.8.181 \
    && npm cache clean --force

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv/art-proxy

# ffmpeg: yt-dlp needs it to extract MP3 and to merge video+audio.
# unzip + curl: only to install Deno, then removed.
# Deno: the JavaScript runtime recent yt-dlp requires to download from YouTube.
ENV DENO_INSTALL=/usr/local
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg chromium ca-certificates curl unzip \
    && curl -fsSL https://deno.land/install.sh | sh -s -- -y \
    && apt-get purge -y curl unzip \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data/downloads && chown -R appuser:appuser /data

# Dedicated SQLite files. Each is mounted on the /data volume in compose.
ENV ART_DB_PATH=/data/art_proxy.sqlite3 \
    IMAGE_DB_PATH=/data/image_proxy.sqlite3 \
    SPEECH_DB_PATH=/data/speech_proxy.sqlite3 \
    DL_DB_PATH=/data/downloader.sqlite3 \
    DL_DOWNLOAD_DIR=/data/downloads \
    CHAT_DB_PATH=/data/chat.sqlite3 \
    MOTION_DB_PATH=/data/motion.sqlite3 \
    MOTION_DIR=/data/motion \
    MOTION_WORK_DIR=/data/motion-work \
    MOTION_HYPERFRAMES_CMD=hyperframes \
    MOTION_CHROME_PATH=/usr/bin/chromium
ENV PORTFOLIO_CONTENT_ROOT=/srv
# Caches must live on a writable path because the production container is read-only.
ENV XDG_CACHE_HOME=/tmp/.cache \
    DENO_DIR=/tmp/deno

COPY requirements.txt ./
COPY wheelhouse ./wheelhouse
RUN pip install --no-index --find-links=wheelhouse -r requirements.txt \
    || pip install -r requirements.txt \
    && rm -rf wheelhouse

COPY app ./app
COPY asgi.py ./

USER appuser
EXPOSE 8787

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8787/health', timeout=3).status == 200 else 1)"

# One worker: rate limits and the daily cap live in process memory.
CMD ["uvicorn", "asgi:app", "--host", "0.0.0.0", "--port", "8787", "--workers", "1"]
