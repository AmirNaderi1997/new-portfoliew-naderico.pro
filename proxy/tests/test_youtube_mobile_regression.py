from pathlib import Path
import pytest
import yt_dlp
from app.downloader.backends import YtDlpBackend
from app.downloader.config import DownloaderSettings
from app.downloader.detect import detect
from tests.test_downloader import make_client, drain_events

@pytest.mark.parametrize("url", [
    "https://youtu.be/M1GJI57YO8s",
    "https://youtu.be/M1GJI57YO8s?si=mobileShare",
    "https://m.youtube.com/watch?v=M1GJI57YO8s&feature=shared",
    "https://youtube.com/shorts/M1GJI57YO8s?feature=share",
])
def test_mobile_share_links_normalize(url):
    assert detect(url).normalized_url == "https://www.youtube.com/watch?v=M1GJI57YO8s"

@pytest.mark.parametrize("height", [144, 240, 360, 720])
def test_video_options_include_low_resolution_clips(monkeypatch, height):
    backend = YtDlpBackend(DownloaderSettings())
    monkeypatch.setattr(backend, "_extract", lambda *a, **kw: {
        "title": "Clip", "duration": 19, "formats": [{"height": height}]})
    formats = backend.probe(detect("https://youtu.be/jNQXAC9IVRw")).formats
    video = [f for f in formats if f.kind == "video"]
    assert video
    assert video[0].quality == str(height)
    assert all(int(f.quality) <= height for f in video)

def test_low_resolution_mobile_job_is_accepted(monkeypatch):
    backend = YtDlpBackend(DownloaderSettings())
    def extract(url, *, download, opts=None):
        if not download:
            return {"title": "Clip", "duration": 19, "formats": [{"height": 240}]}
        folder = Path(opts["outtmpl"]).parent
        output = folder / "jNQXAC9IVRw.mp4"
        output.write_bytes(b"video")
        return {"requested_downloads": [{"filepath": str(output)}]}
    monkeypatch.setattr(backend, "_extract", extract)
    with make_client({"youtube": backend}) as client:
        response = client.post("/dl/jobs", json={
            "url": "https://youtu.be/jNQXAC9IVRw?si=share",
            "kind": "video", "quality": "240"})
        assert response.status_code == 200
        assert drain_events(client, response.json()["id"])[-1]["status"] == "done"

def test_mp4_selection_prefers_h264_over_av1(monkeypatch, tmp_path):
    backend = YtDlpBackend(DownloaderSettings())
    captured = {}
    def extract(url, *, download, opts):
        captured.update(opts)
        output = tmp_path / "M1GJI57YO8s.mp4"
        output.write_bytes(b"video")
        return {"requested_downloads": [{"filepath": str(output)}]}
    monkeypatch.setattr(backend, "_extract", extract)
    backend.download(detect("https://youtu.be/M1GJI57YO8s"),
        kind="video", quality="720", dest_dir=tmp_path, progress=lambda *a: None)
    def selected_video(codec):
        fmts = [
            {"format_id": "av1", "url": "https://example.test/av1",
             "ext": "mp4", "vcodec": "av01.0.05M.08", "acodec": "none",
             "height": 720, "width": 1280, "tbr": 900},
            {"format_id": "aac", "url": "https://example.test/audio",
             "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
             "abr": 128},
        ]
        if codec:
            fmts.append({"format_id": "h264", "url": "https://example.test/h264",
                "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none",
                "height": 720, "width": 1280, "tbr": 800})
        with yt_dlp.YoutubeDL({
            "format": captured["format"], "format_sort": captured["format_sort"],
            "quiet": True, "no_warnings": True,
        }) as ydl:
            info = ydl.process_ie_result({
                "id": "test", "title": "Test", "formats": fmts}, download=False)
        return info["requested_formats"][0]["format_id"]
    assert selected_video(True) == "h264"
    assert selected_video(False) == "av1"
