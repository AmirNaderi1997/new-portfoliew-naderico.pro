"""Runtime configuration for motion video generation, read once from the environment.

The provider keys themselves live in config.Settings (AVALAI_API_KEY, JARVIS_API_KEY); only
the models, limits, paths and render knobs for the motion feature are read here.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from .motion_quality import SONG_CER_LIMIT

log = logging.getLogger("art-proxy.motion")

def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


def _float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    return float(raw) if raw else default


@dataclass(frozen=True)
class MotionSettings:
    db_path: str = "data/motion.sqlite3"
    output_dir: str = "data/motion"
    # Scratch space for per-job render projects. Deleted after every job.
    work_dir: str = "data/motion-work"
    ip_salt: str = "portfolew-motion-dev-salt"

    # Which gateway answers the motion text roles first: "avalai" (the default) or "jarvis".
    # The other one stays behind it as a fallback when its key is set; a provider without a
    # key is skipped. AvalAI takes Anthropic's own model ids.
    text_provider: str = "avalai"
    avalai_planner: str = "claude-opus-5-5"
    avalai_fallback: str = "claude-sonnet-5-5"
    avalai_classifier: str = "claude-haiku-5-5"
    avalai_reviewer: str = "claude-sonnet-5-5"
    director_model: str = "CLAUDE_OPUS_5_5"
    director_fallback_model: str = "CLAUDE_SONNET_5_5"
    classifier: str = "CLAUDE_6_5_HAIKU"
    reviewer: str = "CLAUDE_SONNET_5_5"
    director_timeout_s: float = 300.0
    director_max_tokens: int = 16000

    # What one video may spend at the provider before the job is failed. 0 turns the cap off.
    max_credits_per_video: int = 500

    footage: str = "off"
    footage_model: str = "SEEDANCE_2_0_FAST"
    footage_fallback_model: str = ""
    footage_resolution: str = "720p"
    footage_credits_per_second: int = 85
    footage_max_credits_per_video: int = 650
    footage_rate_per_day: int = 1
    footage_global_daily_cap: int = 3
    footage_max_seconds: int = 5
    footage_max_shots: int = 1
    footage_keyframe: str = "off"
    footage_timeout_s: float = 420.0
    footage_max_parallel: int = 1

    max_prompt_chars: int = 400
    rate_per_day: int = 3
    global_daily_cap: int = 30
    max_concurrent: int = 1
    max_queued: int = 5

    render_timeout_s: float = 180.0
    render_workers: int = 1
    file_ttl_s: int = 24 * 3600
    cleanup_interval_s: int = 600
    max_video_bytes: int = 30 * 1000 * 1000

    # How to launch the HyperFrames CLI and the real headless Chrome it drives. Docker
    # installs both at build time; on a dev machine the defaults use npx and auto-detect.
    hyperframes_cmd: str = "npx -y hyperframes@0.8.181"
    chrome_path: str = ""

    # Soundtrack (voice-over / song + subtitles). Uses the Jarvis key for TTS and transcription.
    audio_enabled: bool = True
    # "auto": use the sung TTS fallback when no music model is available; "none": always use the TTS-sung fallback;
    # or a model id such as google/lyria-3-clip-preview.
    music_model: str = "auto"
    song_max_cer: float = SONG_CER_LIMIT
    # The director's optional painted background (one image generation, ~100k Jarvis tokens).
    # "auto": paint it whenever the director asks; "off": always a flat colour; unset: off for
    # voice-over videos, auto otherwise.
    background_image: str = ""
    # A single optional four-frame Jarvis Opus review after the first successful lint.
    critique: str = "off"

    @property
    def text_providers(self) -> tuple[str, ...]:
        return (self.text_provider, "jarvis" if self.text_provider == "avalai" else "avalai")

    def director_models(self, provider: str) -> tuple[str, ...]:
        models = {
            "jarvis": (self.director_model, self.director_fallback_model),
            "avalai": (self.avalai_planner, self.avalai_fallback),
        }.get(provider, ())
        return tuple(dict.fromkeys(m for m in models if m))

    def reasoning_effort(self, provider: str) -> str:
        return ""

    def classifier_model(self, provider: str) -> str:
        return {"jarvis": self.classifier, "avalai": self.avalai_classifier}.get(provider, "")

    def reviewer_model(self, provider: str) -> str:
        return {"jarvis": self.reviewer, "avalai": self.avalai_reviewer}.get(provider, "")

    def wants_background_image(self, audio_mode: str) -> bool:
        if self.background_image in {"auto", "off"}:
            return self.background_image == "auto"
        return audio_mode != "speech"

    @classmethod
    def from_env(cls) -> "MotionSettings":
        output_dir = os.getenv("MOTION_DIR", "").strip() or "data/motion"
        return cls(
            db_path=os.getenv("MOTION_DB_PATH", "").strip() or "data/motion.sqlite3",
            output_dir=output_dir,
            work_dir=os.getenv("MOTION_WORK_DIR", "").strip()
            or str(Path(output_dir).with_name(Path(output_dir).name + "-work")),
            ip_salt=os.getenv("MOTION_IP_SALT", "").strip() or "portfolew-motion-dev-salt",
            text_provider="jarvis" if os.getenv("MOTION_TEXT_PROVIDER", "").strip().lower() == "jarvis" else "avalai",
            avalai_planner=os.getenv("AVALAI_MOTION_MODEL", "").strip() or "claude-opus-5-5",
            avalai_fallback=os.getenv("AVALAI_MOTION_FALLBACK_MODEL", "claude-sonnet-5-5").strip(),
            avalai_classifier=os.getenv("AVALAI_MOTION_CLASSIFIER_MODEL", "claude-haiku-5-5").strip(),
            avalai_reviewer=os.getenv("AVALAI_MOTION_REVIEWER_MODEL", "claude-sonnet-5-5").strip(),
            director_model=os.getenv("JARVIS_MOTION_MODEL", "").strip() or "CLAUDE_OPUS_5_5",
            director_fallback_model=os.getenv("JARVIS_MOTION_FALLBACK_MODEL", "").strip()
            or "CLAUDE_SONNET_5_5",
            classifier=os.getenv("JARVIS_MOTION_CLASSIFIER_MODEL", "CLAUDE_6_5_HAIKU").strip(),
            reviewer=os.getenv("JARVIS_MOTION_REVIEWER_MODEL", "CLAUDE_SONNET_5_5").strip(),
            director_timeout_s=_float("MOTION_DIRECTOR_TIMEOUT_S", 300.0),
            director_max_tokens=_int("MOTION_DIRECTOR_MAX_TOKENS", 16000),
            max_credits_per_video=_int("MOTION_MAX_CREDITS_PER_VIDEO", 500),
            footage="on" if os.getenv("MOTION_FOOTAGE", "off").strip().lower() == "on" else "off",
            footage_model=os.getenv("MOTION_FOOTAGE_MODEL", "").strip() or "SEEDANCE_2_0_FAST",
            footage_fallback_model=os.getenv("MOTION_FOOTAGE_FALLBACK_MODEL", "").strip(),
            footage_resolution=os.getenv("MOTION_FOOTAGE_RESOLUTION", "").strip() or "480p",
            footage_credits_per_second=max(1, _int("MOTION_FOOTAGE_CREDITS_PER_SECOND", 85)),
            footage_max_credits_per_video=max(1, _int("MOTION_FOOTAGE_MAX_CREDITS_PER_VIDEO", 650)),
            footage_rate_per_day=max(0, _int("MOTION_FOOTAGE_RATE_PER_DAY", 1)),
            footage_global_daily_cap=max(0, _int("MOTION_FOOTAGE_GLOBAL_DAILY_CAP", 3)),
            footage_max_seconds=max(4, min(8, _int("MOTION_FOOTAGE_MAX_SECONDS", 5))),
            footage_max_shots=max(1, min(3, _int("MOTION_FOOTAGE_MAX_SHOTS", 1))),
            footage_keyframe="on" if os.getenv("MOTION_FOOTAGE_KEYFRAME", "off").strip().lower() == "on" else "off",
            footage_timeout_s=max(1.0, _float("MOTION_FOOTAGE_TIMEOUT_S", 420.0)),
            footage_max_parallel=max(1, _int("MOTION_FOOTAGE_MAX_PARALLEL", 1)),
            max_prompt_chars=_int("MOTION_MAX_PROMPT_CHARS", 400),
            rate_per_day=_int("MOTION_RATE_PER_DAY", 3),
            global_daily_cap=_int("MOTION_GLOBAL_DAILY_CAP", 30),
            max_concurrent=max(1, _int("MOTION_MAX_CONCURRENT", 1)),
            max_queued=_int("MOTION_MAX_QUEUED", 5),
            render_timeout_s=_float("MOTION_RENDER_TIMEOUT_S", 180.0),
            render_workers=max(1, _int("MOTION_RENDER_WORKERS", 1)),
            file_ttl_s=_int("MOTION_FILE_TTL_S", 24 * 3600),
            cleanup_interval_s=_int("MOTION_CLEANUP_INTERVAL_S", 600),
            max_video_bytes=_int("MOTION_MAX_VIDEO_BYTES", 30 * 1000 * 1000),
            hyperframes_cmd=os.getenv("MOTION_HYPERFRAMES_CMD", "").strip()
            or "npx -y hyperframes@0.8.181",
            chrome_path=os.getenv("MOTION_CHROME_PATH", "").strip(),
            audio_enabled=os.getenv("MOTION_AUDIO_ENABLED", "").strip().lower() not in {"0", "false", "no", "off"},
            song_max_cer=_float("MOTION_SONG_MAX_CER", SONG_CER_LIMIT),
            music_model=os.getenv("MOTION_MUSIC_MODEL", "").strip() or "auto",
            background_image=os.getenv("MOTION_BACKGROUND_IMAGE", "").strip().lower(),
            critique="auto" if os.getenv("MOTION_CRITIQUE", "off").strip().lower() == "auto" else "off",
        )
