"""All motion planning, classification, review and HTML requests use Jarvis."""
from __future__ import annotations
import httpx
from .config import Settings
from .jarvis import JarvisTextClient, TextClient
from .motion_config import MotionSettings

def build_text_clients(settings: Settings, ms: MotionSettings,
                       transport: httpx.AsyncBaseTransport | None = None,
                       ) -> tuple[list[TextClient], list[TextClient], list[TextClient]]:
    if not settings.jarvis_api_key or not settings.jarvis_base_url:
        return [], [], []
    def build(model):
        return JarvisTextClient(api_key=settings.jarvis_api_key, base_url=settings.jarvis_base_url,
                                model=model, timeout=ms.director_timeout_s, provider="jarvis",
                                proxy=settings.jarvis_proxy_url, transport=transport)
    planner = [build(model) for model in ms.director_models("jarvis")]
    classifier = [build(ms.classifier)] if ms.classifier else []
    reviewer = [build(ms.reviewer)] if ms.reviewer else []
    return planner, classifier + planner, reviewer + planner

def build_html_clients(settings: Settings, ms: MotionSettings,
                       transport: httpx.AsyncBaseTransport | None = None) -> list[TextClient]:
    if not settings.jarvis_api_key or not settings.jarvis_base_url:
        return []
    return [JarvisTextClient(api_key=settings.jarvis_api_key, base_url=settings.jarvis_base_url,
                            model="CLAUDE_OPUS_5_5", timeout=ms.director_timeout_s,
                            proxy=settings.jarvis_proxy_url, transport=transport)]
