"""Download backends for YouTube (yt-dlp) and Instagram (instaloader).

Both libraries are imported lazily inside the methods, so importing this module — and
therefore the whole app — never requires them to be installed, and tests can inject
fakes. Neither backend builds a shell command from user input: yt-dlp runs through the
``YoutubeDL`` Python API and instaloader through its own client. Every upstream failure
is mapped to one of the typed errors below; the raw library message never reaches a
client.
"""
from __future__ import annotations

import logging
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Protocol

from .config import DownloaderSettings
from .detect import Detected

log = logging.getLogger("art-proxy.downloader")

ProgressCb = Callable[[float, str], None]

VIDEO_HEIGHTS = (720, 480, 360)
MEDIA_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".jpg", ".jpeg", ".png", ".mp3", ".wav", ".m4a", ".zip"}


class BackendError(Exception):
    """Generic, client-safe download failure."""


class MediaTooLong(BackendError):
    pass


class MediaTooLarge(BackendError):
    pass


class PrivateMedia(BackendError):
    pass


class MediaNotFound(BackendError):
    pass


class RateLimitedUpstream(BackendError):
    """The platform throttled us (HTTP 429, or YouTube's bot check)."""


@dataclass(frozen=True)
class ProbedFormat:
    id: str
    kind: str
    label: str
    ext: str
    quality: str = ""
    filesize: Optional[int] = None


@dataclass(frozen=True)
class ProbedMedia:
    title: str = ""
    author: str = ""
    duration_s: Optional[int] = None
    thumbnail_url: str = ""
    formats: list[ProbedFormat] = field(default_factory=list)


@dataclass(frozen=True)
class DownloadResult:
    file_path: str
    file_size: int
    ext: str
    media_type: str


class Backend(Protocol):
    def probe(self, detected: Detected) -> ProbedMedia: ...

    def download(
        self,
        detected: Detected,
        *,
        kind: str,
        quality: str,
        dest_dir: Path,
        progress: ProgressCb,
    ) -> DownloadResult: ...


_EXT_MEDIA_TYPE = {
    ".mp4": "video/mp4",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".zip": "application/zip",
}


def media_type_for(ext: str) -> str:
    return _EXT_MEDIA_TYPE.get(ext.lower(), "application/octet-stream")


# --------------------------------------------------------------------------- YouTube


class YtDlpBackend:
    def __init__(self, settings: DownloaderSettings) -> None:
        self._settings = settings

    def _base_opts(self) -> dict:
        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "noplaylist": True,
            "no_color": True,
            "nocheckcertificate": False,
            "retries": 2,
        }
        if self._settings.ytdlp_cookies_file and os.path.exists(
            self._settings.ytdlp_cookies_file
        ):
            opts["cookiefile"] = self._settings.ytdlp_cookies_file
        if self._settings.proxy_url:
            opts["proxy"] = self._settings.proxy_url
        return opts

    def probe(self, detected: Detected) -> ProbedMedia:
        info = self._extract(detected.normalized_url, download=False)
        if info.get("live_status") == "is_upcoming":
            raise BackendError("Broadcast has not started")
        if info.get("is_live") or info.get("live_status") == "is_live":
            from .youtube_extra import live_formats
            return ProbedMedia(title=str(info.get("title") or "")[:200],
                               author=str(info.get("uploader") or "")[:200],
                               thumbnail_url=str(info.get("thumbnail") or ""),
                               formats=live_formats(info))
        duration = info.get("duration")
        if isinstance(duration, (int, float)) and duration > self._settings.youtube_max_duration_s:
            raise MediaTooLong("video exceeds the maximum duration")
        available = {
            int(f["height"])
            for f in info.get("formats", [])
            if isinstance(f.get("height"), int)
        }
        formats: list[ProbedFormat] = []
        # Older clips can top out at 240p or 144p. Keep a video choice rather
        # than silently offering MP3 only when no standard preset fits.
        heights = VIDEO_HEIGHTS
        if available and max(available) < min(VIDEO_HEIGHTS):
            heights = (max(available),)
        for height in heights:
            if any(h >= height for h in available) or not available:
                formats.append(
                    ProbedFormat(
                        id=f"video-{height}",
                        kind="video",
                        label=f"MP4 {height}p",
                        ext="mp4",
                        quality=str(height),
                    )
                )
        formats.append(
            ProbedFormat(id="audio-mp3", kind="audio", label="MP3 audio", ext="mp3", quality="mp3")
        )
        formats.append(ProbedFormat("audio-wav", "audio", "WAV · PCM", "wav", "wav"))
        return ProbedMedia(
            title=str(info.get("title") or "")[:200],
            author=str(info.get("uploader") or info.get("channel") or "")[:200],
            duration_s=int(duration) if isinstance(duration, (int, float)) else None,
            thumbnail_url=str(info.get("thumbnail") or ""),
            formats=formats,
        )

    def download(
        self,
        detected: Detected,
        *,
        kind: str,
        quality: str,
        dest_dir: Path,
        progress: ProgressCb,
    ) -> DownloadResult:
        dest_dir.mkdir(parents=True, exist_ok=True)
        if quality.startswith("live-"):
            from .youtube_extra import record, tracks
            info = self._extract(detected.normalized_url, download=False)
            if not (info.get("is_live") or info.get("live_status") == "is_live"):
                raise BackendError("Broadcast ended")
            return record(tracks(info), dest_dir, int(quality[5:]), self._settings.proxy_url,
                          self._settings.youtube_max_file_bytes, progress)
        opts = self._base_opts()
        # The manager passes a directory scoped to this job id.
        job_dir = dest_dir
        opts["outtmpl"] = str(job_dir / f"{detected.source_id}.%(ext)s")
        opts["max_filesize"] = self._settings.youtube_max_file_bytes
        opts["progress_hooks"] = [_make_hook(progress)]

        if kind == "audio":
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "wav" if quality == "wav" else "mp3",
                 "preferredquality": None if quality == "wav" else "192"}
            ]
        else:
            height = _clamp_height(quality)
            # An MP4 container can hold AV1/VP9, which some mobile players
            # cannot decode. Prefer H.264/AAC when YouTube supplies them,
            # retaining the existing fallback for videos without H.264.
            opts["format_sort"] = ["vcodec:h264", "acodec:aac"]
            opts["format"] = (
                f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/"
                f"best[height<={height}][ext=mp4]/best[height<={height}]"
            )
            opts["merge_output_format"] = "mp4"

        info = self._extract(detected.normalized_url, download=True, opts=opts)
        if kind == "audio":
            ext = "wav" if quality == "wav" else "mp3"
            path = job_dir / f"{detected.source_id}.{ext}"
            if not path.is_file():
                raise BackendError("Audio conversion failed")
        else:
            path = self._resulting_file(info, job_dir, detected.source_id, kind)
        size = path.stat().st_size
        if size > self._settings.youtube_max_file_bytes:
            path.unlink(missing_ok=True)
            raise MediaTooLarge("file exceeds the maximum size")
        progress(1.0, "done")
        return DownloadResult(
            file_path=str(path),
            file_size=size,
            ext=path.suffix.lstrip("."),
            media_type=media_type_for(path.suffix),
        )

    def _extract(self, url: str, *, download: bool, opts: dict | None = None) -> dict:
        import yt_dlp  # lazy

        options = opts if opts is not None else {**self._base_opts(), "skip_download": True}
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=download)
                return ydl.sanitize_info(info) if hasattr(ydl, "sanitize_info") else info
        except yt_dlp.utils.DownloadError as exc:  # type: ignore[attr-defined]
            raise _map_youtube_error(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            log.warning("yt-dlp failure: %s", type(exc).__name__)
            raise BackendError("youtube download failed") from exc

    @staticmethod
    def _resulting_file(info: dict, dest_dir: Path, source_id: str, kind: str) -> Path:
        # Prefer yt-dlp's reported final path; fall back to scanning the output dir.
        requested = info.get("requested_downloads") or []
        for entry in requested:
            candidate = entry.get("filepath") or entry.get("_filename")
            if candidate and os.path.exists(candidate):
                return Path(candidate)
        wanted_ext = ".mp3" if kind == "audio" else ".mp4"
        matches = sorted(
            [p for p in dest_dir.glob(f"{source_id}.*") if p.suffix.lower() in MEDIA_EXTS],
            key=lambda p: (p.suffix.lower() != wanted_ext, -p.stat().st_mtime),
        )
        if not matches:
            raise BackendError("download produced no file")
        return matches[0]


def _clamp_height(quality: str) -> int:
    try:
        requested = int(quality)
    except (TypeError, ValueError):
        return 720
    return max(144, min(requested, 720))


def _make_hook(progress: ProgressCb):
    def hook(status: dict) -> None:
        if status.get("status") == "downloading":
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            done = status.get("downloaded_bytes") or 0
            if total:
                progress(min(0.98, done / total * 0.95), "downloading")
        elif status.get("status") == "finished":
            progress(0.98, "processing")

    return hook


def _map_youtube_error(message: str) -> BackendError:
    low = message.lower()
    if "sign in to confirm" in low or "not a bot" in low or "confirm your age" in low:
        return RateLimitedUpstream("youtube is asking us to confirm we are not a bot")
    if "http error 429" in low or "too many requests" in low:
        return RateLimitedUpstream("youtube is throttling downloads")
    if "private" in low or "members-only" in low or "sign in" in low:
        return PrivateMedia("this video is private or restricted")
    if "unavailable" in low or "not available" in low or "removed" in low:
        return MediaNotFound("this video is unavailable")
    if "live event" in low or "is live" in low:
        return BackendError("live streams are not supported")
    return BackendError("youtube download failed")


# ------------------------------------------------------------------------- Instagram


class InstaloaderBackend:
    def __init__(self, settings: DownloaderSettings) -> None:
        self._settings = settings

    def _loader(self):
        import instaloader  # lazy

        loader = instaloader.Instaloader(
            quiet=True,
            download_comments=False,
            # Reels return MP4; thumbnails must not turn one video into a ZIP.
            download_video_thumbnails=False,
            save_metadata=False,
            compress_json=False,
            download_geotags=False,
            post_metadata_txt_pattern="",
        )
        if self._settings.proxy_url:
            # Instaloader uses requests and can create copies of this session. The
            # container supplies HTTPS_PROXY so those copies inherit the route too.
            loader.context._session.proxies.update({"http": self._settings.proxy_url, "https": self._settings.proxy_url})
        session = self._settings.ig_session_file
        if session and os.path.exists(session):
            username = os.getenv("IG_SESSION_USER", "").strip() or _username_from_session(session)
            try:
                loader.load_session_from_file(username, session)
            except Exception as exc:  # noqa: BLE001 - fall back to anonymous
                log.warning("instagram session load failed, going anonymous: %s", type(exc).__name__)
        return loader

    def _post(self, loader, shortcode: str):
        import instaloader  # lazy

        try:
            return instaloader.Post.from_shortcode(loader.context, shortcode)
        except instaloader.exceptions.LoginRequiredException as exc:
            raise PrivateMedia("this Instagram post requires login") from exc
        except instaloader.exceptions.PrivateProfileNotFollowedException as exc:
            raise PrivateMedia("this Instagram profile is private") from exc
        except instaloader.exceptions.ConnectionException as exc:
            raise _map_instagram_connection(str(exc)) from exc
        except instaloader.exceptions.QueryReturnedNotFoundException as exc:
            raise MediaNotFound("this Instagram post was not found") from exc
        except instaloader.exceptions.InstaloaderException as exc:
            # Instagram's legacy shortcode query can return an empty response even
            # for accessible public posts. Use yt-dlp's newer logged-out schema.
            from .instagram_public import public_post
            try:
                return public_post(loader, shortcode, proxy=self._settings.proxy_url)
            except Exception:  # Library messages may contain signed CDN URLs.
                log.warning("public Instagram metadata fallback unavailable")
                raise BackendError("instagram download failed") from exc

    def probe(self, detected: Detected) -> ProbedMedia:
        loader = self._loader()
        post = self._post(loader, detected.source_id)
        is_carousel = getattr(post, "typename", "") == "GraphSidecar"
        is_video = bool(getattr(post, "is_video", False))
        duration = getattr(post, "video_duration", None)
        if isinstance(duration, (int, float)) and duration > self._settings.max_duration_s:
            raise MediaTooLong("video exceeds the maximum duration")

        caption = (getattr(post, "caption", None) or "").strip().replace("\n", " ")
        formats: list[ProbedFormat] = []
        if is_carousel:
            formats.append(
                ProbedFormat(id="carousel", kind="carousel", label="Carousel (zip)", ext="zip")
            )
        elif is_video:
            formats.append(ProbedFormat(id="video", kind="video", label="MP4 video", ext="mp4"))
        else:
            formats.append(ProbedFormat(id="image", kind="image", label="Image (JPG)", ext="jpg"))
        return ProbedMedia(
            title=(caption[:200] or f"Instagram post {detected.source_id}"),
            author=str(getattr(post, "owner_username", "") or "")[:200],
            duration_s=int(duration) if isinstance(duration, (int, float)) else None,
            thumbnail_url=str(getattr(post, "url", "") or ""),
            formats=formats,
        )

    def download(
        self,
        detected: Detected,
        *,
        kind: str,
        quality: str,
        dest_dir: Path,
        progress: ProgressCb,
    ) -> DownloadResult:
        dest_dir.mkdir(parents=True, exist_ok=True)
        loader = self._loader()
        progress(0.1, "downloading")
        post = self._post(loader, detected.source_id)

        job_dir = dest_dir
        staging = job_dir / "staging"
        staging.mkdir(parents=True, exist_ok=True)
        loader.dirname_pattern = str(staging)
        loader.filename_pattern = "{shortcode}_{mediaid}"
        try:
            loader.download_post(post, target="")
        except Exception as exc:  # noqa: BLE001
            raise _map_instagram_connection(str(exc)) from exc
        progress(0.9, "processing")

        media_files = sorted(
            p for p in staging.rglob("*") if p.suffix.lower() in MEDIA_EXTS and p.is_file()
        )
        if not media_files:
            raise BackendError("instagram download produced no media")

        if getattr(post, "typename", "") == "GraphSidecar" or len(media_files) > 1:
            result_path = job_dir / f"{detected.source_id}.zip"
            with zipfile.ZipFile(result_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for index, media in enumerate(media_files, start=1):
                    archive.write(media, arcname=f"{index}{media.suffix.lower()}")
        else:
            media = media_files[0]
            result_path = job_dir / f"{detected.source_id}{media.suffix.lower()}"
            media.replace(result_path)

        _rmtree(staging)
        size = result_path.stat().st_size
        if size > self._settings.max_file_bytes:
            result_path.unlink(missing_ok=True)
            raise MediaTooLarge("file exceeds the maximum size")
        progress(1.0, "done")
        return DownloadResult(
            file_path=str(result_path),
            file_size=size,
            ext=result_path.suffix.lstrip("."),
            media_type=media_type_for(result_path.suffix),
        )


def _username_from_session(path: str) -> str:
    stem = Path(path).name
    return stem[len("session-"):] if stem.startswith("session-") else stem


def _map_instagram_connection(message: str) -> BackendError:
    low = message.lower()
    if "429" in low or "too many requests" in low or "please wait" in low:
        return RateLimitedUpstream("instagram is throttling requests")
    if "401" in low or "login" in low or "private" in low:
        return PrivateMedia("this Instagram content requires login")
    if "404" in low or "not found" in low:
        return MediaNotFound("this Instagram post was not found")
    return BackendError("instagram download failed")


def _rmtree(path: Path) -> None:
    import shutil

    shutil.rmtree(path, ignore_errors=True)


def build_backends(settings: DownloaderSettings) -> dict[str, Backend]:
    return {"youtube": YtDlpBackend(settings), "instagram": InstaloaderBackend(settings)}
