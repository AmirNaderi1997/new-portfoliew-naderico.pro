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


def _transcribe(app, language="en"):
    audio = base64.b64encode(b"audio input").decode()
    return app.post("/speech/transcribe", json={"audioBase64": audio, "mediaType": "audio/webm", "language": language})


def test_transcription_prefers_arvan_whisper(tmp_path):
    def upstream(request):
        assert request.url.host == "api.arvancloudai.ir"
        assert request.url.path == "/v1/audio/transcriptions"
        assert request.headers["authorization"] == "Bearer arvan-key"
        assert b"Whisper-1" in request.content and b'name="language"' in request.content
        return httpx.Response(200, json={"text": "hello"})

    response = _transcribe(client(tmp_path, upstream, arvan_api_key="arvan-key"))
    assert response.status_code == 200
    assert response.json() == {"text": "hello"}


def test_transcription_falls_back_across_arvan_models_then_jarvis(tmp_path):
    seen = []

    def upstream(request):
        model = next(m for m in ("Whisper-1", "GPT-4o-Transcribe", "STT_AVEVOICE") if m.encode() in request.content)
        seen.append((request.url.host, model))
        if request.url.host == "api.arvancloudai.ir":
            return httpx.Response(502, text="<html>bad gateway</html>")
        return httpx.Response(200, json={"text": "سلام"})

    response = _transcribe(client(tmp_path, upstream, arvan_api_key="arvan-key"), "fa")
    assert response.status_code == 200
    assert response.json() == {"text": "سلام"}
    assert seen == [("api.arvancloudai.ir", "Whisper-1"), ("api.arvancloudai.ir", "GPT-4o-Transcribe"),
                    ("api.jarvis.you", "STT_AVEVOICE")]


def test_rejected_upload_does_not_walk_the_fallback_chain(tmp_path):
    calls = 0

    def upstream(_request):
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"error": {"code": "invalid_file"}})

    assert _transcribe(client(tmp_path, upstream, arvan_api_key="arvan-key")).status_code == 503
    assert calls == 1


def test_silent_recording_reports_no_speech(tmp_path):
    def upstream(_request):
        return httpx.Response(200, json={"text": "  "})

    response = _transcribe(client(tmp_path, upstream, arvan_api_key="arvan-key"))
    assert response.status_code == 422
    assert response.json() == {"detail": "no_speech"}


def test_arvan_key_is_read_from_secret_file_without_panel_prefix(tmp_path, monkeypatch):
    secret = tmp_path / "arvan-api-key"
    secret.write_text("apikey 0000-test-uuid\n")
    monkeypatch.delenv("ARVAN_API_KEY", raising=False)
    monkeypatch.setenv("ARVAN_API_KEY_FILE", str(secret))
    settings = Settings.from_env()
    assert settings.arvan_api_key == "0000-test-uuid"
    assert settings.arvan_base_url == "https://api.arvancloudai.ir/v1"
    assert (settings.arvan_stt_model, settings.arvan_stt_fallback_model) == ("Whisper-1", "GPT-4o-Transcribe")


def test_whisper_silence_hallucination_is_reported_as_no_speech(tmp_path):
    def upstream(request):
        assert b"verbose_json" in request.content
        return httpx.Response(200, json={"text": "you", "segments": [{"no_speech_prob": 0.94, "avg_logprob": -0.5}]})

    response = _transcribe(client(tmp_path, upstream, arvan_api_key="arvan-key"))
    assert response.status_code == 422
    assert response.json() == {"detail": "no_speech"}


def test_whisper_speech_with_low_no_speech_probability_is_returned(tmp_path):
    def upstream(_request):
        return httpx.Response(200, json={"text": " Hello there ", "segments": [{"no_speech_prob": 0.02}]})

    response = _transcribe(client(tmp_path, upstream, arvan_api_key="arvan-key"))
    assert response.json() == {"text": "Hello there"}
