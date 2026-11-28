"""Runtime configuration for the Media Downloader, read once from the environment.

Every limit is overridable through an environment variable so the operator can tune
abuse control on the server without a rebuild. No secret is read here: the optional
Instagram session file and YouTube cookies file are paths, read by the backends only.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


@dataclass(frozen=True)
class DownloaderSettings:
    db_path: str = "data/downloader.sqlite3"
    download_dir: str = "data/downloads"
    # A salt so a stored ip_hash cannot be reversed to the raw address by dictionary
    # attack. Defaults to a constant only for local dev; set DL_IP_SALT on the server.
    ip_salt: str = "portfolew-downloader-dev-salt"

    max_concurrent: int = 2
    youtube_max_duration_s: int = 90 * 60
    youtube_max_file_bytes: int = 2 * 1024 * 1024 * 1024
    # Existing limits for Instagram posts and reels.
    max_duration_s: int = 20 * 60
    max_file_bytes: int = 300 * 1024 * 1024
    per_ip_per_day: int = 10
    global_per_day: int = 100
    file_ttl_s: int = 3600
    cleanup_interval_s: int = 300
    probe_timeout_s: float = 30.0

    # Optional, server-side only. A throwaway Instagram account's session file lifts
    # anonymous rate limits; a YouTube cookies file gets past "confirm you're not a bot".
    ig_session_file: str = ""
    ytdlp_cookies_file: str = ""
    # SOCKS endpoint exposed only on the private Compose network by the sing-box sidecar.
    # Leave empty for local development. YouTube/Instagram requests fail closed when set.
    proxy_url: str = ""

    @classmethod
    def from_env(cls) -> "DownloaderSettings":
        return cls(
            db_path=os.getenv("DL_DB_PATH", "").strip() or "data/downloader.sqlite3",
            download_dir=os.getenv("DL_DOWNLOAD_DIR", "").strip() or "data/downloads",
            ip_salt=os.getenv("DL_IP_SALT", "").strip() or "portfolew-downloader-dev-salt",
            max_concurrent=_int("DL_MAX_CONCURRENT", 2),
            youtube_max_duration_s=_int("DL_YOUTUBE_MAX_DURATION_S", 90 * 60),
            youtube_max_file_bytes=_int("DL_YOUTUBE_MAX_FILE_BYTES", 2 * 1024 * 1024 * 1024),
            max_duration_s=_int("DL_MAX_DURATION_S", 20 * 60),
            max_file_bytes=_int("DL_MAX_FILE_BYTES", 300 * 1024 * 1024),
            per_ip_per_day=_int("DL_PER_IP_PER_DAY", 10),
            global_per_day=_int("DL_GLOBAL_PER_DAY", 100),
            file_ttl_s=_int("DL_FILE_TTL_S", 3600),
            cleanup_interval_s=_int("DL_CLEANUP_INTERVAL_S", 300),
            probe_timeout_s=float(os.getenv("DL_PROBE_TIMEOUT_S", "30") or 30),
            ig_session_file=os.getenv("IG_SESSION_FILE", "").strip(),
            ytdlp_cookies_file=os.getenv("YTDLP_COOKIES_FILE", "").strip(),
            proxy_url=os.getenv("DL_PROXY_URL", "").strip(),
        )
