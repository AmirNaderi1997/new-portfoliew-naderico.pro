"""Sarovi backgrounds for motion graphics; keys never reach the browser."""
from __future__ import annotations
import base64
import binascii
import logging
import httpx
from .upstream import UpstreamError, _error_code
log = logging.getLogger("art-proxy.sarovi")


class SaroviImageClient:
    """Generate one PNG from the user's prompt using Sarovi Studio Image."""

    MAX_IMAGE_BYTES = 12 * 1024 * 1024

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._transport = transport

    async def generate(self, prompt: str, *, size: str = "1536x1024") -> bytes:
        if not self._api_key:
            raise UpstreamError("SAROVI_API_KEY is not configured")
        payload = {
            "model": self._model,
            "prompt": prompt,
            "aspectRatio": "9:16" if size == "1024x1536" else "16:9",
            "count": 1,
            "quality": "medium",
            "outputFormat": "png",
            "transparent": False,
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport, trust_env=False) as client:
                response = await client.post(
                    f"{self._base_url}/studio/image",
                    json=payload,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
        except httpx.HTTPError as exc:
            log.warning("sarovi image unreachable: %s", type(exc).__name__)
            raise UpstreamError("image upstream unreachable") from exc

        if response.status_code != 200:
            log.warning("sarovi image returned HTTP %s (%s)", response.status_code, _error_code(response))
            raise UpstreamError(f"image upstream HTTP {response.status_code}")

        try:
            result = response.json()
            outputs = result["outputs"]
            output = outputs[0]
            if output["mediaType"] != "image/png":
                raise ValueError("unexpected image format")
            encoded = output["data"]
            if not isinstance(encoded, str) or len(encoded) > self.MAX_IMAGE_BYTES * 4 // 3 + 4:
                raise ValueError("image data missing or too large")
            image = base64.b64decode(encoded, validate=True)
            if not image.startswith(b"\x89PNG\r\n\x1a\n") or len(image) > self.MAX_IMAGE_BYTES:
                raise ValueError("invalid PNG image")
            return image
        except (ValueError, TypeError, KeyError, IndexError, binascii.Error) as exc:
            raise UpstreamError("image upstream returned invalid data") from exc
