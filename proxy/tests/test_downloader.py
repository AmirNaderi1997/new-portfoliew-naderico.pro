"""Media Downloader tests. The yt-dlp and instaloader backends are replaced with fakes,
so nothing here touches the network or needs those libraries installed."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.downloader.backends import (
    DownloadResult,
    MediaTooLong,
    PrivateMedia,
    ProbedFormat,
    ProbedMedia,
    RateLimitedUpstream,
    YtDlpBackend,
)
from app.downloader.config import DownloaderSettings
from app.downloader.db import DownloaderStore, UsageExceeded, hash_ip
from app.downloader.detect import UnsupportedURL, detect
from app.downloader.worker import DownloadManager
from app.downloader.router import _safe_thumbnail
from app.main import create_app

SECRET = "test"
YT_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
IG_URL = "https://www.instagram.com/p/CabcdEfGhiJ/"


class FakeClock:
    def __init__(self, now=1_700_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


class FakeBackend:
    """A backend whose probe/download are scripted. download writes a real file."""

    def __init__(self, *, media: ProbedMedia, probe_error=None, download_error=None, size=1024):
        self._media = media
        self._probe_error = probe_error
        self._download_error = download_error
        self._size = size

    def probe(self, detected):
        if self._probe_error:
            raise self._probe_error
        return self._media

    def download(self, detected, *, kind, quality, dest_dir, progress):
        if self._download_error:
            raise self._download_error
        progress(0.5, "downloading")
        dest = Path(dest_dir)
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / f"{detected.source_id}.mp4"
        path.write_bytes(b"x" * self._size)
        progress(1.0, "done")
        return DownloadResult(
            file_path=str(path), file_size=self._size, ext="mp4", media_type="video/mp4"
        )


def yt_media() -> ProbedMedia:
    return ProbedMedia(
        title="Never Gonna Give You Up",
        author="Rick Astley",
        duration_s=213,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        formats=[
            ProbedFormat(id="video-720", kind="video", label="MP4 720p", ext="mp4", quality="720"),
            ProbedFormat(id="audio-mp3", kind="audio", label="MP3 audio", ext="mp3", quality="mp3"),
        ],
    )


def fresh_dir() -> str:
    return tempfile.mkdtemp(prefix="dl-test-")


def make_client(backends, *, dl_settings: DownloaderSettings | None = None, clock=None,
                thumbnail_transport=None) -> TestClient:
    settings = Settings(jarvis_api_key=SECRET, global_daily_cap=1000, trust_forwarded_for=True)
    workdir = fresh_dir()
    dl = dl_settings or DownloaderSettings()
    dl = replace(dl, db_path=os.path.join(workdir, "dl.sqlite3"),
                 download_dir=os.path.join(workdir, "downloads"))
    app = create_app(
        settings,
        downloader_settings=dl,
        downloader_backends=backends,
        clock=clock,
        thumbnail_transport=thumbnail_transport,
    )
    return TestClient(app)


def drain_events(client, job_id):
    events = []
    with client.stream("GET", f"/dl/jobs/{job_id}/events") as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: "):]))
                if events[-1].get("status") in {"done", "failed", "expired"}:
                    break
    return events


# --- detection (pure) -------------------------------------------------------------

@pytest.mark.parametrize("url,source,source_id", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "youtube", "dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ", "youtube", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "youtube", "dQw4w9WgXcQ"),
    ("youtube.com/watch?v=dQw4w9WgXcQ&t=10s", "youtube", "dQw4w9WgXcQ"),
    ("https://www.instagram.com/p/CabcdEfGhiJ/", "instagram", "CabcdEfGhiJ"),
    ("https://instagram.com/reel/CabcdEfGhiJ/", "instagram", "CabcdEfGhiJ"),
    ("https://www.instagram.com/tv/CabcdEfGhiJ/", "instagram", "CabcdEfGhiJ"),
    ("https://www.instagram.com/someuser/reel/CabcdEfGhiJ/", "instagram", "CabcdEfGhiJ"),
    ("https://www.instagram.com/someuser/p/CabcdEfGhiJ/?igsh=abc", "instagram", "CabcdEfGhiJ"),
])
def test_detect_supported(url, source, source_id):
    detected = detect(url)
    assert detected.source == source
    assert detected.source_id == source_id


@pytest.mark.parametrize("url", [
    "https://vimeo.com/12345",
    "https://example.com/watch?v=dQw4w9WgXcQ",
    "https://www.youtube.com/playlist?list=PL123",
    "https://www.youtube.com/@channel",
    "https://www.youtube.com/live/",
    "https://www.instagram.com/some_profile/",
    "https://www.instagram.com/stories/user/123/",
    "ftp://youtu.be/dQw4w9WgXcQ",
    "",
])
def test_detect_rejects_unsupported(url):
    with pytest.raises(UnsupportedURL):
        detect(url)


# --- /dl/info ---------------------------------------------------------------------

def test_info_returns_formats_and_proxied_thumbnail():
    client = make_client({"youtube": FakeBackend(media=yt_media())})
    response = client.post("/dl/info", json={"url": YT_URL})
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "youtube"
    assert body["title"] == "Never Gonna Give You Up"
    assert body["thumbnail"] == f"/dl/media/{body['media_id']}/thumbnail"
    assert {f["quality"] for f in body["formats"]} == {"720", "mp3"}


def test_info_rejects_unsupported_url():
    client = make_client({"youtube": FakeBackend(media=yt_media())})
    response = client.post("/dl/info", json={"url": "https://example.com/x"})
    assert response.status_code == 422


def test_thumbnail_proxy_refuses_non_platform_hosts():
    assert _safe_thumbnail("https://127.0.0.1/admin", "youtube") == ""
    assert _safe_thumbnail("https://i.ytimg.com.evil.test/x", "youtube") == ""
    assert _safe_thumbnail("http://i.ytimg.com/x", "youtube") == ""
    assert _safe_thumbnail("https://i.ytimg.com/x", "youtube")


# --- jobs: happy path + state machine ---------------------------------------------

def test_job_runs_to_done_and_serves_file():
    client = make_client({"youtube": FakeBackend(media=yt_media(), size=2048)})
    with client:
        created = client.post("/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"})
        assert created.status_code == 200
        job_id = created.json()["id"]
        assert created.json()["status"] == "queued"

        events = drain_events(client, job_id)
        assert events[-1]["status"] == "done"
        assert events[-1]["file_size"] == 2048

        file_response = client.get(f"/dl/jobs/{job_id}/file")
        assert file_response.status_code == 200
        assert len(file_response.content) == 2048
        assert "attachment" in file_response.headers["content-disposition"]
        row = client.app.state.downloader._store.get_job(job_id)
        assert row["status"] == "expired"
        assert row["file_path"] is None
        assert row["served_at"] is not None
        assert row["title"] == "Never Gonna Give You Up"
        assert row["source"] == "youtube"
        assert client.get(f"/dl/jobs/{job_id}/file").status_code == 410


def test_partial_request_keeps_file_for_full_download():
    client = make_client({"youtube": FakeBackend(media=yt_media(), size=2048)})
    with client:
        job_id = client.post(
            "/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"}
        ).json()["id"]
        drain_events(client, job_id)
        response = client.get(f"/dl/jobs/{job_id}/file", headers={"Range": "bytes=0-99"})
        assert response.status_code == 206
        assert len(response.content) == 100
        row = client.app.state.downloader._store.get_job(job_id)
        assert row["status"] == "done"
        assert Path(row["file_path"]).exists()
        assert client.get(f"/dl/jobs/{job_id}/file").status_code == 200


def test_existing_job_history_survives_served_at_migration(tmp_path):
    db_path = tmp_path / "old.sqlite3"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE jobs (id TEXT PRIMARY KEY, media_id INTEGER NOT NULL, "
            "kind TEXT NOT NULL, quality TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, "
            "progress REAL NOT NULL DEFAULT 0, file_path TEXT, file_size INTEGER, "
            "error TEXT NOT NULL DEFAULT '', ip_hash TEXT NOT NULL, "
            "created_at INTEGER NOT NULL, expires_at INTEGER)"
        )
        conn.execute(
            "INSERT INTO jobs (id, media_id, kind, status, ip_hash, created_at) "
            "VALUES ('old-job', 1, 'video', 'expired', 'digest', 100)"
        )
    store = DownloaderStore(db_path)
    try:
        columns = {row["name"] for row in store._conn.execute("PRAGMA table_info(jobs)")}
        assert "served_at" in columns
        row = store._conn.execute("SELECT * FROM jobs WHERE id='old-job'").fetchone()
        assert row["id"] == "old-job"
        assert row["served_at"] is None
    finally:
        store.close()


def test_job_reports_failure_with_generic_message():
    backend = FakeBackend(media=yt_media(), download_error=RateLimitedUpstream("429"))
    client = make_client({"youtube": backend})
    with client:
        job_id = client.post(
            "/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"}
        ).json()["id"]
        events = drain_events(client, job_id)
        assert events[-1]["status"] == "failed"
        assert "throttling" in events[-1]["error"].lower()
        assert "429" not in events[-1]["error"]


def test_file_not_ready_returns_409():
    client = make_client({"youtube": FakeBackend(media=yt_media())})
    with client:
        job_id = client.post(
            "/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"}
        ).json()["id"]
        assert drain_events(client, job_id)[-1]["status"] == "done"
        # Overwrite status to a non-terminal state to exercise the guard deterministically.
        app_store = client.app.state.downloader._store
        app_store.update_job(job_id, status="queued", file_path=None)
        assert client.get(f"/dl/jobs/{job_id}/file").status_code == 409


# --- Instagram error mapping ------------------------------------------------------

def test_instagram_private_is_422_without_leaking():
    backend = FakeBackend(media=yt_media(), probe_error=PrivateMedia("login required: token xyz"))
    client = make_client({"instagram": backend})
    response = client.post("/dl/info", json={"url": IG_URL})
    assert response.status_code == 422
    assert response.json()["code"] == "private"
    assert "token" not in response.text


def test_instagram_rate_limited_is_503():
    backend = FakeBackend(media=yt_media(), probe_error=RateLimitedUpstream("429 please wait"))
    client = make_client({"instagram": backend})
    response = client.post("/dl/info", json={"url": IG_URL})
    assert response.status_code == 503
    assert response.json()["code"] == "upstream_rate_limited"


# --- limits -----------------------------------------------------------------------

def test_default_daily_limit_allows_ten_jobs_then_rejects_eleventh(monkeypatch):
    monkeypatch.delenv("DL_PER_IP_PER_DAY", raising=False)
    settings = DownloaderSettings.from_env()
    assert settings.per_ip_per_day == 10
    assert settings.global_per_day == 100
    client = make_client({"youtube": FakeBackend(media=yt_media())}, dl_settings=settings)
    with client:
        headers = {"X-Forwarded-For": "203.0.113.10"}
        statuses = [
            client.post("/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"},
                        headers=headers).status_code
            for _ in range(11)
        ]
    assert statuses == [200] * 10 + [429]


def test_youtube_accepts_90_minutes_and_rejects_longer(monkeypatch):
    settings = DownloaderSettings()
    assert settings.youtube_max_duration_s == 5400
    assert settings.max_duration_s == 1200  # Instagram is unchanged.
    backend = YtDlpBackend(settings)
    duration = 5400
    monkeypatch.setattr(backend, "_extract", lambda *_args, **_kwargs: {
        "duration": duration,
        "title": "Long video",
        "formats": [{"height": 720}],
    })
    assert backend.probe(detect(YT_URL)).duration_s == 5400
    duration = 5401
    with pytest.raises(MediaTooLong):
        backend.probe(detect(YT_URL))


def test_youtube_uses_its_own_file_limit(monkeypatch, tmp_path):
    settings = DownloaderSettings()
    assert settings.youtube_max_file_bytes == 2 * 1024 * 1024 * 1024
    assert settings.max_file_bytes == 300 * 1024 * 1024  # Instagram is unchanged.
    backend = YtDlpBackend(settings)
    captured = {}

    def extract(_url, *, download, opts):
        assert download
        captured.update(opts)
        output = tmp_path / "dQw4w9WgXcQ.mp4"
        output.write_bytes(b"video")
        return {"requested_downloads": [{"filepath": str(output)}]}

    monkeypatch.setattr(backend, "_extract", extract)
    result = backend.download(
        detect(YT_URL), kind="video", quality="720", dest_dir=tmp_path,
        progress=lambda *_args: None,
    )
    assert result.file_size == 5
    assert captured["max_filesize"] == 2 * 1024 * 1024 * 1024


def test_per_ip_daily_limit_returns_429():
    dl = DownloaderSettings(per_ip_per_day=2, global_per_day=100)
    client = make_client({"youtube": FakeBackend(media=yt_media())}, dl_settings=dl)
    with client:
        headers = {"X-Forwarded-For": "203.0.113.7"}
        statuses = [
            client.post("/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"},
                        headers=headers).status_code
            for _ in range(3)
        ]
        assert statuses == [200, 200, 429]


def test_usage_counter_salts_the_ip():
    store = DownloaderStore(os.path.join(fresh_dir(), "u.sqlite3"), clock=FakeClock())
    digest = hash_ip("1.2.3.4", "salty")
    assert digest != "1.2.3.4" and len(digest) == 64
    store.check_and_record_usage(digest, per_ip_per_day=1, global_per_day=10)
    with pytest.raises(UsageExceeded) as info:
        store.check_and_record_usage(digest, per_ip_per_day=1, global_per_day=10)
    assert info.value.scope == "ip"
    store.close()


def test_global_daily_cap_across_ips():
    store = DownloaderStore(os.path.join(fresh_dir(), "g.sqlite3"), clock=FakeClock())
    store.check_and_record_usage(hash_ip("a", "s"), per_ip_per_day=100, global_per_day=2)
    store.check_and_record_usage(hash_ip("b", "s"), per_ip_per_day=100, global_per_day=2)
    with pytest.raises(UsageExceeded) as info:
        store.check_and_record_usage(hash_ip("c", "s"), per_ip_per_day=100, global_per_day=2)
    assert info.value.scope == "global"
    store.close()


# --- cleanup / expiry -------------------------------------------------------------

def test_cleanup_deletes_expired_file_and_marks_job():
    clock = FakeClock()
    workdir = fresh_dir()
    store = DownloaderStore(os.path.join(workdir, "c.sqlite3"), clock=clock)
    media_id = store.upsert_media(source="youtube", source_id="vid", url=YT_URL,
                                  title="t", author="a", duration_s=1, thumbnail_url="")
    store.create_job(job_id="job1", media_id=media_id, kind="video", quality="720", ip_hash="h")
    target = Path(workdir) / "vid.mp4"
    target.write_bytes(b"data")
    store.update_job("job1", status="done", file_path=str(target), file_size=4,
                     expires_at=int(clock()) + 3600)

    manager = DownloadManager(store, {}, DownloaderSettings(download_dir=workdir), clock=clock)
    clock.now += 3601  # the file has now outlived its TTL
    manager._cleanup_once()

    assert not target.exists()
    assert store.get_job("job1")["status"] == "expired"
    store.close()


def test_restart_marks_incomplete_jobs_failed():
    store = DownloaderStore(os.path.join(fresh_dir(), "restart.sqlite3"))
    media_id = store.upsert_media(source="youtube", source_id="vid", url=YT_URL,
                                  title="t", author="a", duration_s=1, thumbnail_url="")
    store.create_job(job_id="queued", media_id=media_id, kind="video", quality="720", ip_hash="h")
    store.fail_interrupted_jobs()
    assert store.get_job("queued")["status"] == "failed"
    assert store.get_job("queued")["error"] == "interrupted"
    store.close()


def test_expired_file_download_returns_410():
    client = make_client({"youtube": FakeBackend(media=yt_media())})
    with client:
        job_id = client.post(
            "/dl/jobs", json={"url": YT_URL, "kind": "video", "quality": "720"}
        ).json()["id"]
        drain_events(client, job_id)
        store = client.app.state.downloader._store
        store.update_job(job_id, status="expired", file_path=None)
        assert client.get(f"/dl/jobs/{job_id}/file").status_code == 410


# --- thumbnail proxy --------------------------------------------------------------

def test_thumbnail_is_proxied_through_the_api():
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=png, headers={"content-type": "image/png"})

    client = make_client({"youtube": FakeBackend(media=yt_media())},
                         thumbnail_transport=httpx.MockTransport(handler))
    media_id = client.post("/dl/info", json={"url": YT_URL}).json()["media_id"]
    response = client.get(f"/dl/media/{media_id}/thumbnail")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == png
