"""An optional, key-gated client for a gateway's /studio/audio music route."""
from __future__ import annotations

import base64
import binascii
import httpx

from .upstream import UpstreamError, _error_code
from .speech import OUTPUT_TYPES, MAX_AUDIO_BYTES, UpstreamHTTPError, _retry_after


class StudioMusicClient:
    def __init__(self, *, api_key: str, base_url: str,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.transport = transport

    async def compose(self, prompt: str, *, model: str) -> dict[str, str]:
        if not self.api_key:
            raise UpstreamError("music key missing")
        try:
            async with httpx.AsyncClient(timeout=400, transport=self.transport, trust_env=False) as client:
                response = await client.post(
                    f"{self.base_url}/studio/audio",
                    json={"model": model, "text": prompt, "format": "mp3"},
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
        except httpx.HTTPError as exc:
            raise UpstreamError("music upstream unreachable") from exc
        if response.status_code != 200:
            raise UpstreamHTTPError(response.status_code, _error_code(response), _retry_after(response))
        try:
            output = response.json()["output"]
            encoded = output["data"]
            if output["mediaType"] not in OUTPUT_TYPES or not isinstance(encoded, str) or len(encoded) > 40_000_000:
                raise ValueError("invalid music")
            audio = base64.b64decode(encoded, validate=True)
            if not audio or len(audio) > MAX_AUDIO_BYTES:
                raise ValueError("invalid music")
            return {"audioBase64": encoded, "mediaType": output["mediaType"]}
        except (ValueError, KeyError, TypeError, binascii.Error) as exc:
            raise UpstreamError("music upstream returned invalid audio") from exc
