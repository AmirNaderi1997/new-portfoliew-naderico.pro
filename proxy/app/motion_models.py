"""Formats, request and the director's plan for motion videos.

MotionPlan is the single shape the renderer accepts. Anything the director model returns
must pass it (and the composition sanitizer) before a browser ever loads the HTML.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal

from .motion_audio_plan import ResolvedAudio
from .motion_categories import Category

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]

FPS = 30
MIN_DURATION_S = 3

# Fonts shipped with the renderer (proxy/app/motion_assets/fonts). Compositions may only
# name these, so the renderer never needs the network to resolve a typeface.
ALLOWED_FONTS = ("Inter", "Space Grotesk", "Bebas Neue", "Playfair Display", "Vazirmatn")
GENERIC_FONTS = ("sans-serif", "serif", "monospace", "system-ui", "cursive", "fantasy", "inherit", "initial")

STYLES = ("auto", "kinetic", "promo", "quote", "neon", "minimal")


@dataclass(frozen=True)
class FormatSpec:
    key: str
    label: str
    width: int
    height: int
    default_s: int
    max_s: int
    # Instagram overlays the app UI on these bands; keep every piece of text out of them.
    safe_top: int
    safe_bottom: int
    safe_side: int

    @property
    def ratio(self) -> str:
        return {"reel": "9:16", "story": "9:16", "post": "4:5", "square": "1:1"}[self.key]


FORMATS: dict[str, FormatSpec] = {
    "reel": FormatSpec("reel", "Instagram Reel", 1080, 1920, 10, 30, 250, 340, 64),
    "story": FormatSpec("story", "Instagram Story", 1080, 1920, 8, 15, 250, 340, 64),
    "post": FormatSpec("post", "Instagram feed post (4:5)", 1080, 1350, 8, 30, 90, 90, 80),
    "square": FormatSpec("square", "Instagram feed post (1:1)", 1080, 1080, 8, 30, 90, 90, 80),
}


class MotionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Upper bound only stops huge bodies; the configured limit is enforced in the router.
    prompt: str = Field(min_length=3, max_length=2000)
    lang: Literal["en", "fa"] = "en"
    format: Literal["reel", "story", "post", "square"] = "reel"
    visual: Literal["motion", "footage"] = "motion"
    duration: int | None = Field(default=None, ge=MIN_DURATION_S, le=60)
    category: Literal["auto", "product_promo", "educational", "quote", "event", "data", "brand", "typography", "general"] = "auto"
    style: Literal["auto", "kinetic", "promo", "quote", "neon", "minimal"] = "auto"
    # Soundtrack. Every field defaults to auto, so older clients get the AI's plan.
    audio_mode: Literal["auto", "speech", "song", "none"] = "auto"
    voice: Literal["auto", "Sulafat", "Vindemiatrix", "Charon", "Orus", "Achernar", "Rasalgethi"] = "auto"
    language: Literal["auto", "fa", "en"] = "auto"
    subtitles: Literal["auto", "none", "original", "translation", "both"] = "auto"


class NarrationLine(BaseModel):
    """One spoken (or sung) line, planned against the storyboard's scene timing."""

    model_config = ConfigDict(extra="ignore")

    text: str = Field(min_length=1, max_length=200)
    start: float = Field(ge=0, le=60)
    end: float = Field(gt=0, le=60)


class Narration(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lines: list[NarrationLine] = Field(min_length=1, max_length=16)

    @property
    def text(self) -> str:
        return " ".join(line.text.strip() for line in self.lines)


class Scene(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str = Field(min_length=0, max_length=240)
    start: float = Field(ge=0, le=60)
    duration: float = Field(gt=0, le=60)
    transition: str = Field(default="cut", max_length=60)
    archetype: str = Field(min_length=3, max_length=40)
    # A bounded visual action gives the local composer a different causal beat for
    # each scene. Older storyboards remain valid and use the deterministic cycle.
    visual_action: Literal["auto", "reveal", "travel", "gather", "shift", "resolve"] = "auto"
    visual_symbol: Literal[
        "none", "moon", "lamp", "breath", "clock", "heart", "leaf", "phone",
        "chart", "spark", "book", "shield", "package", "star",
    ] = "none"

    @field_validator("transition", mode="before")
    @classmethod
    def _known_transition(cls, value):
        from .motion_creative import normalize_transition

        return normalize_transition(value)

    @field_validator("visual_action", mode="before")
    @classmethod
    def _known_visual_action(cls, value):
        return value if isinstance(value, str) and value in {
            "reveal", "travel", "gather", "shift", "resolve"
        } else "auto"

    @field_validator("visual_symbol", mode="before")
    @classmethod
    def _known_visual_symbol(cls, value):
        return value if isinstance(value, str) and value in {
            "none", "moon", "lamp", "breath", "clock", "heart", "leaf", "phone",
            "chart", "spark", "book", "shield", "package", "star",
        } else "none"


class CreativeConcept(BaseModel):
    """Director intent retained with the private plan, never in the public job response."""

    model_config = ConfigDict(extra="ignore")

    visual_metaphor: str = Field(min_length=3, max_length=240)
    motif: str = Field(min_length=2, max_length=160)
    palette_rationale: str = Field(min_length=3, max_length=240)
    visual_mode: Literal["landscape", "abstract", "editorial", "typography", "data", "product"] = "abstract"
    camera_motion: Literal["drift", "push", "pullback", "track", "locked"] = "drift"
    mechanism: Literal[
        "spatial_journey", "object_transformation", "assembly",
        "editorial_choreography", "data_causality", "product_interaction",
    ] = "spatial_journey"
    surface: Literal["warm_light", "clean_dark", "light_grid", "dark_grid"] = "warm_light"
    spatial_topology: Literal["path", "orbit", "wall", "diagonal", "split_field", "layered_depth"] = "path"
    graphic_language: Literal[
        "solid_geometric", "cut_paper", "outlined_technical", "editorial", "dimensional",
    ] = "solid_geometric"
    camera_grammar: Literal[
        "follow", "reveal", "pullback", "macro_push", "lateral_track", "locked_action",
    ] = "follow"
    transition_grammar: Literal[
        "camera_bridge", "object_morph", "match_move", "occlusion", "spatial_handoff",
    ] = "camera_bridge"
    energy: Literal["low", "medium", "high"] = "medium"
    rhythm: Literal["steady", "building", "syncopated"] = "building"
    depth: Literal["flat", "layered", "deep"] = "layered"
    accent_effect: Literal["auto", "trace", "pulse", "slice", "assemble", "focus_shift"] = "auto"
    transition_strength: Literal["subtle", "balanced", "bold"] = "balanced"
    asset_strategy: Literal["abstract", "supplied_authentic"] = "abstract"
    beats: list[str] = Field(default_factory=list, min_length=0, max_length=14)
    # Workflow films only: the task titles on the cards and the team that owns the lanes.
    items: list[str] = Field(default_factory=list)
    team: list[str] = Field(default_factory=list)

    @field_validator("items", "team", mode="before")
    @classmethod
    def _short_labels(cls, value, info):
        # Labels are drawn on small cards: keep a few short ones rather than fail the plan.
        if not isinstance(value, list):
            return []
        limit, count = (18, 6) if info.field_name == "items" else (12, 3)
        labels = [" ".join(v.split()) for v in value if isinstance(v, str) and v.strip()]
        return [v for v in labels if len(v) <= limit][:count]


class CreativeCritique(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hierarchy: int = Field(ge=0, le=10)
    contrast: int = Field(ge=0, le=10)
    safe_areas: int = Field(ge=0, le=10)
    variety: int = Field(ge=0, le=10)
    transitions: int = Field(ge=0, le=10)
    mechanism_fit: int = Field(ge=0, le=10)
    motion_causality: int = Field(ge=0, le=10)
    material_restraint: int = Field(ge=0, le=10)
    novelty: int = Field(ge=0, le=10)
    fixes: list[str] = Field(default_factory=list, max_length=5)


def _shorten_footage_prompt(value):
    if not isinstance(value, str):
        return value
    value = " ".join(value.split())
    if len(value) <= 400:
        return value
    prefix = value[:400]
    sentence_end = prefix.rfind(". ")
    if sentence_end > 250:
        return prefix[:sentence_end + 1]
    word_end = prefix.rfind(" ")
    return prefix[:word_end] if word_end >= 0 else prefix


class Shot(BaseModel):
    """One continuous live-action moment, independent of every other shot."""

    model_config = ConfigDict(extra="ignore")

    prompt: str = Field(min_length=20, max_length=400)
    seconds: int = Field(ge=4, le=8)
    camera: Literal["push", "pull", "pan", "static", "orbit"] = "push"

    @field_validator("prompt", mode="before")
    @classmethod
    def _bounded_prompt(cls, value):
        return _shorten_footage_prompt(value)

    @field_validator("seconds", mode="before")
    @classmethod
    def _bounded_seconds(cls, value):
        return max(4, min(8, value)) if isinstance(value, (int, float)) else value


class MotionPlan(BaseModel):
    """What the director returns. `html` is the full HyperFrames composition."""

    model_config = ConfigDict(extra="ignore")

    protected_quotes: list[str] = Field(default_factory=list)
    quote_only: bool = Field(default=False, exclude=True)  # one exact spoken quote, no extra narration
    category: Category = "general"
    category_confidence: float = Field(default=0, ge=0, le=1)
    category_reason: str = Field(default="", max_length=240)
    title: str = Field(min_length=1, max_length=80)
    concept: CreativeConcept
    critique: CreativeCritique | None = Field(default=None, exclude=True)
    # The server-composed page an Opus rewrite replaced; the fallback when a repair is unavailable.
    composed_html: str | None = Field(default=None, exclude=True, repr=False)
    scenes: list[Scene] = Field(min_length=1, max_length=14)
    palette: list[HexColor] = Field(min_length=3, max_length=6)
    fonts: list[str] = Field(default_factory=list, max_length=4)
    background_image_prompt: str | None = Field(default=None, max_length=400)
    shots: list[Shot] = Field(default_factory=list, max_length=3)
    keyframe_prompt: str | None = Field(default=None, max_length=400)
    html: str = Field(min_length=200)
    # Present only when the job has a voice-over or song: the script or lyrics.
    narration: Narration | None = None
    # The resolved soundtrack plan. Set by the director, never taken from model output.
    audio: ResolvedAudio | None = Field(default=None, exclude=True)

    @field_validator("keyframe_prompt", mode="before")
    @classmethod
    def _bounded_keyframe_prompt(cls, value):
        return _shorten_footage_prompt(value)

    @field_validator("audio", mode="before")
    @classmethod
    def _not_from_model(cls, value):
        return value if isinstance(value, ResolvedAudio) else None

    @field_validator("background_image_prompt", mode="before")
    @classmethod
    def _blank_prompt_is_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("fonts", mode="before")
    @classmethod
    def _known_fonts_only(cls, value):
        # An unknown typeface is not worth failing a render over: drop it. The sanitizer
        # still rejects a composition that actually *uses* an unshipped font family.
        if not isinstance(value, list):
            return []
        return [f for f in value if isinstance(f, str) and f in ALLOWED_FONTS]


def resolve_duration(spec: FormatSpec, requested: int | None) -> int:
    return spec.default_s if requested is None else requested
