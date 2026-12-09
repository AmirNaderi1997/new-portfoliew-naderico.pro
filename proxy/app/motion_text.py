"""Motion planning, classification, review and HTML requests: AvalAI first, Jarvis behind it.

MOTION_TEXT_PROVIDER=jarvis swaps the order. A provider whose key is not set is skipped, so
a Jarvis-only server keeps working exactly as before.
"""
from __future__ import annotations
import httpx
from .config import Settings
from .jarvis import JarvisTextClient, TextClient
from .motion_config import MotionSettings

# The Opus id each gateway uses for the HTML writer.
HTML_MODELS = {"jarvis": "CLAUDE_OPUS_5_5", "avalai": "claude-opus-5-5"}


def _route(settings: Settings, provider: str) -> tuple[str, str, str]:
    """(key, base URL, outbound proxy) for one provider; an empty key means unconfigured."""
    if provider == "avalai":
        return settings.avalai_api_key, settings.avalai_base_url, ""
    return settings.jarvis_api_key, settings.jarvis_base_url, settings.jarvis_proxy_url


def _providers(settings: Settings, ms: MotionSettings) -> list[str]:
    return [p for p in ms.text_providers if all(_route(settings, p)[:2])]


def _client(settings: Settings, ms: MotionSettings, provider: str, model: str,
            transport: httpx.AsyncBaseTransport | None) -> JarvisTextClient:
    key, base, proxy = _route(settings, provider)
    return JarvisTextClient(api_key=key, base_url=base, model=model, timeout=ms.director_timeout_s,
                            provider=provider, proxy=proxy, transport=transport)


def build_text_clients(settings: Settings, ms: MotionSettings,
                       transport: httpx.AsyncBaseTransport | None = None,
                       ) -> tuple[list[TextClient], list[TextClient], list[TextClient]]:
    planner: list[TextClient] = []
    classifier: list[TextClient] = []
    reviewer: list[TextClient] = []
    for provider in _providers(settings, ms):
        planner += [_client(settings, ms, provider, m, transport) for m in ms.director_models(provider)]
        if ms.classifier_model(provider):
            classifier.append(_client(settings, ms, provider, ms.classifier_model(provider), transport))
        if ms.reviewer_model(provider):
            reviewer.append(_client(settings, ms, provider, ms.reviewer_model(provider), transport))
    if not planner:
        return [], [], []
    return planner, classifier + planner, reviewer + planner


def build_html_clients(settings: Settings, ms: MotionSettings,
                       transport: httpx.AsyncBaseTransport | None = None) -> list[TextClient]:
    return [_client(settings, ms, p, HTML_MODELS[p], transport) for p in _providers(settings, ms)]
