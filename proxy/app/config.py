"""Runtime configuration, read once from environment variables.

The Jarvis key is only ever read here, on the server. It is never returned to a
client, logged, or compiled into the static site.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_ORIGINS = (
    "https://naderico.pro",
    "https://www.naderico.pro",
    "https://amirnaderi1997.github.io",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


def _secret(name: str) -> str:
    """Read NAME, or the file named by NAME_FILE (a read-only secret mount)."""
    value = os.getenv(name, "").strip()
    path = os.getenv(name + "_FILE", "").strip()
    if not value and path:
        try:
            with open(path, encoding="utf-8") as handle:
                value = handle.read().strip()
        except OSError:
            value = ""
    # Arvan's panel shows keys as "apikey <uuid>"; the gateway accepts the bare uuid as a Bearer token.
    if value.lower().startswith("apikey "):
        value = value[7:].strip()
    return value


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # Jarvis powers AI and voice synthesis. Arvan powers speech-to-text (its gateway
    # exposes no text-to-speech endpoint); Jarvis STT stays as the last fallback.
    speech_provider: str = "jarvis"
    stt_provider: str = "arvan"
    arvan_api_key: str = ""
    arvan_base_url: str = "https://api.arvancloudai.ir/v1"
    arvan_stt_model: str = "Whisper-1"
    arvan_stt_fallback_model: str = "GPT-4o-Transcribe"
    arvan_tts_model: str = ""
    arvan_voice_map: dict[str, str] = field(default_factory=dict)
    # AvalAI (OpenAI-compatible, Anthropic model ids) answers the motion text roles first
    # when its key is set; Jarvis stays behind it. See motion_text.py.
    avalai_api_key: str = ""
    avalai_base_url: str = "https://api.avalai.ir/v1"
    # Persian voice synthesis can run on AvalAI's Gemini TTS, whose prebuilt voice names
    # are the site's own, so Persian keeps distinct voices instead of collapsing onto two.
    # English stays on Jarvis/ElevenLabs. PERSIAN_SPEECH_PROVIDER picks the Persian route.
    persian_speech_provider: str = "jarvis"
    # Flash tiers are what ordinary AvalAI accounts reach; gemini-2.5-pro-tts and
    # gemini-3.1-flash-tts-preview answer 403 "account tier may not include this model".
    avalai_tts_model: str = "gemini-3.8-flash-tts"
    # Style/accent steering is only sent when the gateway is known to forward it.
    avalai_tts_send_instructions: bool = False
    # Gemini serves these names natively; override with AVALAI_VOICE_<NAME>.
    avalai_voice_map: dict[str, str] = field(default_factory=lambda: {
        "Sulafat": "Sulafat",
        "Vindemiatrix": "Vindemiatrix",
        "Charon": "Charon",
        "Orus": "Orus",
    })
    jarvis_art_model: str = "GPT_6_LUNA"
    jarvis_art_fallback_model: str = "GEMINI_3_8_FLASH"
    upstream_timeout_seconds: float = 45.0
    image_provider: str = "jarvis"
    image_timeout_seconds: float = 180.0
    # Every other AI feature uses Jarvis.
    jarvis_api_key: str = ""
    jarvis_base_url: str = "https://api.jarvis.you/v1"
    jarvis_image_model: str = "GPT_IMAGE_2_5_SUNBURST"
    jarvis_image_fallback_model: str = "GPT_IMAGE_2_5_FLARE"
    jarvis_proxy_url: str = ""
    allowed_origins: tuple[str, ...] = DEFAULT_ORIGINS
    max_prompt_chars: int = 300
    rate_per_minute: int = 5
    rate_per_day: int = 30
    global_daily_cap: int = 300
    # The art proxy's own SQLite file. It holds only rate-limit counters.
    art_db_path: str = "data/art_proxy.sqlite3"
    image_db_path: str = "data/image_proxy.sqlite3"
    image_rate_per_minute: int = 2
    image_rate_per_day: int = 10
    image_global_daily_cap: int = 50
    speech_db_path: str = "data/speech_proxy.sqlite3"
    speech_rate_per_minute: int = 3
    speech_rate_per_day: int = 30
    speech_global_daily_cap: int = 100
    chat_db_path: str = "data/chat.sqlite3"
    chat_rate_per_day: int = 50
    chat_global_daily_cap: int = 1500
    chat_ip_salt: str = "portfolew-chat-dev-salt"
    jarvis_chat_model: str = "GPT_6_LUNA"
    jarvis_chat_fallback_model: str = "GEMINI_3_8_FLASH"
    jarvis_tts_model: str = "TTS_ELEVEN_V3"
    jarvis_persian_tts_model: str = "TTS_AVEVOICE"
    jarvis_stt_model: str = "STT_AVEVOICE"
    jarvis_tts_instructions: str = ""
    # Existing UI voice names map to provider voices; override with JARVIS_VOICE_<NAME>.
    jarvis_voice_map: dict[str, str] = field(default_factory=lambda: {
        "Sulafat": "Aanya",
        "Vindemiatrix": "Aanya",
        "Charon": "Aarav",
        "Orus": "Aarav",
        "Achernar": "elevenlabs_EXAVITQu4vr4xnSDxMaL",
        "Rasalgethi": "elevenlabs_pNInz6obpgDQGcFmaJgB",
    })
    # Behind Nginx the client address arrives in X-Forwarded-For. Only trust it when
    # the proxy is actually reached through the reverse proxy.
    trust_forwarded_for: bool = False
    extra: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "Settings":
        origins = os.getenv("ART_ALLOWED_ORIGINS", "").strip()
        return cls(
            speech_provider=os.getenv("SPEECH_PROVIDER", "jarvis").strip().lower(),
            stt_provider=os.getenv("STT_PROVIDER", "arvan").strip().lower(),
            arvan_api_key=_secret("ARVAN_API_KEY"),
            arvan_base_url=os.getenv("ARVAN_BASE_URL", "").strip().rstrip("/")
            or "https://api.arvancloudai.ir/v1",
            arvan_stt_model=os.getenv("ARVAN_STT_MODEL", "").strip() or "Whisper-1",
            arvan_stt_fallback_model=os.getenv("ARVAN_STT_FALLBACK_MODEL", "GPT-4o-Transcribe").strip(),
            arvan_tts_model=os.getenv("ARVAN_TTS_MODEL", "").strip(),
            arvan_voice_map={name: os.getenv("ARVAN_VOICE_" + name.upper(), "").strip()
                             for name in ("Sulafat", "Vindemiatrix", "Charon", "Orus", "Achernar", "Rasalgethi")},
            avalai_api_key=_secret("AVALAI_API_KEY"),
            avalai_base_url=os.getenv("AVALAI_BASE_URL", "").strip().rstrip("/") or "https://api.avalai.ir/v1",
            persian_speech_provider=os.getenv("PERSIAN_SPEECH_PROVIDER", "jarvis").strip().lower(),
            avalai_tts_model=os.getenv("AVALAI_TTS_MODEL", "").strip() or "gemini-3.8-flash-tts",
            avalai_tts_send_instructions=os.getenv("AVALAI_TTS_SEND_INSTRUCTIONS", "").strip() in {"1", "true", "yes"},
            avalai_voice_map={name: os.getenv("AVALAI_VOICE_" + name.upper(), "").strip() or voice
                              for name, voice in cls().avalai_voice_map.items()},
            jarvis_art_model=os.getenv("JARVIS_ART_MODEL", "").strip() or "GPT_6_LUNA",
            jarvis_art_fallback_model=os.getenv("JARVIS_ART_FALLBACK_MODEL", "GEMINI_3_8_FLASH").strip(),
            upstream_timeout_seconds=float(os.getenv("ART_UPSTREAM_TIMEOUT", "45") or 45),
            # Retired IMAGE_PROVIDER values cannot re-enable another provider.
            image_provider="jarvis",
            image_timeout_seconds=float(os.getenv("IMAGE_UPSTREAM_TIMEOUT", "180") or 180),
            jarvis_api_key=os.getenv("JARVIS_API_KEY", "").strip(),
            jarvis_base_url=os.getenv("JARVIS_BASE_URL", "").strip().rstrip("/")
            or "https://api.jarvis.you/v1",
            jarvis_image_model=os.getenv("JARVIS_IMAGE_MODEL", "").strip()
            or "GPT_IMAGE_2_5_SUNBURST",
            jarvis_image_fallback_model=os.getenv("JARVIS_IMAGE_FALLBACK_MODEL", "").strip()
            or "GPT_IMAGE_2_5_FLARE",
            jarvis_proxy_url=os.getenv("JARVIS_PROXY_URL", "").strip(),
            allowed_origins=tuple(o.strip() for o in origins.split(",") if o.strip())
            or DEFAULT_ORIGINS,
            max_prompt_chars=_int("ART_MAX_PROMPT_CHARS", 300),
            rate_per_minute=_int("ART_RATE_PER_MINUTE", 5),
            rate_per_day=_int("ART_RATE_PER_DAY", 30),
            global_daily_cap=_int("ART_GLOBAL_DAILY_CAP", 300),
            art_db_path=os.getenv("ART_DB_PATH", "").strip() or "data/art_proxy.sqlite3",
            image_db_path=os.getenv("IMAGE_DB_PATH", "").strip() or "data/image_proxy.sqlite3",
            image_rate_per_minute=_int("IMAGE_RATE_PER_MINUTE", 2),
            image_rate_per_day=_int("IMAGE_RATE_PER_DAY", 10),
            image_global_daily_cap=_int("IMAGE_GLOBAL_DAILY_CAP", 50),
            speech_db_path=os.getenv("SPEECH_DB_PATH", "").strip() or "data/speech_proxy.sqlite3",
            speech_rate_per_minute=_int("SPEECH_RATE_PER_MINUTE", 3),
            speech_rate_per_day=_int("SPEECH_RATE_PER_DAY", 30),
            speech_global_daily_cap=_int("SPEECH_GLOBAL_DAILY_CAP", 100),
            chat_db_path=os.getenv("CHAT_DB_PATH", "").strip() or "data/chat.sqlite3",
            chat_rate_per_day=_int("CHAT_RATE_PER_DAY", 50),
            chat_global_daily_cap=_int("CHAT_GLOBAL_DAILY_CAP", 1500),
            chat_ip_salt=os.getenv("CHAT_IP_SALT", "").strip() or "portfolew-chat-dev-salt",
            jarvis_chat_model=os.getenv("JARVIS_CHAT_MODEL", "").strip() or "GPT_6_LUNA",
            jarvis_chat_fallback_model=os.getenv("JARVIS_CHAT_FALLBACK_MODEL", "GEMINI_3_8_FLASH").strip(),
            jarvis_tts_model=os.getenv("JARVIS_TTS_MODEL", "").strip() or "TTS_ELEVEN_V3",
            jarvis_persian_tts_model=os.getenv("JARVIS_PERSIAN_TTS_MODEL", "").strip() or "TTS_AVEVOICE",
            jarvis_stt_model=os.getenv("JARVIS_STT_MODEL", "").strip() or "STT_AVEVOICE",
            jarvis_tts_instructions=os.getenv("JARVIS_TTS_INSTRUCTIONS", "").strip(),
            jarvis_voice_map={name: os.getenv(f"JARVIS_VOICE_{name.upper()}", "").strip() or voice
                              for name, voice in cls().jarvis_voice_map.items()},
            trust_forwarded_for=_bool("ART_TRUST_FORWARDED_FOR", False),
        )
