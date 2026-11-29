"""Image route: real raster formats pass through, budget exhaustion is reported clearly."""
import base64
from dataclasses import replace

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 64
WEBP = b"RIFF\x40\x00\x00\x00WEBPVP8 " + b"\x00" * 64


def client(tmp_path, handler):
    settings = replace(
        Settings(jarvis_api_key="test-key"),
        art_db_path=str(tmp_path / "art.sqlite3"),
        image_db_path=str(tmp_path / "image.sqlite3"),
        speech_db_path=str(tmp_path / "speech.sqlite3"),
    )

    def guarded(request):
        if request.method == "GET" and request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": []})
        return handler(request)

    return TestClient(create_app(settings, transport=httpx.MockTransport(guarded)))


def b64_image(raw):
    return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(raw).decode()}]})


def generate(app):
    return app.post("/image", json={"prompt": "a calm teal ocean at dawn"})


def test_jpeg_from_the_model_is_served_as_jpeg(tmp_path):
    response = generate(client(tmp_path, lambda _request: b64_image(JPEG)))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == JPEG


def test_png_and_webp_keep_their_media_types(tmp_path):
    assert generate(client(tmp_path / "a", lambda _r: b64_image(PNG))).headers["content-type"] == "image/png"
    assert generate(client(tmp_path / "b", lambda _r: b64_image(WEBP))).headers["content-type"] == "image/webp"


def test_every_model_out_of_budget_is_reported_as_quota(tmp_path):
    calls = []

    def upstream(request):
        calls.append(request.url.path)
        return httpx.Response(402, json={"error": {"code": "Gateway.InsufficientTokens"}})

    response = generate(client(tmp_path, upstream))
    assert response.status_code == 503
    assert response.json()["code"] == "image_quota"
    assert response.headers["retry-after"]
    assert len(calls) == 2  # primary and fallback were both tried


def test_mixed_failures_are_not_blamed_on_budget(tmp_path):
    answers = iter([httpx.Response(402, json={"error": {"code": "Gateway.InsufficientTokens"}}),
                    httpx.Response(500, json={"error": {"code": "boom"}})])
    response = generate(client(tmp_path, lambda _r: next(answers)))
    assert response.status_code == 503
    assert "code" not in response.json()


def test_bytes_that_are_not_an_image_are_rejected(tmp_path):
    response = generate(client(tmp_path, lambda _r: b64_image(b"<html>not an image</html>")))
    assert response.status_code == 503
    assert "not an image" not in response.text
