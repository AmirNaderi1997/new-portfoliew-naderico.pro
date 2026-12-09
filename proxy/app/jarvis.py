"""Image generation through Jarvis's OpenAI-compatible /images/generations endpoint.

Failures collapse into UpstreamError, exactly like the other gateway clients, so callers and
clients never see the upstream status, body, or which provider answered.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import logging
import time
from collections import deque
from typing import Protocol

import httpx

from .upstream import UpstreamError, _error_code

log = logging.getLogger("art-proxy.jarvis")

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def image_media_type(data: bytes) -> str | None:
    """The media type of PNG, JPEG or WebP bytes, from their signature; None otherwise."""
    if data.startswith(PNG_SIGNATURE):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class ImageQuotaExhausted(UpstreamError):
    """The provider answered 402: this key has no image budget left right now."""


class ImageClient(Protocol):
    async def generate(self, prompt: str, *, size: str = "1536x1024") -> bytes: ...


class JarvisImageClient:
    """Generate one 3:2 PNG with an OpenAI-style image model (GPT Image 2.5 by default)."""

    MAX_IMAGE_BYTES = 12 * 1024 * 1024

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float,
        proxy: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        # Optional egress proxy (e.g. the private xray SOCKS endpoint) when the VPS
        # cannot reach Jarvis directly.
        self._proxy = proxy or None
        self._transport = transport

    async def generate(self, prompt: str, *, size: str = "1536x1024") -> bytes:
        if not self._api_key or not self._base_url:
            raise UpstreamError("JARVIS_API_KEY is not configured")
        payload = {
            "model": self._model,
            "prompt": prompt,
            "n": 1,
            "size": size,
            "quality": "medium",
            "output_format": "png",
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport, proxy=self._proxy, trust_env=False
            ) as client:
                response = await client.post(
                    f"{self._base_url}/images/generations",
                    json=payload,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
        except httpx.HTTPError as exc:
            log.warning("jarvis image unreachable: %s", type(exc).__name__)
            raise UpstreamError("image upstream unreachable") from exc

        if response.status_code != 200:
            code = _error_code(response)
            log.warning("jarvis image model=%s returned HTTP %s (%s)", self._model, response.status_code, code)
            if response.status_code == 402:
                raise ImageQuotaExhausted(f"image upstream {self._model} has no budget")
            raise UpstreamError(f"image upstream HTTP {response.status_code}")

        try:
            encoded = response.json()["data"][0]["b64_json"]
            if not isinstance(encoded, str) or len(encoded) > self.MAX_IMAGE_BYTES * 4 // 3 + 4:
                raise ValueError("image data missing or too large")
            image = base64.b64decode(encoded, validate=True)
            # Models may ignore output_format (GPT Image 2.5 now answers JPEG): accept any
            # real raster image the browser can show, and reject everything else.
            if image_media_type(image) is None or len(image) > self.MAX_IMAGE_BYTES:
                raise ValueError("not a PNG, JPEG or WebP image")
            return image
        except (ValueError, TypeError, KeyError, IndexError, binascii.Error) as exc:
            log.warning("jarvis image model=%s returned unusable data: %s", self._model, exc)
            raise UpstreamError("image upstream returned invalid data") from exc


class FallbackImageClient:
    """Try each configured image client in order and return the first valid image."""

    def __init__(self, clients: list[ImageClient]) -> None:
        self._clients = clients

    async def generate(self, prompt: str, *, size: str = "1536x1024") -> bytes:
        errors: list[UpstreamError] = []
        for client in self._clients:
            try:
                return await client.generate(prompt) if size == "1536x1024" else await client.generate(prompt, size=size)
            except UpstreamError as exc:
                errors.append(exc)
        if not errors:
            raise UpstreamError("no image provider is configured")
        # Only call it a budget problem when every model refused for budget.
        if all(isinstance(exc, ImageQuotaExhausted) for exc in errors):
            raise errors[-1]
        raise next(exc for exc in errors if not isinstance(exc, ImageQuotaExhausted))


class NoCreditsError(UpstreamError):
    """A text provider answered HTTP 402: that key is out of credits or its binding is spent.

    Its other models share the same key, so they would refuse too: the caller skips them and
    asks the next provider instead.
    """

    def __init__(self, provider: str) -> None:
        super().__init__(f"text upstream {provider} has no credits")
        self.provider = provider


class TextClient(Protocol):
    async def generate(self, *, system: str, user: str, max_tokens: int) -> str: ...


class JarvisTextClient:
    """One chat completion from a Claude model over the OpenAI-compatible /chat/completions.

    Jarvis and AvalAI both speak it, under their own model ids (CLAUDE_OPUS_5_5 on Jarvis,
    claude-opus-5-5 on AvalAI), so `provider` only says whose key is being spent:
    it names the provider to skip when that key answers HTTP 402.
    """

    MAX_TEXT_CHARS = 400_000

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float,
        proxy: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
        provider: str = "jarvis",
        reasoning_effort: str = "",
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._proxy = proxy or None
        self._transport = transport
        self.provider = provider
        # "none" switches a thinking model off where the provider bills reasoning tokens.
        self._reasoning_effort = reasoning_effort
        # Bounded, content-free diagnostics for Jarvis-only planning checks.
        self.observations: deque[dict[str, object]] = deque(maxlen=20)

    @property
    def model(self) -> str:
        return self._model

    async def generate(self, *, system: str, user: str, max_tokens: int) -> str:
        if not self._api_key or not self._base_url:
            raise UpstreamError(f"{self.provider} text is not configured")
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
        }
        if self._reasoning_effort:
            payload["reasoning_effort"] = self._reasoning_effort
        # Jarvis occasionally returns a gateway 502 or drops the connection while its
        # model route is available on the next request. Keep this to one short retry;
        # the director still falls through to the next model if that retry fails.
        retryable_status = {502, 503, 504} if self.provider == "jarvis" else set()
        for attempt in range(2 if self.provider == "jarvis" else 1):
            started = time.monotonic()
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout, transport=self._transport, proxy=self._proxy, trust_env=False
                ) as client:
                    response = await client.post(
                        f"{self._base_url}/chat/completions",
                        json=payload,
                        headers={"Authorization": f"Bearer {self._api_key}"},
                    )
            except (httpx.ConnectError, httpx.RemoteProtocolError) as exc:
                self.observations.append({"model": self._model, "status": None,
                                          "elapsed_s": round(time.monotonic() - started, 2),
                                          "error": type(exc).__name__})
                if attempt == 0 and self.provider == "jarvis":
                    log.warning("jarvis text connection failed (%s); retrying once", type(exc).__name__)
                    await asyncio.sleep(0.75)
                    continue
                log.warning("jarvis text unreachable: %s", type(exc).__name__)
                raise UpstreamError("text upstream unreachable") from exc
            except httpx.HTTPError as exc:
                self.observations.append({"model": self._model, "status": None,
                                          "elapsed_s": round(time.monotonic() - started, 2),
                                          "error": type(exc).__name__})
                log.warning("jarvis text unreachable: %s", type(exc).__name__)
                raise UpstreamError("text upstream unreachable") from exc
            observation: dict[str, object] = {"model": self._model, "status": response.status_code,
                                               "elapsed_s": round(time.monotonic() - started, 2)}
            self.observations.append(observation)
            if response.status_code in retryable_status and attempt == 0:
                log.warning("jarvis text returned HTTP %s; retrying once", response.status_code)
                await asyncio.sleep(0.75)
                continue
            break

        if response.status_code != 200:
            observation["response_shape"] = "http_error"
            log.warning("%s text returned HTTP %s (%s)", self.provider, response.status_code, _error_code(response))
            if response.status_code == 402:
                raise NoCreditsError(self.provider)
            raise UpstreamError(f"text upstream HTTP {response.status_code}")

        try:
            data = response.json()
            choice = data["choices"][0]
            text = choice["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            observation["response_shape"] = "malformed"
            log.warning("%s/%s text response malformed (HTTP %s)", self.provider, self._model,
                        response.status_code)
            raise UpstreamError("text upstream returned invalid data") from exc
        observation.update({"finish_reason": str(choice.get("finish_reason", "missing"))[:40],
                            "response_shape": type(text).__name__,
                            "content_chars": len(text) if isinstance(text, str) else None})
        if isinstance(data.get("usage"), dict):
            observation["completion_tokens"] = data["usage"].get("completion_tokens")
        log.info("%s/%s text response HTTP %s finish=%s content_type=%s content_chars=%s",
                 self.provider, self._model, response.status_code,
                 observation["finish_reason"], observation["response_shape"], observation["content_chars"])
        if choice.get("finish_reason") == "length":
            log.warning("%s/%s text stopped at its output limit (%s completion tokens)",
                        self.provider, self._model, observation.get("completion_tokens"))
            raise UpstreamError("text upstream reached output limit")
        if not isinstance(text, str) or not text.strip() or len(text) > self.MAX_TEXT_CHARS:
            log.warning("%s/%s text answer was empty or too long (%s chars)",
                        self.provider, self._model, observation["content_chars"])
            raise UpstreamError("text upstream returned invalid data")
        return text

    async def generate_images(self, *, system: str, user: str, images: list[bytes], max_tokens: int) -> str | None:
        """OpenAI vision content parts. None means this Jarvis/model route declined images."""
        if not images or not (self.provider == "avalai" and "opus" in self._model or
                              self.provider == "jarvis" and self._model == "CLAUDE_OPUS_5_5"):
            return None
        parts = [{"type": "text", "text": user}]
        parts.extend({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," +
                      base64.b64encode(data).decode("ascii"), "detail": "low"}} for data in images)
        payload = {"model": self._model, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": parts},
        ], "max_tokens": max_tokens}
        if self._reasoning_effort:
            payload["reasoning_effort"] = self._reasoning_effort
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport,
                                         proxy=self._proxy, trust_env=False) as client:
                response = await client.post(f"{self._base_url}/chat/completions", json=payload,
                                             headers={"Authorization": f"Bearer {self._api_key}"})
        except httpx.HTTPError as exc:
            raise UpstreamError("image critique unreachable") from exc
        if response.status_code in {400, 415, 422}:
            log.info("%s image critique unavailable (HTTP %s)", self.provider, response.status_code)
            return None
        if response.status_code == 402:
            raise NoCreditsError(self.provider)
        if response.status_code != 200:
            raise UpstreamError(f"image critique HTTP {response.status_code}")
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            raise UpstreamError("image critique returned invalid data") from exc
        return content if isinstance(content, str) and content.strip() else None
