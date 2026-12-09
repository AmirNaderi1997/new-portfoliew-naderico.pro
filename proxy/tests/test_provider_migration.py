import base64
import json
from dataclasses import replace
from types import SimpleNamespace
import httpx
import pytest
from app.config import Settings
from app.speech import SynthesizeRequest, TranscribeRequest
from app.speech_routing import RoutedSpeechClient
from app.motion_config import MotionSettings
from app.motion_text import build_text_clients, build_html_clients
from app.jarvis_footage import JarvisFootageClient
from app.motion_footage import FootageTooExpensive, FootageAbandoned
from singbox_config import config_from_uri


def test_singbox_keeps_server_sni_and_websocket_host_separate():
    config = config_from_uri("vless://11111111-1111-4111-8111-111111111111@entry.example:443?type=ws&security=tls&sni=tls.example&host=web.example&path=%2Fstream&alpn=http%2F1.1")
    out = config["outbounds"][0]
    assert out["server"] == "entry.example"
    assert out["tls"]["server_name"] == "tls.example"
    assert out["tls"]["insecure"] is False
    assert out["transport"] == {"type": "ws", "path": "/stream", "headers": {"Host": "web.example"}}

@pytest.mark.parametrize("suffix", ["&insecure=1", "&allowInsecure=1"])
def test_singbox_rejects_disabled_tls_validation(suffix):
    with pytest.raises(ValueError):
        config_from_uri("vless://11111111-1111-4111-8111-111111111111@entry.example:443?type=ws&security=tls" + suffix)


def test_all_motion_roles_use_jarvis_without_avalai_key():
    settings = Settings(jarvis_api_key="jarvis-test")
    ms = MotionSettings()
    roles = build_text_clients(settings, ms)
    assert all(roles)
    for group in (*roles, build_html_clients(settings, ms)):
        assert all(c.provider == "jarvis" for c in group)


def test_avalai_replaces_sarovi_and_leads_every_motion_role():
    settings = Settings(jarvis_api_key="jarvis-test", avalai_api_key="avalai-test")
    ms = MotionSettings()
    for group in (*build_text_clients(settings, ms), build_html_clients(settings, ms)):
        assert group[0].provider == "avalai"
    assert [c.model for c in build_html_clients(settings, ms)] == ["claude-opus-5-5", "CLAUDE_OPUS_5_5"]
    assert Settings().avalai_base_url == "https://api.avalai.ir/v1"


def test_avalai_key_can_come_from_a_secret_file(tmp_path, monkeypatch):
    secret = tmp_path / "avalai"
    secret.write_text("aa-secret\n")
    monkeypatch.delenv("AVALAI_API_KEY", raising=False)
    monkeypatch.setenv("AVALAI_API_KEY_FILE", str(secret))
    assert Settings.from_env().avalai_api_key == "aa-secret"

@pytest.mark.asyncio
async def test_arvan_synthesis_and_jarvis_transcription_are_separate():
    requests = []
    def upstream(request):
        requests.append(request)
        if request.url.host == "voice.arvan.example":
            assert request.headers["authorization"] == "Bearer arvan-test"
            assert json.loads(request.content) == {"model": "voice-model", "input": "سلام", "voice": "female-fa", "response_format": "mp3"}
            return httpx.Response(200, content=b"ID3sample", headers={"content-type": "audio/mpeg"})
        assert request.url.host == "jarvis.example"
        assert request.headers["authorization"] == "Bearer jarvis-test"
        assert request.headers["content-type"].startswith("multipart/form-data")
        return httpx.Response(200, json={"text": "hello"})
    settings = Settings(jarvis_api_key="jarvis-test", jarvis_base_url="https://jarvis.example/v1",
        speech_provider="arvan", stt_provider="jarvis", arvan_api_key="arvan-test", arvan_base_url="https://voice.arvan.example/v1",
        arvan_tts_model="voice-model", arvan_voice_map={"Sulafat": "female-fa"})
    client = RoutedSpeechClient(settings, transport=httpx.MockTransport(upstream))
    assert (await client.synthesize(SynthesizeRequest(text="سلام", voice="Sulafat")))["mediaType"] == "audio/mpeg"
    assert await client.transcribe(TranscribeRequest(audioBase64=base64.b64encode(b"audio").decode(), mediaType="audio/wav")) == {"text": "hello"}
    assert len(requests) == 2

@pytest.mark.asyncio
async def test_jarvis_speech_is_used_until_arvan_selected():
    def upstream(request):
        assert request.url.host == "api.jarvis.you"
        assert request.url.path == "/v1/audio/speech"
        return httpx.Response(200, content=b"ID3audio", headers={"content-type": "audio/mpeg"})
    client = RoutedSpeechClient(Settings(jarvis_api_key="test"), transport=httpx.MockTransport(upstream))
    await client.synthesize(SynthesizeRequest(text="Hello", voice="Achernar"))

@pytest.mark.asyncio
async def test_video_requires_bounded_quote_and_never_submits_over_cap(monkeypatch):
    monkeypatch.setenv("JARVIS_FOOTAGE_MAX_TOKENS", "100")
    calls = []
    def upstream(request):
        calls.append(request.method)
        return httpx.Response(200, json={"jarvis": {"pricing": {"available": True, "meters": [{"operation": "video", "status": "bounded", "quotes": [{"durationSeconds": 5, "jarvisTokens": 101}]}]}}})
    client = JarvisFootageClient(api_key="test", base_url="https://jarvis.example/v1", model="test", transport=httpx.MockTransport(upstream))
    with pytest.raises(FootageTooExpensive):
        await client.film(SimpleNamespace(seconds=4), spec=SimpleNamespace(key="square"))
    assert calls == ["GET"]

@pytest.mark.asyncio
async def test_native_video_contract_and_same_origin_download(monkeypatch):
    monkeypatch.setenv("JARVIS_FOOTAGE_MAX_TOKENS", "100")
    calls = []
    def upstream(request):
        calls.append(str(request.url))
        if "/models/" in request.url.path:
            return httpx.Response(200, json={"jarvis": {"pricing": {"available": True, "meters": [{"operation": "video", "status": "bounded", "quotes": [{"durationSeconds": 5, "jarvisTokens": 99}]}]}}})
        if request.method == "POST":
            assert json.loads(request.content)["seconds"] == "5"
            assert request.headers["idempotency-key"]
            return httpx.Response(200, json={"id": "video_test", "status": "completed"})
        assert request.url.path == "/v1/videos/video_test/content"
        return httpx.Response(200, content=b"0000ftyp0000video", headers={"content-type": "video/mp4"})
    client = JarvisFootageClient(api_key="test", base_url="https://jarvis.example/v1", model="test", transport=httpx.MockTransport(upstream))
    video = await client.film(SimpleNamespace(seconds=4,prompt="lake",camera="still"), spec=SimpleNamespace(key="square"))
    assert video[4:8] == b"ftyp"
    assert len(calls) == 3
    assert all(url.startswith("https://jarvis.example/v1/") for url in calls)


def test_instagram_public_schema_preserves_photo_video_and_carousel():
    from app.downloader.instagram_public import post_node
    photo = {"pk": 1, "code": "photo", "media_type": 1,
             "image_versions2": {"candidates": [{"url": "https://cdn.example/1.jpg", "width": 1080, "height": 1080}]},
             "user": {"pk": 2, "username": "example"}, "caption": {"text": "caption"}}
    video = {**photo, "pk": 3, "code": "video", "media_type": 2, "video_duration": 12,
             "video_versions": [{"url": "https://cdn.example/1.mp4", "width": 1080}]}
    node = post_node({**photo, "media_type": 8, "carousel_media": [photo, video]})
    children = node["edge_sidecar_to_children"]["edges"]
    assert node["__typename"] == "GraphSidecar"
    assert children[0]["node"]["__typename"] == "GraphImage"
    assert children[1]["node"]["is_video"] is True
    assert children[1]["node"]["video_url"].endswith(".mp4")
    assert children[1]["node"]["video_duration"] == 12
