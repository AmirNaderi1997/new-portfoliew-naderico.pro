"""Request and response contracts for the /dl router."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["video", "audio", "image", "carousel"]


class InfoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=5, max_length=2048)


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=5, max_length=2048)
    kind: Kind
    # Free-form quality label chosen from what /dl/info offered (e.g. "720", "mp3").
    # Validated against the detected formats; an unknown value falls back to the best.
    quality: str = Field(default="", max_length=20)


class FormatOut(BaseModel):
    id: str
    kind: Kind
    label: str
    ext: str
    quality: str = ""
    filesize: Optional[int] = None


class InfoResponse(BaseModel):
    source: Literal["youtube", "instagram"]
    source_id: str
    media_id: int
    title: str
    author: str = ""
    duration_s: Optional[int] = None
    # A path on this API, never the upstream URL: Instagram blocks hotlinking, and we do
    # not want to leak the CDN URL to the browser.
    thumbnail: str = ""
    formats: list[FormatOut] = Field(default_factory=list)


class JobOut(BaseModel):
    id: str
    status: Literal["queued", "downloading", "done", "failed", "expired"]
    progress: float = 0.0
    kind: Kind
    quality: str = ""
    title: str = ""
    file_size: Optional[int] = None
    error: str = ""
