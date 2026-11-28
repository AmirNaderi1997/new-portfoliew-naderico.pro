"""Speech proxy contract and persistent quota tests."""
import base64
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def client(tmp_path, handler, **overrides):
    settings = replace(
        Settings(jarvis_api_key="test-key"),
        art_db_path=str(tmp_path / "art.sqlite3"),
        image_db_path=str(tmp_path / "image.sqlite3"),
        speech_db_path=str(tmp_path / "speech.sqlite3"),
        **overrides,
    )
    def guarded(request):
        if request.method == "GET" and request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": []})
        return handler(request)
    return TestClient(create_app(settings, transport=httpx.MockTransport(guarded)))


def test_synthesis_uses_selected_voice_and_returns_audio(tmp_path):
    audio = base64.b64encode(b"RIFFexample").decode()

    def upstream(request):
        assert request.url.path == "/v1/audio/speech"
        assert request.headers["authorization"] == "Bearer test-key"
        payload = request.read().decode()
        assert '"voice":"Aanya"' in payload
        assert '"input":"سلام"' in payload
        return httpx.Response(200, content=b"RIFFexample", headers={"content-type": "audio/wav"})

    response = client(tmp_path, upstream).post(
        "/speech/synthesize", json={"text": "سلام", "voice": "Sulafat"},
    )
    assert response.status_code == 200
    assert response.json() == {"audioBase64": audio, "mediaType": "audio/wav"}


@pytest.mark.parametrize("voice,locale,style", [
    ("Sulafat", "Persian", "intimate"),
    ("Vindemiatrix", "Persian", "intimate"),
    ("Charon", "Persian", "formal"),
    ("Orus", "Persian", "formal"),
    ("Achernar", "English", "intimate"),
    ("Rasalgethi", "English", "formal"),
])
def test_all_voices_keep_their_language_and_style(tmp_path, voice, locale, style):
    import json

    def upstream(request):
        payload = json.loads(request.content)
        assert payload["voice"] == Settings().jarvis_voice_map[voice]
        assert f"exact {locale} text" in payload["instructions"]
        assert f"very {style}" in payload["instructions"]
        return httpx.Response(200, content=b"RIFFexample", headers={"content-type": "audio/wav"})

    response = client(tmp_path, upstream).post(
        "/speech/synthesize", json={"text": "سلام" if locale == "Persian" else "Hello", "voice": voice},
    )
    assert response.status_code == 200


def test_transcription_sends_audio_and_language(tmp_path):
    audio = base64.b64encode(b"audio input").decode()

    def upstream(request):
        assert request.url.path == "/v1/audio/transcriptions"
        assert request.headers["authorization"] == "Bearer test-key"
        assert request.headers["content-type"].startswith("multipart/form-data")
        assert b'STT_AVEVOICE' in request.content
        assert b'audio input' in request.content
        assert b'name="language"' in request.content
        return httpx.Response(200, json={"text": "سلام"})

    response = client(tmp_path, upstream).post(
        "/speech/transcribe",
        json={"audioBase64": audio, "mediaType": "audio/webm", "language": "fa"},
    )
    assert response.status_code == 200
    assert response.json() == {"text": "سلام"}


def test_invalid_audio_and_voice_do_not_call_provider(tmp_path):
    def upstream(_request):
        raise AssertionError("invalid input reached provider")

    app = client(tmp_path, upstream)
    assert app.post("/speech/synthesize", json={"text": "hi", "voice": "unknown"}).status_code == 422
    assert app.post("/speech/transcribe", json={"audioBase64": "bad!", "mediaType": "audio/webm"}).status_code == 422


def test_speech_quota_persists_across_app_restart(tmp_path):
    audio = base64.b64encode(b"RIFFexample").decode()
    calls = 0

    def upstream(_request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"RIFFexample", headers={"content-type": "audio/wav"})

    first = client(tmp_path, upstream, speech_global_daily_cap=1)
    assert first.post("/speech/synthesize", json={"text": "hello", "voice": "Achernar"}).status_code == 200
    second = client(tmp_path, upstream, speech_global_daily_cap=1)
    response = second.post("/speech/synthesize", json={"text": "hello", "voice": "Achernar"})
    assert response.status_code == 429
    assert response.headers["retry-after"]
    assert calls == 1


def test_provider_error_is_redacted(tmp_path):
    def upstream(_request):
        return httpx.Response(403, json={"error": {"code": "INSUFFICIENT_SCOPE", "secret": "private"}})

    response = client(tmp_path, upstream).post(
        "/speech/synthesize", json={"text": "hello", "voice": "Achernar"},
    )
    assert response.status_code == 503
    assert "private" not in response.text
