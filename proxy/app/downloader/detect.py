"""Classify a submitted URL as a supported YouTube or Instagram source.

Pure functions only — no network, and nothing here (or anywhere downstream) ever
reaches a shell. The router calls ``detect`` first and rejects anything that is not a
public YouTube video/short or a public Instagram post/reel before any download backend
is touched. Playlist browsing and signed-in Story access use separate routes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import parse_qs, urlparse

Source = Literal["youtube", "instagram"]
KindHint = Literal["video", "image", "carousel", "unknown"]


class UnsupportedURL(ValueError):
    """The URL is not a supported public YouTube or Instagram link."""


@dataclass(frozen=True)
class Detected:
    source: Source
    source_id: str
    # Canonical URL handed to the backend. Built by us from the parsed id, never the
    # raw string, so a crafted query/fragment cannot survive into the download layer.
    normalized_url: str
    kind_hint: KindHint = "unknown"


_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
}
_YT_SHORT_HOST = "youtu.be"
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")

_IG_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}
_IG_POST_PREFIXES = {"p": "image", "tv": "video", "reel": "video", "reels": "video"}
_IG_SHORTCODE = re.compile(r"^[A-Za-z0-9_-]{5,24}$")


def _host(parsed) -> str:
    return (parsed.hostname or "").lower()


def _segments(path: str) -> list[str]:
    return [s for s in path.split("/") if s]


def detect(raw: str) -> Detected:
    """Return a :class:`Detected` for a supported URL, or raise :class:`UnsupportedURL`."""
    raw = (raw or "").strip()
    if not raw or len(raw) > 2048:
        raise UnsupportedURL("empty or oversized URL")
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parsed = urlparse(raw)
    except ValueError as exc:
        raise UnsupportedURL("invalid URL") from exc
    if parsed.scheme not in {"http", "https"}:
        raise UnsupportedURL("only http(s) URLs are supported")

    host = _host(parsed)
    if host == _YT_SHORT_HOST or host in _YT_HOSTS:
        return _detect_youtube(parsed, host)
    if host in _IG_HOSTS:
        return _detect_instagram(parsed)
    raise UnsupportedURL("only YouTube and Instagram links are supported")


def _detect_youtube(parsed, host: str) -> Detected:
    segments = _segments(parsed.path)
    first = segments[0].lower() if segments else ""

    # Explicitly unsupported YouTube shapes.
    if first in {"playlist", "channel", "feed", "results"}:
        raise UnsupportedURL(f"YouTube {first} URLs are not supported")
    if first.startswith("@"):
        raise UnsupportedURL("YouTube channel URLs are not supported")

    video_id = ""
    if host == _YT_SHORT_HOST:
        video_id = segments[0] if segments else ""
    elif first == "watch":
        video_id = (parse_qs(parsed.query).get("v") or [""])[0]
    elif first in {"shorts", "embed", "v", "live"} and len(segments) >= 2:
        video_id = segments[1]

    if not _YT_ID.match(video_id):
        raise UnsupportedURL("could not find a single YouTube video id")

    return Detected(
        source="youtube",
        source_id=video_id,
        normalized_url=f"https://www.youtube.com/watch?v={video_id}",
        kind_hint="video",
    )


def _detect_instagram(parsed) -> Detected:
    segments = _segments(parsed.path)
    if not segments:
        raise UnsupportedURL("Instagram profile URLs are not supported")

    first = segments[0].lower()
    if first in {"stories", "explore", "accounts", "direct"}:
        raise UnsupportedURL("Instagram stories and private areas are not supported")

    if first == "share":
        raise UnsupportedURL("Instagram share links require resolution")

    # Share links often carry the author first: instagram.com/<user>/reel/<code>/.
    if len(segments) >= 3 and segments[1].lower() in _IG_POST_PREFIXES:
        segments = segments[1:]
        first = segments[0].lower()

    if first in _IG_POST_PREFIXES and len(segments) >= 2:
        shortcode = segments[1]
        if not _IG_SHORTCODE.match(shortcode):
            raise UnsupportedURL("invalid Instagram shortcode")
        return Detected(
            source="instagram",
            source_id=shortcode,
            normalized_url=f"https://www.instagram.com/p/{shortcode}/",
            kind_hint=_IG_POST_PREFIXES[first],  # type: ignore[arg-type]
        )

    if len(segments) == 1 and first not in _IG_POST_PREFIXES:
        raise UnsupportedURL("Instagram profile URLs are not supported")
    raise UnsupportedURL("only public Instagram posts and reels are supported")
