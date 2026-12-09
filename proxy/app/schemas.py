"""Request, response and art-parameter contracts.

ArtParams is the single shape the canvas engine understands. Anything the language
model returns must pass this model before the frontend ever sees it.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class ArtRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Upper bound here only stops huge bodies; the configured limit is enforced in main.py.
    prompt: str = Field(min_length=1, max_length=2000)
    lang: Literal["en", "fa"] = "en"
    # Only "director" exists: the motion text gateways expose no image-generation route (see README).
    mode: Literal["director"] = "director"


class ImageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=3, max_length=2000)


class ArtParams(BaseModel):
    """Parameters for the flow-field canvas engine. Ranges match the engine's limits."""

    model_config = ConfigDict(extra="ignore")

    title_en: str = Field(min_length=1, max_length=60)
    title_fa: str = Field(min_length=1, max_length=60)
    palette: list[HexColor] = Field(min_length=3, max_length=6)
    background: HexColor
    noise_scale: float = Field(ge=0.001, le=0.01)
    particle_count: int = Field(ge=100, le=5000)
    speed: float = Field(ge=0.5, le=5.0)
    stroke: Literal["dot", "line"]
    flow: Literal["swirl", "wind", "orbit", "burst"] = "swirl"
    shapes: list[Literal["circle", "ring", "square"]] = Field(default_factory=list, max_length=3)
    seed: int = Field(ge=0, le=999_999)


class ArtResponse(BaseModel):
    mode: Literal["director"] = "director"
    art: ArtParams
