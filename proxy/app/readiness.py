"""Cached provider authentication checks; never expose credentials or response bodies."""
import asyncio
import logging
import time

import httpx

log = logging.getLogger("art-proxy.readiness")
AI_PATHS = {"/art", "/image", "/chat", "/speech/synthesize", "/speech/transcribe"}


class ProviderReadiness:
    def __init__(self, api_key, base_url, *, transport=None, proxy="", clock=time.monotonic):
        self.key = api_key
        self.url = base_url.rstrip("/") + "/models"
        self.transport = transport
        self.proxy = proxy or None
        self.clock = clock
        self.expires = 0
        self.error = None
        self.lock = asyncio.Lock()

    async def check(self):
        async with self.lock:
            if self.clock() < self.expires:
                return self.error
            error = None
            if not self.key:
                error = "provider_not_configured"
            else:
                try:
                    async with httpx.AsyncClient(timeout=8, trust_env=False, transport=self.transport, proxy=self.proxy) as client:
                        response = await client.get(self.url, headers={"Authorization": f"Bearer {self.key}"})
                    if response.status_code in (401, 403):
                        error = "provider_authentication_failed"
                    elif response.status_code != 200:
                        error = "provider_unavailable"
                except httpx.HTTPError:
                    error = "provider_unavailable"
            if error != self.error:
                log.warning("provider readiness: %s", error or "ready")
            self.error = error
            self.expires = self.clock() + 60
            return error


class FallbackReadiness:
    """Report ready when at least one provider in a fallback chain is authenticated."""

    def __init__(self, *providers: ProviderReadiness):
        self.providers = providers

    async def check(self):
        first_error = "provider_not_configured"
        for provider in self.providers:
            error = await provider.check()
            if error is None:
                return None
            if first_error == "provider_not_configured":
                first_error = error
        return first_error
