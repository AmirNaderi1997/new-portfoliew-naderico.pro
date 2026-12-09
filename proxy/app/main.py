"""FastAPI entry point for text-directed art and generated images.

POST /art turns a short description into validated canvas parameters. The Jarvis key
stays here, on the server. Clients receive only art parameters or a generic error.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from .readiness import AI_PATHS, FallbackReadiness, ProviderReadiness
from .config import Settings
from .chat import ChatStore, JarvisChatClient, create_chat_router
from .director import DirectorError, SYSTEM_PROMPT, build_user_input, parse_art_params
from .downloader.backends import Backend, build_backends
from .downloader.config import DownloaderSettings
from .downloader.db import DownloaderStore
from .downloader.router import create_downloader_router
from .downloader.worker import DownloadManager
from .jarvis import FallbackImageClient, ImageClient, ImageQuotaExhausted, JarvisImageClient, image_media_type, JarvisTextClient, TextClient
from .limits import LimitExceeded, SqliteRateLimiter
from .motion import MotionManager, MotionStore, create_motion_router
from .motion_audio import AudioStudio, MusicCatalog
from .motion_config import MotionSettings
from .motion_director import MotionDirector
from .motion_text import build_text_clients, build_html_clients
from .motion_render import HyperframesRenderer, Renderer
from .motion_soundtrack import SoundtrackBuilder, SpeechLimitReached
from .motion_translate import MotionLinguist
from .upstream import UpstreamError
from .motion_credits import provider_balance_reader
from .schemas import ArtRequest, ArtResponse, ImageRequest
from .speech import NoSpeechError, SynthesizeRequest, TranscribeRequest
from .speech_routing import RoutedSpeechClient

log = logging.getLogger("art-proxy")

GENERIC_UNAVAILABLE = "The art generator is unavailable right now. Try again later."
GENERIC_IMAGE_UNAVAILABLE = "Image generation is unavailable right now. Try again later."
IMAGE_QUOTA_EXHAUSTED = "Image generation has used its current budget. Please try again later."
MAX_TOKENS = 900


def create_app(
    settings: Settings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    clock=None,
    downloader_settings: DownloaderSettings | None = None,
    downloader_backends: dict[str, Backend] | None = None,
    thumbnail_transport: httpx.AsyncBaseTransport | None = None,
    chat_client=None,
    motion_settings: MotionSettings | None = None,
    motion_text_clients: list[TextClient] | None = None,
    motion_renderer: Renderer | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()

    readiness = ProviderReadiness(
        settings.jarvis_api_key, settings.jarvis_base_url,
        proxy=settings.jarvis_proxy_url, transport=transport,
    )
    image_readiness = readiness
    arvan_readiness = ProviderReadiness(settings.arvan_api_key, settings.arvan_base_url, transport=transport)
    speech_readiness = arvan_readiness if settings.speech_provider == "arvan" else readiness
    # Transcription is ready when Arvan or the Jarvis fallback authenticates.
    stt_readiness = (FallbackReadiness(arvan_readiness, readiness)
                     if settings.stt_provider == "arvan" and settings.arvan_api_key else readiness)

    class ProviderUnavailable(Exception):
        def __init__(self, code: str) -> None:
            self.code = code

    async def provider_guard(request: Request) -> None:
        if request.method == "POST" and request.url.path in AI_PATHS:
            probe = (speech_readiness if request.url.path == "/speech/synthesize" else
                     stt_readiness if request.url.path == "/speech/transcribe" else
                     image_readiness if request.url.path == "/image" else readiness)
            if error := await probe.check():
                raise ProviderUnavailable(error)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await dl_manager.start()
        try:
            await motion_manager.start()
            try:
                yield
            finally:
                await motion_manager.stop()
                motion_store.close()
        finally:
            await dl_manager.stop()
            dl_store.close()

    app = FastAPI(
        title="Generative Art Proxy",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
        dependencies=[Depends(provider_guard)],
    )

    @app.exception_handler(ProviderUnavailable)
    async def provider_unavailable(_request: Request, exc: ProviderUnavailable):
        return JSONResponse(status_code=503, headers={"Retry-After": "60", "Cache-Control": "no-store"},
                            content={"detail": "AI service is temporarily unavailable.", "code": exc.code})

    @app.get("/ready")
    async def ready() -> JSONResponse:
        error = await readiness.check()
        image_error = await image_readiness.check()
        speech_error = await speech_readiness.check()
        stt_error = await stt_readiness.check()
        degraded = error or image_error or speech_error or stt_error
        return JSONResponse(status_code=503 if degraded else 200, headers={"Cache-Control": "no-store"},
                            content={"status": "degraded" if degraded else "ready", "provider": error or "authenticated",
                                     "image_provider": "jarvis", "image_auth": image_error or "authenticated",
                                     "speech_provider": settings.speech_provider, "speech_auth": speech_error or "authenticated",
                                     "stt_provider": settings.stt_provider if settings.arvan_api_key else "jarvis",
                                     "stt_auth": stt_error or "authenticated"})

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["POST", "GET"],
        allow_headers=["Content-Type"],
        max_age=600,
    )

    limiter = SqliteRateLimiter(
        settings.art_db_path,
        per_minute=settings.rate_per_minute,
        per_day=settings.rate_per_day,
        global_daily_cap=settings.global_daily_cap,
        clock=clock or time.time,
    )
    image_limiter = SqliteRateLimiter(
        settings.image_db_path,
        per_minute=settings.image_rate_per_minute,
        per_day=settings.image_rate_per_day,
        global_daily_cap=settings.image_global_daily_cap,
        clock=clock or time.time,
    )
    speech_limiters = {
        operation: SqliteRateLimiter(
            settings.speech_db_path,
            per_minute=settings.speech_rate_per_minute,
            per_day=settings.speech_rate_per_day,
            global_daily_cap=settings.speech_global_daily_cap,
            clock=clock or time.time,
            namespace=f"speech_{operation}",
        )
        for operation in ("synthesize", "transcribe")
    }
    motion_speech_limiter = SqliteRateLimiter(
        settings.speech_db_path,
        per_minute=settings.speech_rate_per_minute,
        per_day=settings.speech_rate_per_day,
        global_daily_cap=settings.speech_global_daily_cap,
        clock=clock or time.time,
        namespace="motion_speech",
    )

    def art_client(model: str) -> JarvisTextClient:
        return JarvisTextClient(
            api_key=settings.jarvis_api_key, base_url=settings.jarvis_base_url,
            model=model, timeout=settings.upstream_timeout_seconds,
            proxy=settings.jarvis_proxy_url, transport=transport,
        )

    art_primary = art_client(settings.jarvis_art_model)
    art_fallback = art_client(settings.jarvis_art_fallback_model) if settings.jarvis_art_fallback_model else None
    image_clients: list[ImageClient] = []
    if settings.jarvis_api_key:
        for model in (settings.jarvis_image_model, settings.jarvis_image_fallback_model):
            if model:
                client = JarvisImageClient(
                    api_key=settings.jarvis_api_key,
                    base_url=settings.jarvis_base_url,
                    model=model,
                    timeout=settings.image_timeout_seconds,
                    proxy=settings.jarvis_proxy_url,
                    transport=transport,
                )
                image_clients.append(client)
    image_generator = FallbackImageClient(image_clients)
    route_image_generator = image_generator
    speech_client = RoutedSpeechClient(settings, transport=transport)
    # Media Downloader: its own SQLite DB, download directory and background worker,
    # mounted as the /dl router on the same service.
    dl_settings = downloader_settings or DownloaderSettings.from_env()
    dl_store = DownloaderStore(dl_settings.db_path, clock=clock or time.time)
    dl_backends = downloader_backends or build_backends(dl_settings)
    dl_manager = DownloadManager(dl_store, dl_backends, dl_settings, clock=clock or time.time)
    app.include_router(
        create_downloader_router(
            dl_settings,
            dl_manager,
            dl_store,
            dl_backends,
            trust_forwarded_for=settings.trust_forwarded_for,
            thumbnail_transport=thumbnail_transport,
        )
    )
    app.state.downloader = dl_manager

    repo_root = Path(os.getenv("PORTFOLIO_CONTENT_ROOT", "").strip() or Path(__file__).resolve().parents[2])
    chat_store = ChatStore(settings.chat_db_path, [
        ("Resume EN", repo_root / "content/resume-en.md"),
        ("Resume FA", repo_root / "content/resume-fa.md"),
        ("Projects", repo_root / "src/content/projects.ts"),
        ("Skills", repo_root / "src/content/skills.ts"),
    ], clock=clock or time.time)
    app.include_router(create_chat_router(
        chat_store,
        chat_client or JarvisChatClient(
            settings.jarvis_api_key, settings.jarvis_base_url,
            settings.jarvis_chat_model, settings.jarvis_chat_fallback_model,
            proxy=settings.jarvis_proxy_url, transport=transport,
        ),
        ip_salt=settings.chat_ip_salt, per_ip=settings.chat_rate_per_day,
        global_cap=settings.chat_global_daily_cap,
        trust_forwarded_for=settings.trust_forwarded_for,
    ))
    app.state.chat_store = chat_store

    # Motion video: Opus 5.5 on Jarvis directs a
    # HyperFrames composition that a sandboxed headless Chrome renders to MP4. Its own SQLite
    # DB, output directory and worker.
    ms = motion_settings or MotionSettings.from_env()
    text_clients = motion_text_clients
    classifier_clients: list[TextClient] = []
    reviewer_clients: list[TextClient] = []
    html_clients = []
    if text_clients is None:
        text_clients, classifier_clients, reviewer_clients = build_text_clients(settings, ms, transport)
        html_clients = build_html_clients(settings, ms, transport)
    motion_director = (
        MotionDirector(*text_clients, classifier=classifier_clients, html_clients=html_clients, max_tokens=ms.director_max_tokens)
        if text_clients and (html_clients or motion_text_clients is not None)
        else None
    )
    motion_store = MotionStore(ms.db_path, clock=clock or time.time)
    # TTS and transcription share the configured speech route and existing quotas.
    # Jarvis exposes no dedicated music API; the existing local bed + voice path is used.
    soundtrack = None
    if ms.audio_enabled and settings.jarvis_api_key and motion_director is not None:
        studio = AudioStudio(speech_client, None)
        soundtrack = SoundtrackBuilder(
            studio, motion_director,
            MotionLinguist(motion_director.clients, reviewer=reviewer_clients), ms,
        )

    async def speech_quota(key: str, kind: str) -> None:
        for attempt in (1, 2):
            try:
                motion_speech_limiter.check_and_record(key)
                return
            except LimitExceeded as exc:
                if exc.scope == "minute" and attempt == 1:
                    # A video needs a few speech calls in a row: wait out the minute window once.
                    await asyncio.sleep(min(61, exc.retry_after + 1))
                    continue
                raise SpeechLimitReached(exc.scope) from exc

    footage_client = None
    if ms.footage == "on" and settings.jarvis_api_key:
        from .jarvis_footage import JarvisFootageClient
        footage_client = JarvisFootageClient(
            api_key=settings.jarvis_api_key, base_url=settings.jarvis_base_url,
            model=ms.footage_model, timeout=ms.footage_timeout_s, transport=transport,
            proxy=settings.jarvis_proxy_url,
        )
    motion_manager = MotionManager(
        motion_store, ms, motion_director, image_generator,
        motion_renderer or HyperframesRenderer(ms), soundtrack=soundtrack, speech_quota=speech_quota,
        footage_client=footage_client,
        clock=clock or time.time,
        balance=provider_balance_reader("", "", transport),
    )
    app.include_router(create_motion_router(
        ms, motion_store, motion_manager, trust_forwarded_for=settings.trust_forwarded_for,
    ))
    app.state.motion = motion_manager

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/art", response_model=ArtResponse)
    async def create_art(body: ArtRequest, request: Request):
        ip = client_ip(request, settings.trust_forwarded_for)
        try:
            limiter.check_and_record(ip)
        except LimitExceeded as exc:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(exc.retry_after)},
                content={"detail": "Too many requests. Please wait and try again."},
            )

        if len(body.prompt.strip()) > settings.max_prompt_chars:
            return JSONResponse(status_code=422, content={"detail": "Prompt is too long."})

        user_input = build_user_input(body.prompt.strip(), body.lang)
        try:
            text = await art_primary.generate(
                system=SYSTEM_PROMPT,
                user=user_input,
                max_tokens=MAX_TOKENS,
            )
            art = parse_art_params(text)
        except (UpstreamError, DirectorError):
            if art_fallback:
                try:
                    text = await art_fallback.generate(
                        system=SYSTEM_PROMPT,
                        user=user_input,
                        max_tokens=MAX_TOKENS,
                    )
                    art = parse_art_params(text)
                except (UpstreamError, DirectorError):
                    return _unavailable()
                except Exception:  # noqa: BLE001
                    log.exception("fallback art generation failure")
                    return _unavailable()
            else:
                return _unavailable()
        except Exception:  # noqa: BLE001 - never leak internals to the client
            log.exception("unexpected art generation failure")
            return _unavailable()

        return ArtResponse(mode="director", art=art)

    @app.post("/image")
    async def create_image(body: ImageRequest, request: Request):
        prompt = body.prompt.strip()
        if len(prompt) < 3 or len(prompt) > settings.max_prompt_chars:
            return JSONResponse(status_code=422, content={"detail": "Prompt length is invalid."})

        ip = client_ip(request, settings.trust_forwarded_for)
        try:
            image_limiter.check_and_record(ip)
        except LimitExceeded as exc:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(exc.retry_after)},
                content={"detail": "Too many image requests. Please wait and try again."},
            )

        try:
            image = await route_image_generator.generate(prompt)
        except ImageQuotaExhausted:
            return JSONResponse(status_code=503, headers={"Retry-After": "3600"},
                                content={"detail": IMAGE_QUOTA_EXHAUSTED, "code": "image_quota"})
        except UpstreamError:
            return JSONResponse(status_code=503, content={"detail": GENERIC_IMAGE_UNAVAILABLE})
        except Exception:  # noqa: BLE001 - never leak provider details
            log.exception("unexpected image generation failure")
            return JSONResponse(status_code=503, content={"detail": GENERIC_IMAGE_UNAVAILABLE})

        return Response(
            content=image,
            media_type=image_media_type(image) or "image/png",
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    async def speech_request(request: Request, operation_name: str, operation):
        configured = (speech_client.stt_configured if operation_name == "transcribe" else
                      bool(settings.jarvis_api_key) and not (settings.speech_provider == "arvan" and not settings.arvan_api_key))
        if not configured:
            return JSONResponse(status_code=503, content={"detail": "Speech service is not configured."})
        try:
            speech_limiters[operation_name].check_and_record(
                client_ip(request, settings.trust_forwarded_for)
            )
        except LimitExceeded as exc:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(exc.retry_after)},
                content={"detail": "Too many speech requests. Please wait and try again."},
            )
        try:
            return await operation()
        except NoSpeechError:
            return JSONResponse(status_code=422, content={"detail": "no_speech"})
        except UpstreamError:
            return JSONResponse(status_code=503, content={"detail": "Speech service is unavailable right now."})
        except Exception:  # noqa: BLE001
            log.exception("unexpected speech generation failure")
            return JSONResponse(status_code=503, content={"detail": "Speech service is unavailable right now."})

    @app.post("/speech/synthesize")
    async def synthesize_speech(body: SynthesizeRequest, request: Request):
        return await speech_request(request, "synthesize", lambda: speech_client.synthesize(body))

    @app.post("/speech/transcribe")
    async def transcribe_speech(body: TranscribeRequest, request: Request):
        return await speech_request(request, "transcribe", lambda: speech_client.transcribe(body))

    return app


def client_ip(request: Request, trust_forwarded_for: bool) -> str:
    """Return the client address. Behind Nginx, use the entry Nginx appended last."""
    if trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return request.client.host if request.client else "unknown"


def _unavailable() -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": GENERIC_UNAVAILABLE})
