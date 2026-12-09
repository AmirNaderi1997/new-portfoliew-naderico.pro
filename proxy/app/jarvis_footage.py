"""Jarvis native video API adapter; accepted submissions are never automatically repeated."""
import asyncio
import re
import os
import math
from uuid import uuid4
import httpx
from .motion_footage import ProviderFootageClient, FootageAbandoned, FootageTooExpensive, MAX_FOOTAGE_BYTES
from .upstream import UpstreamError

class JarvisFootageClient(ProviderFootageClient):
    provider = "jarvis"
    supports_image = False

    async def _quote(self, client, shot):
        # Provider credits and Jarvis tokens are different units. Require Jarvis's
        # authenticated fixed-price quote and a separate hard token ceiling.
        ceiling = int(os.getenv("JARVIS_FOOTAGE_MAX_TOKENS", "0"))
        if ceiling <= 0:
            raise FootageTooExpensive("Jarvis footage token ceiling is not configured")
        response = await client.get(self._base_url + "/models/" + self.model)
        self._status(response, expected=200)
        pricing = self._json(response).get("jarvis", {}).get("pricing", {})
        quotes = [q for m in pricing.get("meters", []) if m.get("operation") == "video" and m.get("status") == "bounded"
                  for q in m.get("quotes", []) if isinstance(q.get("durationSeconds"), (int, float))
                  and q["durationSeconds"] >= shot.seconds and isinstance(q.get("jarvisTokens"), (int, float))]
        if not pricing.get("available") or not quotes:
            raise FootageTooExpensive("Jarvis video has no bounded quote")
        quote = min(quotes, key=lambda q: q["durationSeconds"])
        if not 0 < math.ceil(quote["jarvisTokens"]) <= ceiling:
            raise FootageTooExpensive("Jarvis video quote exceeds the token ceiling")
        return quote

    async def film(self, shot, *, spec, image=None):
        if image is not None:
            raise UpstreamError("Jarvis keyframes are not enabled")
        accepted = False
        try:
            async with asyncio.timeout(self._timeout):
                async with httpx.AsyncClient(timeout=60, proxy=self._proxy or None,
                    transport=self._transport, trust_env=False, follow_redirects=False,
                    headers={"Authorization": f"Bearer {self._api_key}"}) as client:
                    quote = await self._quote(client, shot)
                    response = await client.post(self._base_url + "/videos", headers={"Idempotency-Key": str(uuid4())}, json={
                        "model": self.model, "prompt": shot.prompt + "\nCamera: " + shot.camera,
                        "seconds": str(quote["durationSeconds"]), "aspect_ratio": "1:1" if spec.key == "square" else "9:16"})
                    self._status(response, expected=200)
                    accepted = True
                    state = self._json(response)
                    job_id = state.get("id", "")
                    if not isinstance(job_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", job_id):
                        raise UpstreamError("Jarvis returned an invalid video id")
                    while state.get("status") in {"queued", "in_progress"}:
                        try: delay = max(1, min(15, float(response.headers.get("openai-poll-after-ms", "5000")) / 1000))
                        except ValueError: delay = 5
                        await asyncio.sleep(delay)
                        response = await client.get(self._base_url + "/videos/" + job_id)
                        self._status(response, expected=200);state = self._json(response)
                    if state.get("status") != "completed":
                        raise UpstreamError("Jarvis video generation failed")
                    async with client.stream("GET", self._base_url + "/videos/" + job_id + "/content") as response:
                        self._status(response, expected=200);content = bytearray()
                        async for chunk in response.aiter_bytes():
                            content.extend(chunk)
                            if len(content) > MAX_FOOTAGE_BYTES: raise UpstreamError("Footage exceeds download limit")
                    if len(content) < 12 or content[4:8] != b"ftyp": raise UpstreamError("Invalid footage MP4")
                    return bytes(content)
        except (TimeoutError, httpx.HTTPError, UpstreamError) as exc:
            if accepted: raise FootageAbandoned("Recover the accepted Jarvis video before trying again") from exc
            raise
