"""The /dl/* router: info, job creation, SSE progress, file download, thumbnail proxy.

Nothing here passes user input to a shell. Detection runs first; unsupported links are
refused before any backend is touched. The thumbnail proxy only serves URLs we stored
ourselves while resolving a media item, so it cannot be used as an open proxy.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from urllib.parse import urljoin, urlparse

import requests
from pathlib import Path

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

from .backends import Backend, BackendError, ProbedMedia
from .config import DownloaderSettings
from .db import DownloaderStore, UsageExceeded, hash_ip
from .detect import UnsupportedURL, detect
from .schemas import FormatOut, InfoRequest, InfoResponse, JobOut, JobRequest
from .worker import DownloadManager

log = logging.getLogger("art-proxy.downloader")

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
MAX_THUMB_BYTES = 5 * 1024 * 1024


_IG_SHARE = re.compile(
    r"^(?:https?://)?(?:(?:www|m)\.)?instagram\.com/share/"
    r"((?:(?:p|reels?)/)?[A-Za-z0-9_-]{5,64})/?(?:[?#].*)?$", re.I
)


def _resolve_media(raw: str, proxy: str):
    url = raw.strip()
    if not _IG_SHARE.fullmatch(url):
        return detect(url)

    # Share tokens refer to redirects, not post IDs. Rebuild each request
    # from the allowlisted path and never fetch an arbitrary Location.
    with requests.Session() as session:
        session.trust_env = False
        if proxy:
            session.proxies["https"] = proxy
        for _ in range(3):
            match = _IG_SHARE.fullmatch(url)
            if not match:
                break
            url = "https://www.instagram.com/share/" + match[1] + "/"
            with session.get(url, allow_redirects=False, stream=True, timeout=(5, 10)) as response:
                if not response.is_redirect:
                    raise UnsupportedURL("Instagram share link unavailable")
                url = urljoin(url, response.headers["Location"])
            if not _IG_SHARE.fullmatch(url):
                post = detect(url)
                if post.source == "instagram":
                    return post
                break
    raise UnsupportedURL("Instagram share did not resolve to a post")


def _client_ip(request: Request, trust_forwarded_for: bool) -> str:
    if trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return request.client.host if request.client else "unknown"


def create_downloader_router(
    settings: DownloaderSettings,
    manager: DownloadManager,
    store: DownloaderStore,
    backends: dict[str, Backend],
    *,
    trust_forwarded_for: bool = False,
    thumbnail_transport: httpx.AsyncBaseTransport | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/dl")

    @router.post("/info", response_model=InfoResponse)
    async def info(body: InfoRequest, page: int = 1):
        from .youtube_extra import playlist_id, playlist
        key = playlist_id(body.url.strip())
        if key:
            if not 1 <= page <= 200:
                return JSONResponse(status_code=422, content={"detail":"Invalid page"})
            try:
                data = await asyncio.to_thread(playlist, backends["youtube"], key, page)
                return JSONResponse(content=data)
            except Exception:
                return JSONResponse(status_code=503, content={"detail":"Playlist unavailable"})
        try:
            detected = await asyncio.to_thread(_resolve_media, body.url, settings.proxy_url)
        except requests.RequestException:
            log.warning("downloader info: Instagram share lookup failed")
            return JSONResponse(status_code=503, content={"detail": "Instagram share lookup failed."})
        except UnsupportedURL as exc:
            log.warning("downloader info rejected: %s", exc)
            return JSONResponse(status_code=422, content={"detail": str(exc)})

        backend = backends[detected.source]
        try:
            probed: ProbedMedia = await asyncio.to_thread(backend.probe, detected)
        except BackendError as exc:
            return _backend_response(exc, "info", detected.source)
        except Exception:  # noqa: BLE001
            log.exception("probe failed")
            return JSONResponse(
                status_code=503, content={"detail": "Could not read that link right now."}
            )

        media_id = store.upsert_media(
            source=detected.source,
            source_id=detected.source_id,
            url=detected.normalized_url,
            title=probed.title,
            author=probed.author,
            duration_s=probed.duration_s,
            thumbnail_url=_safe_thumbnail(probed.thumbnail_url, detected.source),
        )
        return InfoResponse(
            source=detected.source,
            source_id=detected.source_id,
            media_id=media_id,
            title=probed.title,
            author=probed.author,
            duration_s=probed.duration_s,
            thumbnail=f"/dl/media/{media_id}/thumbnail" if _safe_thumbnail(probed.thumbnail_url, detected.source) else "",
            formats=[FormatOut(**fmt.__dict__) for fmt in probed.formats],
        )

    @router.post("/jobs", response_model=JobOut)
    async def create_job(body: JobRequest, request: Request):
        try:
            detected = await asyncio.to_thread(_resolve_media, body.url, settings.proxy_url)
        except requests.RequestException:
            log.warning("downloader jobs: Instagram share lookup failed")
            return JSONResponse(status_code=503, content={"detail": "Instagram share lookup failed."})
        except UnsupportedURL as exc:
            log.warning("downloader jobs rejected: %s", exc)
            return JSONResponse(status_code=422, content={"detail": str(exc)})

        ip = _client_ip(request, trust_forwarded_for)
        ip_digest = hash_ip(ip, settings.ip_salt)
        try:
            store.check_and_record_usage(
                ip_digest,
                per_ip_per_day=settings.per_ip_per_day,
                global_per_day=settings.global_per_day,
            )
        except UsageExceeded as exc:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(exc.retry_after)},
                content={"detail": "Daily download limit reached. Try again tomorrow."},
            )

        # Probe (cheap, cached in media) to validate limits and capture a title before
        # we commit a job. A probe failure refunds the usage slot.
        backend = backends[detected.source]
        try:
            probed = await asyncio.to_thread(backend.probe, detected)
        except BackendError as exc:
            store.refund_usage(ip_digest)
            return _backend_response(exc, "jobs", detected.source)
        except Exception:  # noqa: BLE001
            store.refund_usage(ip_digest)
            log.exception("probe failed during job creation")
            return JSONResponse(
                status_code=503, content={"detail": "Could not read that link right now."}
            )

        if not any(fmt.kind == body.kind and fmt.quality == body.quality for fmt in probed.formats):
            store.refund_usage(ip_digest)
            return JSONResponse(status_code=422, content={"detail": "Choose an available format."})

        media_id = store.upsert_media(
            source=detected.source,
            source_id=detected.source_id,
            url=detected.normalized_url,
            title=probed.title,
            author=probed.author,
            duration_s=probed.duration_s,
            thumbnail_url=_safe_thumbnail(probed.thumbnail_url, detected.source),
        )
        job_id = uuid.uuid4().hex
        store.create_job(
            job_id=job_id,
            media_id=media_id,
            kind=body.kind,
            quality=body.quality,
            ip_hash=ip_digest,
        )
        manager.enqueue(job_id, detected, body.kind, body.quality, probed.title)
        return JobOut(id=job_id, status="queued", progress=0.0, kind=body.kind, quality=body.quality, title=probed.title)

    @router.get("/jobs/{job_id}")
    async def job_status(job_id: str):
        row = store.get_job(job_id)
        if row is None:
            return JSONResponse(status_code=404, content={"detail": "Unknown job."})
        return JobOut(
            id=row["id"],
            status=row["status"],
            progress=row["progress"],
            kind=row["kind"],
            quality=row["quality"],
            title=row["title"],
            file_size=row["file_size"],
            error=row["error"],
        )

    @router.get("/jobs/{job_id}/events")
    async def job_events(job_id: str):
        async def stream():
            async for event in manager.subscribe(job_id):
                yield f"data: {json.dumps(event)}\n\n"

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.get("/jobs/{job_id}/file")
    async def job_file(job_id: str, request: Request):
        row = store.get_job(job_id)
        if row is None:
            return JSONResponse(status_code=404, content={"detail": "Unknown job."})
        if row["status"] == "expired" or (row["expires_at"] and row["expires_at"] <= store.now()):
            return JSONResponse(status_code=410, content={"detail": "This file has expired."})
        if row["status"] != "done" or not row["file_path"]:
            return JSONResponse(status_code=409, content={"detail": "This download is not ready."})
        path = Path(row["file_path"])
        if not path.resolve().is_relative_to(Path(settings.download_dir).resolve()) or not path.exists():
            return JSONResponse(status_code=410, content={"detail": "This file is no longer available."})
        # Range responses may be only one piece of a larger browser download, so
        # leave the file for subsequent ranges and the one-hour fallback cleanup.
        full_response = "range" not in request.headers
        filename = _download_name(row["title"], row["source"], path.suffix)
        return FileResponse(
            path,
            filename=filename,
            headers={"Cache-Control": "no-store"},
            background=(
                BackgroundTask(manager.complete_delivery, job_id, str(path))
                if full_response else None
            ),
        )

    @router.get("/media/{media_id}/thumbnail")
    async def media_thumbnail(media_id: int):
        row = store.get_media(media_id)
        if row is None or not row["thumbnail_url"]:
            return JSONResponse(status_code=404, content={"detail": "No thumbnail."})
        headers = {"User-Agent": _BROWSER_UA, "Referer": f"https://www.{row['source']}.com/"}
        try:
            # httpx calls remote DNS SOCKS "socks5" while requests/yt-dlp use
            # "socks5h". Both resolve the media host through Xray.
            httpx_proxy = settings.proxy_url.replace("socks5h://", "socks5://") or None
            async with httpx.AsyncClient(timeout=15.0, transport=thumbnail_transport, proxy=httpx_proxy, follow_redirects=False) as client:
                upstream = await client.get(row["thumbnail_url"], headers=headers)
        except httpx.HTTPError:
            return JSONResponse(status_code=502, content={"detail": "Thumbnail unavailable."})
        content_type = upstream.headers.get("content-type", "")
        if upstream.status_code != 200 or not content_type.startswith("image/"):
            return JSONResponse(status_code=502, content={"detail": "Thumbnail unavailable."})
        body = upstream.content
        if len(body) > MAX_THUMB_BYTES:
            return JSONResponse(status_code=502, content={"detail": "Thumbnail too large."})
        return Response(
            content=body,
            media_type=content_type,
            headers={"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"},
        )

    from .private_instagram import private_router
    router.include_router(private_router(settings, store, lambda r: _client_ip(r, trust_forwarded_for)))
    return router


def _safe_thumbnail(url: str, source: str) -> str:
    """Keep upstream image fetches on known platform CDNs only."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    allowed = (
        host == "i.ytimg.com" or host == "img.youtube.com"
        if source == "youtube"
        else host == "cdninstagram.com" or host.endswith(".cdninstagram.com")
        or host == "fbcdn.net" or host.endswith(".fbcdn.net")
    )
    return url if parsed.scheme == "https" and allowed and not parsed.username and not parsed.password else ""


def _backend_response(exc: BackendError, endpoint: str, source: str) -> JSONResponse:
    from .worker import _client_error

    code, message = _client_error(exc)
    log.warning("downloader %s probe failed: %s %s", endpoint, source, code)
    status = 404 if code == "not_found" else 422 if code in {"private", "too_long"} else 503
    return JSONResponse(status_code=status, content={"detail": message, "code": code})


def _download_name(title: str, source: str, suffix: str) -> str:
    base = _SAFE_NAME.sub("_", (title or source).strip())[:60].strip("_") or source
    return f"{base}{suffix}"
