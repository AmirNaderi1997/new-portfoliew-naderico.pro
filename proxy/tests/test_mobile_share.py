import pytest
import requests
from app.downloader.router import _resolve_media
from app.downloader.detect import UnsupportedURL
from app.downloader.backends import BackendError, YtDlpBackend
from app.downloader.config import DownloaderSettings


@pytest.mark.parametrize("path", ["share/ABC123456", "share/reel/ABC123456", "share/p/ABC123456"])
@pytest.mark.parametrize("target", ["/reel/DfVCmQbOj4A/?igsh=abc", "https://example.org/reel/DfVCmQbOj4A/"])
def test_share(monkeypatch, path, target):
    def redirect(session, url, **kwargs):
        assert url == "https://www.instagram.com/" + path + "/"
        assert not kwargs["allow_redirects"]
        r = requests.Response()
        r.status_code = 302
        r.headers["Location"] = target
        r._content_consumed = True
        return r
    monkeypatch.setattr(requests.Session, "get", redirect)
    raw = "https://instagram.com/" + path + "/?igsh=test"
    if target.startswith("/"):
        assert _resolve_media(raw, "").source_id == "DfVCmQbOj4A"
    else:
        with pytest.raises(UnsupportedURL):
            _resolve_media(raw, "")


@pytest.mark.parametrize("status", ["is_live", "is_upcoming", "was_live"])
def test_recording(monkeypatch, status):
    backend = YtDlpBackend(DownloaderSettings())
    video = _resolve_media("https://youtube.com/live/M1GJI57YO8s?si=android", "")
    assert video.normalized_url == "https://www.youtube.com/watch?v=M1GJI57YO8s"
    monkeypatch.setattr(backend, "_extract", lambda *a, **k: {"live_status":status,"duration":62})
    if status == "was_live":
        assert backend.probe(video).duration_s == 62
    else:
        with pytest.raises(BackendError):
            backend.probe(video)


@pytest.mark.parametrize("path, reason", [
    ("youtube.com/playlist?list=x&si=secretToken", "YouTube playlist"),
    ("youtube.com/@secretToken", "YouTube channel"),
    ("instagram.com/secretToken/", "Instagram profile"),
    ("instagram.com/share/!secretToken/", "Instagram share"),
])
def test_rejection_reason_without_link(path, reason, caplog):
    from tests.test_downloader import make_client

    response = make_client({}).post("/dl/info", json={"url": "https://" + path})
    assert response.status_code == 422
    assert reason in caplog.text
    assert "secretToken" not in caplog.text
