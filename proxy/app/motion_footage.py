"""Bounded provider video jobs and local, silent footage assembly."""
from __future__ import annotations

import asyncio
import logging
import math
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
from uuid import UUID

import httpx

from .jarvis import NoCreditsError
from .motion_credits import CreditLimitReached, check_budget, current_budget
from .motion_models import FPS, FormatSpec, Shot
from .motion_render import RenderError, run_process
from .motion_audio import tool_env
from .upstream import UpstreamError

log = logging.getLogger("art-proxy.motion")
MAX_FOOTAGE_BYTES = 60 * 1024 * 1024


class FootageTooExpensive(UpstreamError):
    """Refused before submission because this shot cannot fit the job's allowance."""


class FootageAbandoned(UpstreamError):
    """An accepted job could not be recovered; do not pay for another model."""


@dataclass
class FootageTrace:
    job_id: str
    executions: list[dict] = field(default_factory=list)


footage_trace: ContextVar[FootageTrace | None] = ContextVar("motion_footage_trace", default=None)


class FootageClient(Protocol):
    async def film(self, shot: Shot, *, spec: FormatSpec, image: bytes | None) -> bytes: ...


class ProviderFootageClient:
    """Submit once accepted; poll and download only through the configured provider base."""

    provider = "upstream"
    # The v1 probe established text-to-video only; keyframes stay disconnected by default.
    supports_image = False

    def __init__(self, *, api_key: str, base_url: str, model: str, timeout: float = 420,
                 proxy: str = "", transport: httpx.AsyncBaseTransport | None = None,
                 resolution: str = "480p", credits_per_second: int = 85,
                 max_credits: int = 650) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self.model = model
        self._timeout = timeout
        self._proxy = proxy
        self._transport = transport
        self._resolution = resolution
        self._credits_per_second = credits_per_second
        self._max_credits = max_credits

    async def _price_check(self, shot: Shot) -> None:
        try:
            await check_budget("footage")
        except CreditLimitReached as exc:
            raise FootageTooExpensive("footage allowance exhausted") from exc
        budget = current_budget()
        # Footage must not incur a large unmetered charge when the balance endpoint is down.
        if budget is not None and (not budget.active or not budget.last_balance_readable):
            raise FootageTooExpensive("footage requires a readable credit balance")
        limit = budget.limit if budget is not None else self._max_credits
        spent = budget.spent if budget is not None else 0
        if spent + math.ceil(self._credits_per_second * shot.seconds) > limit:
            raise FootageTooExpensive("footage estimate exceeds remaining allowance")

    async def film(self, shot: Shot, *, spec: FormatSpec, image: bytes | None = None) -> bytes:
        if not self._api_key:
            raise UpstreamError("footage provider is not configured")
        if image is not None:
            raise UpstreamError("footage keyframes are not supported by this model")
        if self._resolution != "480p":
            raise UpstreamError("footage resolution is not supported")
        payload = {
            "model": self.model,
            "prompt": f"{shot.prompt}\nCamera: {shot.camera}. No text, captions, logos or real or famous people.",
            "duration": shot.seconds,
            "aspectRatio": "1:1" if spec.key == "square" else "9:16",
            "resolution": self._resolution, "generateAudio": False, "preset": "balanced",
        }
        job_accepted = False
        provider_failed = False
        upstream_id = "unknown"
        try:
            async with asyncio.timeout(self._timeout):
                async with httpx.AsyncClient(
                    timeout=min(60.0, self._timeout), proxy=self._proxy or None, transport=self._transport,
                    trust_env=False, follow_redirects=False,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                ) as client:
                    response = await self._submit(client, shot, payload)
                    job_accepted = True
                    accepted = self._json(response)
                    try:
                        upstream_id = str(UUID(str(accepted.get("id"))))
                    except ValueError:
                        pass
                    identifiers = {key: accepted.get(key) for key in ("id", "providerJobId")}
                    if not all(isinstance(v, str) and v for v in identifiers.values()):
                        raise UpstreamError("footage submission returned no identifiers")
                    trace = footage_trace.get()
                    execution = {"model": self.model, "status": "accepted", "costUsd": None}
                    if trace is not None:
                        trace.executions.append(execution)
                    self._cost(accepted, execution)
                    # There is intentionally no route from here back to _submit.
                    delay = 2.0
                    poll_errors = 0
                    while True:
                        await asyncio.sleep(delay)
                        try:
                            response = await client.post(self._base_url + "/studio/video/status", json=identifiers)
                        except (httpx.TimeoutException, httpx.NetworkError):
                            poll_errors += 1
                            if poll_errors > 3:
                                raise UpstreamError("footage status polling failed") from None
                            delay = min(10.0, delay * 1.5)
                            continue
                        if response.status_code == 429 or response.status_code >= 500:
                            poll_errors += 1
                            if poll_errors > 3:
                                raise UpstreamError("footage status polling failed")
                            delay = min(10.0, delay * 1.5)
                            continue
                        self._status(response, expected=200)
                        state = self._json(response)
                        poll_errors = 0
                        self._cost(state, execution)
                        status = state.get("status")
                        if status == "completed":
                            execution["status"] = "completed"
                            break
                        if status == "failed":
                            provider_failed = True
                            execution["status"] = "failed"
                            # Some failures arrive as a settled JSON job rather than HTTP 402.
                            if str(state.get("errorCode", "")).lower() in {"402", "insufficient_credits", "no_credits"}:
                                raise NoCreditsError(self.provider)
                            raise UpstreamError("footage generation failed")
                        if status not in ("pending", "processing"):
                            raise UpstreamError("footage provider returned an unknown status")
                        delay = min(10.0, delay * 1.5)
                    # contentUrl is untrusted and was 401 in the probe. Never follow it or a redirect.
                    return await self._download(client, identifiers)
        except NoCreditsError:
            raise
        except (UpstreamError, TimeoutError, httpx.HTTPError) as exc:
            if job_accepted and not provider_failed:
                trace = footage_trace.get()
                log.warning("motion %s footage abandoned model=%s upstream_id=%s",
                            trace.job_id if trace else "unknown", self.model, upstream_id)
                message = str(exc) if isinstance(exc, UpstreamError) else "footage provider timed out or was unreachable"
                raise FootageAbandoned(message) from exc
            if isinstance(exc, UpstreamError):
                raise
            raise UpstreamError("footage provider timed out or was unreachable") from exc

    async def _download(self, client: httpx.AsyncClient, identifiers: dict) -> bytes:
        delay = 2.0
        for attempt in range(3):
            try:
                async with client.stream("POST", self._base_url + "/studio/video/content", json=identifiers) as content:
                    if content.status_code == 429 or content.status_code >= 500:
                        if attempt == 2:
                            raise UpstreamError("footage content download failed")
                    else:
                        self._status(content, expected=200)
                        chunks = bytearray()
                        async for chunk in content.aiter_bytes():
                            chunks.extend(chunk)
                            if len(chunks) > MAX_FOOTAGE_BYTES:
                                raise UpstreamError("footage exceeds download limit")
                        if len(chunks) < 12 or chunks[4:8] != b"ftyp":
                            raise UpstreamError("footage provider returned invalid MP4")
                        return bytes(chunks)
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt == 2:
                    raise
            await asyncio.sleep(delay)
            delay = min(10.0, delay * 1.5)
        raise UpstreamError("footage content download failed")  # pragma: no cover

    async def _submit(self, client: httpx.AsyncClient, shot: Shot, payload: dict) -> httpx.Response:
        for attempt in range(2):
            await self._price_check(shot)
            try:
                response = await client.post(self._base_url + "/studio/video", json=payload)
            # Only connection failures prove no paid job reached the provider.
            except (httpx.ConnectError, httpx.ConnectTimeout):
                if attempt:
                    raise
                await asyncio.sleep(2)
                continue
            self._status(response, expected=202)
            return response
        raise UpstreamError("footage submission failed")  # pragma: no cover

    def _status(self, response: httpx.Response, *, expected: int) -> None:
        if response.status_code == 402:
            raise NoCreditsError(self.provider)
        if response.status_code != expected:
            # No bodies, request headers, prompts or signed URLs in logs/errors.
            log.warning("motion footage model=%s HTTP %d", self.model, response.status_code)
            raise UpstreamError("footage provider request failed")

    @staticmethod
    def _json(response: httpx.Response) -> dict:
        try:
            value = response.json()
            if not isinstance(value, dict):
                raise ValueError
            return value
        except (ValueError, TypeError) as exc:
            raise UpstreamError("footage provider returned invalid JSON") from exc

    @staticmethod
    def _cost(state: dict, execution: dict) -> None:
        raw = state.get("execution")
        value = raw.get("costUsd") if isinstance(raw, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0:
            execution["costUsd"] = value
            trace = footage_trace.get()
            log.info("motion %s footage model=%s execution.costUsd=%s",
                     trace.job_id if trace else "unknown", execution["model"], value)


class FallbackFootageClient:
    """Try the next model on failure, skipping every model on a depleted provider."""

    def __init__(self, clients: list[FootageClient]) -> None:
        self.clients = clients

    @property
    def supports_image(self) -> bool:
        return bool(self.clients and getattr(self.clients[0], "supports_image", False))

    async def film(self, shot: Shot, *, spec: FormatSpec, image: bytes | None = None) -> bytes:
        depleted: set[str] = set()
        last: UpstreamError = UpstreamError("no footage provider is configured")
        for client in self.clients:
            if getattr(client, "provider", "") in depleted:
                continue
            try:
                return await client.film(shot, spec=spec,
                                         image=image if getattr(client, "supports_image", False) else None)
            except (FootageTooExpensive, FootageAbandoned):
                raise
            except NoCreditsError as exc:
                depleted.add(exc.provider)
                last = exc
            except UpstreamError as exc:
                last = exc
        raise last


async def join_shots(paths: list[Path], spec: FormatSpec, duration: float, workdir: Path) -> Path:
    """Scale/crop silent shots to 30 fps, concatenate, then pad/trim to the exact duration."""
    if not paths or duration <= 0:
        raise UpstreamError("no footage to assemble")
    workdir.mkdir(parents=True, exist_ok=True)
    output = workdir / "footage.mp4"
    inputs = [arg for path in paths for arg in ("-i", str(path))]
    filters = [
        f"[{i}:v:0]scale={spec.width}:{spec.height}:force_original_aspect_ratio=increase,"
        f"crop={spec.width}:{spec.height},setsar=1,fps={FPS},format=yuv420p,setpts=PTS-STARTPTS[v{i}]"
        for i in range(len(paths))
    ]
    joined = "".join(f"[v{i}]" for i in range(len(paths)))
    filters.append(f"{joined}concat=n={len(paths)}:v=1:a=0,tpad=stop_mode=clone:stop_duration={duration},"
                   f"trim=duration={duration},setpts=PTS-STARTPTS[out]")
    try:
        code, _ = await run_process(
            ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filters),
             "-map", "[out]", "-an", "-t", str(duration), "-c:v", "libx264", "-preset", "fast",
             "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", str(output)],
            cwd=workdir, env=tool_env(workdir), timeout=180,
        )
    except (RenderError, OSError) as exc:
        raise UpstreamError("footage assembly failed") from exc
    if code or not output.exists():
        raise UpstreamError("footage assembly failed")
    return output


async def hold_shot(path: Path, seconds: int, workdir: Path, index: int, *, first: bool = False) -> Path:
    """A failed future slot holds the previous final frame (or the next first frame)."""
    output = workdir / f"held-{index}.mp4"
    seek = [] if first else ["-sseof", "-0.1"]
    filters = ("" if first else "reverse,") + f"trim=end_frame=1,tpad=stop_mode=clone:stop_duration={seconds},fps={FPS}"
    code, _ = await run_process(
        ["ffmpeg", "-y", "-v", "error", *seek, "-i", str(path), "-vf", filters,
         "-an", "-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(output)],
        cwd=workdir, env=tool_env(workdir), timeout=60,
    )
    if code or not output.exists():
        raise UpstreamError("footage hold failed")
    return output
