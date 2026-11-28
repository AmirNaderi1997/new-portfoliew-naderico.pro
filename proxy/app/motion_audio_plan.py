"""The soundtrack plan for one job: the AI's suggestion merged with the user's overrides.

The classifier (Opus 5.5) proposes an AudioPlan from the brief. Every field the user set
explicitly wins; "auto" fields take the AI's choice. The result records which side chose
each field, so the UI can show "detected" versus "your choice".
"""
from __future__ import annotations

import re

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .motion_categories import AudioLanguage, AudioMode, AudioPlan
from .speech import VOICES

SubtitleMode = Literal["none", "original", "translation", "both"]

# The best-ranked voice per language and gender (the audio visualizer's rank-1 voices).
DEFAULT_VOICES = {("fa", "female"): "Sulafat", ("fa", "male"): "Charon", ("en", "female"): "Achernar", ("en", "male"): "Rasalgethi"}
DEFAULT_TONES = {"female": "warm and friendly", "male": "confident and clear"}

_SPEECH_REQUEST = re.compile(
    r"\b(?:voice[ -]?over|narrat(?:e|ed|es|ion|or)|spoken voice|read aloud)\b|گویندگی|نریشن|روایت صوتی|صداگذاری",
    re.IGNORECASE,
)
_SILENT_REQUEST = re.compile(
    r"\b(?:silent|no (?:voice|voice[ -]?over|narration|audio|sound)|without (?:voice|voice[ -]?over|narration|audio|sound))\b"
    r"|بدون (?:صدا|گویندگی|نریشن)|بی[‌ ]?صدا",
    re.IGNORECASE,
)
_SUBTITLE_REQUEST = re.compile(r"\b(?:subtitles?|captions?)\b|زیرنویس", re.IGNORECASE)
_NO_SUBTITLE_REQUEST = re.compile(
    r"\b(?:no|without) (?:subtitles?|captions?)\b|بدون زیرنویس", re.IGNORECASE,
)


class AudioChoice(BaseModel):
    """What the request asked for. "auto" means: let the AI decide."""

    model_config = ConfigDict(extra="forbid")
    audio_mode: Literal["auto", "speech", "song", "none"] = "auto"
    voice: str = "auto"
    language: Literal["auto", "fa", "en"] = "auto"
    subtitles: Literal["auto", "none", "original", "translation", "both"] = "auto"

    @property
    def needs_plan(self) -> bool:
        return "auto" in (self.audio_mode, self.language, self.subtitles) or (
            self.voice == "auto" and self.audio_mode != "none"
        )


class ResolvedAudio(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: AudioMode = "none"
    language: AudioLanguage = "en"
    voice: str = ""
    voice_gender: Literal["female", "male"] = "female"
    tone: str = ""
    subtitles: SubtitleMode = "none"
    reason: str = ""
    # Which fields the user fixed; the rest came from the AI plan.
    user_set: list[str] = Field(default_factory=list)
    # Filled in while producing the audio.
    mode_used: AudioMode | Literal[""] = ""
    music_model: str = ""
    timing_method: str = ""
    note: str = ""

    @property
    def other_language(self) -> AudioLanguage:
        return "en" if self.language == "fa" else "fa"

    @property
    def burn_languages(self) -> list[str]:
        return {
            "none": [], "original": [self.language], "translation": [self.other_language],
            "both": [self.language, self.other_language],
        }[self.subtitles]


def apply_prompt_audio_intent(choice: AudioChoice, prompt: str) -> AudioChoice:
    """Promote explicit narration, silence, and caption intent into overrides.

    The classifier still chooses genuinely automatic soundtracks, but it cannot downgrade
    an explicit voice-over request to silence. Direct UI choices retain precedence because
    only fields that remain ``auto`` are filled here.
    """
    update: dict[str, str] = {}
    wants_speech = bool(_SPEECH_REQUEST.search(prompt)) and not _SILENT_REQUEST.search(prompt)
    if choice.audio_mode == "auto":
        if _SILENT_REQUEST.search(prompt):
            update["audio_mode"] = "none"
        elif wants_speech:
            update["audio_mode"] = "speech"
    if (choice.subtitles == "auto" and _SUBTITLE_REQUEST.search(prompt)
            and not _NO_SUBTITLE_REQUEST.search(prompt)):
        update["subtitles"] = "original"
    return choice.model_copy(update=update) if update else choice


def voice_matches(voice: str, language: str) -> bool:
    return voice == "auto" or language == "auto" or VOICES.get(voice, ("", ""))[0] == language


def resolve_audio(
    choice: AudioChoice, plan: AudioPlan | None, *, available: bool, visual: str = "motion", prompt: str = "",
) -> ResolvedAudio:
    plan = plan or AudioPlan()
    user_set = [name for name in ("audio_mode", "voice", "language", "subtitles") if getattr(choice, name) != "auto"]

    mode = plan.audio_mode if choice.audio_mode == "auto" else choice.audio_mode
    note = ""
    reason = plan.reason
    if visual == "footage" and choice.audio_mode == "auto":
        if _SILENT_REQUEST.search(prompt):
            mode = "none"
        elif mode == "none":
            # A visual-only brief still gets a soundtrack unless the visitor asked
            # for silence. The existing song gates retain their voice-over fallback.
            mode = "song"
            if available:
                reason = note = "footage_default_song"
    if mode != "none" and not available:
        mode, note = "none", "audio_unavailable"

    if choice.language != "auto":
        language = choice.language
    elif choice.voice != "auto":
        language = VOICES[choice.voice][0]
    else:
        language = plan.language
    gender = VOICES[choice.voice][1] if choice.voice != "auto" else plan.voice_gender
    voice = choice.voice if choice.voice != "auto" else DEFAULT_VOICES[(language, gender)]

    if mode == "none":
        subtitles: SubtitleMode = "none"
    elif choice.subtitles != "auto":
        subtitles = choice.subtitles
    else:
        wanted = set(plan.subtitle_languages)
        other = "en" if language == "fa" else "fa"
        subtitles = (
            "both" if wanted >= {language, other} else
            "original" if language in wanted else
            "translation" if other in wanted else
            "none"
        )

    return ResolvedAudio(
        mode=mode, language=language, voice=voice if mode != "none" else "", voice_gender=gender,
        tone=(plan.tone.strip() or DEFAULT_TONES[gender]), subtitles=subtitles,
        reason=reason, user_set=user_set, note=note,
    )
