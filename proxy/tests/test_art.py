"""Proxy tests. Jarvis is mocked with httpx.MockTransport, so no network and no key."""
import json
import base64
import os
import tempfile
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.director import DirectorError, extract_json_object, parse_art_params
from app.limits import LimitExceeded, SqliteRateLimiter
from app.main import create_app

SECRET = "sk-test-secret-value-1234567890"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9gF2sAAAAASUVORK5CYII=")

VALID_ART = {
    "title_en": "Salt Wind",
    "title_fa": "باد نمکین",
    "palette": ["#264653", "#2a9d8f", "#e9c46a"],
    "background": "#0b1d26",
    "noise_scale": 0.004,
    "particle_count": 1500,
    "speed": 2.5,
    "stroke": "line",
    "flow": "wind",
    "shapes": ["ring"],
    "seed": 4242,
    "extra_ignored": True,
}


class FakeClock:
    def __init__(self, now=1_700_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def responses_body(text: str) -> dict:
    return {
        "model": "GPT_6_LUNA",
        "choices": [{"message": {"content": text}}],
        "output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}],
    }


def fresh_db_path() -> str:
    return os.path.join(tempfile.mkdtemp(prefix="art-test-"), "art.sqlite3")


def make_client(handler, *, settings: Settings | None = None, clock=None) -> TestClient:
    settings = settings or Settings(jarvis_api_key=SECRET, global_daily_cap=1000)
    # Every client gets its own database so rate-limit state never leaks between tests.
    settings = replace(settings, art_db_path=fresh_db_path(), image_db_path=fresh_db_path(), speech_db_path=fresh_db_path())
    def guarded(request):
        if request.method == "GET" and request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": []})
        return handler(request)
    app = create_app(settings, transport=httpx.MockTransport(guarded), clock=clock)
    return TestClient(app)


def ok_handler(text: str):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == f"Bearer {SECRET}"
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(200, json=responses_body(text))

    return handler


def post_art(client, prompt="a calm desert at dusk", lang="en"):
    return client.post("/art", json={"prompt": prompt, "lang": lang, "mode": "director"})


def image_handler(request: httpx.Request) -> httpx.Response:
    assert request.url.path == "/v1/images/generations"
    assert request.headers["authorization"] == f"Bearer {SECRET}"
    body = json.loads(request.content)
    assert body["model"] == "GPT_IMAGE_2_5_SUNBURST"
    assert body["prompt"] == "storm over salt lake"
    assert body["n"] == 1 and body["output_format"] == "png"
    return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(PNG).decode()}]})

# --- director parsing -------------------------------------------------------------

def test_valid_json_becomes_art_params():
    art = parse_art_params(json.dumps(VALID_ART))
    assert art.title_fa == "باد نمکین"
    assert art.particle_count == 1500
    assert art.shapes == ["ring"]
    assert art.flow == "wind"


def test_fenced_json_with_prose_is_accepted():
    text = "Here you go:\n```json\n" + json.dumps(VALID_ART) + "\n```\nEnjoy!"
    assert parse_art_params(text).seed == 4242


def test_bad_json_is_rejected():
    with pytest.raises(DirectorError):
        extract_json_object('{"title_en": "oops"')


def test_no_object_is_rejected():
    with pytest.raises(DirectorError):
        extract_json_object("I cannot help with that.")


def test_out_of_range_values_fail_validation():
    bad = dict(VALID_ART, particle_count=999_999)
    with pytest.raises(DirectorError):
        parse_art_params(json.dumps(bad))


def test_invalid_hex_color_fails_validation():
    bad = dict(VALID_ART, background="navy")
    with pytest.raises(DirectorError):
        parse_art_params(json.dumps(bad))


def test_unknown_shape_fails_validation():
    bad = dict(VALID_ART, shapes=["triangle"])
    with pytest.raises(DirectorError):
        parse_art_params(json.dumps(bad))


def test_unknown_flow_fails_validation():
    bad = dict(VALID_ART, flow="spiral")
    with pytest.raises(DirectorError):
        parse_art_params(json.dumps(bad))


# --- endpoint ---------------------------------------------------------------------

def test_post_art_returns_validated_params_only():
    client = make_client(ok_handler(json.dumps(VALID_ART)))
    response = post_art(client)
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "director"
    assert body["art"]["title_en"] == "Salt Wind"
    assert "extra_ignored" not in body["art"]
    assert SECRET not in response.text


def test_post_image_returns_real_png_bytes_without_exposing_key():
    client = make_client(image_handler)
    response = client.post("/image", json={"prompt": "storm over salt lake"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "no-store"
    assert response.content == PNG
    assert SECRET.encode() not in response.content


def test_image_failure_never_returns_old_art_or_provider_details():
    client = make_client(lambda request: httpx.Response(403, json={
        "error": {"code": "forbidden", "message": SECRET},
    }))
    response = client.post("/image", json={"prompt": "storm over salt lake"})
    assert response.status_code == 503
    assert response.json()["detail"] == "Image generation is unavailable right now. Try again later."
    assert SECRET not in response.text


def test_invalid_image_payload_is_rejected():
    client = make_client(lambda request: httpx.Response(200, json={
        "outputs": [{"mediaType": "image/png", "data": "not an image"}],
    }))
    response = client.post("/image", json={"prompt": "storm over salt lake"})
    assert response.status_code == 503


def test_image_rate_limit_uses_separate_counter():
    client = make_client(image_handler, settings=Settings(
        jarvis_api_key=SECRET, image_rate_per_minute=2, global_daily_cap=1000,
    ))
    responses = [client.post("/image", json={"prompt": "storm over salt lake"}) for _ in range(3)]
    assert [response.status_code for response in responses] == [200, 200, 429]
    assert responses[-1].headers["retry-after"]


def test_bad_model_json_returns_generic_503():
    client = make_client(ok_handler("not json at all"))
    response = post_art(client)
    assert response.status_code == 503
    assert response.json()["detail"] == "The art generator is unavailable right now. Try again later."
    assert SECRET not in response.text


def test_upstream_error_hides_details():
    def handler(request):
        return httpx.Response(
            500, json={"error": {"code": "INTERNAL", "message": f"leaked {SECRET}"}}
        )

    client = make_client(handler)
    response = post_art(client)
    assert response.status_code == 503
    assert SECRET not in response.text
    assert "500" not in response.text
    assert "INTERNAL" not in response.text


def test_upstream_unreachable_returns_generic_503():
    def handler(request):
        raise httpx.ConnectError(f"connect failed {SECRET}")

    client = make_client(handler)
    response = post_art(client)
    assert response.status_code == 503
    assert SECRET not in response.text


def test_missing_key_never_calls_upstream():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=responses_body("{}"))

    client = make_client(handler, settings=Settings(jarvis_api_key="", global_daily_cap=1000))
    response = post_art(client)
    assert response.status_code == 503
    assert calls == []


def test_prompt_over_configured_length_is_rejected():
    client = make_client(ok_handler(json.dumps(VALID_ART)), settings=Settings(
        jarvis_api_key=SECRET, max_prompt_chars=20, global_daily_cap=1000))
    response = post_art(client, prompt="x" * 21)
    assert response.status_code == 422
    assert response.json()["detail"] == "Prompt is too long."


def test_unsupported_mode_is_rejected_by_schema():
    client = make_client(ok_handler(json.dumps(VALID_ART)))
    response = client.post("/art", json={"prompt": "hi", "lang": "en", "mode": "image"})
    assert response.status_code == 422


def test_rate_limit_per_minute_returns_429():
    client = make_client(ok_handler(json.dumps(VALID_ART)), settings=Settings(
        jarvis_api_key=SECRET, rate_per_minute=5, rate_per_day=30, global_daily_cap=1000),
        clock=FakeClock())
    statuses = [post_art(client).status_code for _ in range(6)]
    assert statuses == [200, 200, 200, 200, 200, 429]
    last = post_art(client)
    assert last.status_code == 429
    assert int(last.headers["Retry-After"]) >= 1


def test_rate_limit_per_day_returns_429(tmp_path):
    clock = FakeClock()
    limiter = SqliteRateLimiter(tmp_path / "a.sqlite3", per_minute=100, per_day=3,
                                global_daily_cap=100, clock=clock)
    for _ in range(3):
        limiter.check_and_record("1.2.3.4")
        clock.now += 61  # clear the minute window each time so only the day cap applies
    with pytest.raises(LimitExceeded) as info:
        limiter.check_and_record("1.2.3.4")
    assert info.value.scope == "day"
    assert info.value.retry_after > 0
    limiter.close()


def test_global_daily_cap_applies_across_ips(tmp_path):
    limiter = SqliteRateLimiter(tmp_path / "b.sqlite3", per_minute=100, per_day=100,
                                global_daily_cap=2, clock=FakeClock())
    limiter.check_and_record("10.0.0.1")
    limiter.check_and_record("10.0.0.2")
    with pytest.raises(LimitExceeded) as info:
        limiter.check_and_record("10.0.0.3")
    assert info.value.scope == "global"
    limiter.close()


def test_counters_survive_a_restart(tmp_path):
    path = tmp_path / "persist.sqlite3"
    clock = FakeClock()
    first = SqliteRateLimiter(path, per_minute=100, per_day=2, global_daily_cap=100, clock=clock)
    first.check_and_record("9.9.9.9")
    first.check_and_record("9.9.9.9")
    first.close()

    # A new process opening the same file must still see the day's usage.
    second = SqliteRateLimiter(path, per_minute=100, per_day=2, global_daily_cap=100, clock=clock)
    with pytest.raises(LimitExceeded) as info:
        second.check_and_record("9.9.9.9")
    assert info.value.scope == "day"
    second.close()


def test_rejected_requests_are_not_counted(tmp_path):
    clock = FakeClock()
    limiter = SqliteRateLimiter(tmp_path / "c.sqlite3", per_minute=1, per_day=100,
                                global_daily_cap=100, clock=clock)
    limiter.check_and_record("5.5.5.5")
    for _ in range(5):
        with pytest.raises(LimitExceeded):
            limiter.check_and_record("5.5.5.5")
    clock.now += 61
    limiter.check_and_record("5.5.5.5")  # only the one admitted request above was counted
    limiter.close()


def test_forwarded_for_is_trusted_only_when_enabled():
    handler = ok_handler(json.dumps(VALID_ART))
    trusted = make_client(handler, settings=Settings(
        jarvis_api_key=SECRET, rate_per_minute=1, trust_forwarded_for=True, global_daily_cap=1000),
        clock=FakeClock())
    headers_a = {"X-Forwarded-For": "203.0.113.5"}
    headers_b = {"X-Forwarded-For": "198.51.100.9"}
    assert trusted.post("/art", json={"prompt": "a", "lang": "en"}, headers=headers_a).status_code == 200
    # A different real client behind the same proxy is not throttled by the first one.
    assert trusted.post("/art", json={"prompt": "b", "lang": "en"}, headers=headers_b).status_code == 200
    # Spoofing a fresh header on the same socket must not reset the limit when trust is off.
    untrusted = make_client(handler, settings=Settings(
        jarvis_api_key=SECRET, rate_per_minute=1, trust_forwarded_for=False, global_daily_cap=1000),
        clock=FakeClock())
    assert untrusted.post("/art", json={"prompt": "a", "lang": "en"}, headers=headers_a).status_code == 200
    assert untrusted.post("/art", json={"prompt": "a", "lang": "en"}, headers=headers_b).status_code == 429


def test_cors_allows_site_and_localhost_only():
    client = make_client(ok_handler(json.dumps(VALID_ART)))
    allowed = client.options("/art", headers={
        "Origin": "https://amirnaderi1997.github.io",
        "Access-Control-Request-Method": "POST",
    })
    assert allowed.headers.get("access-control-allow-origin") == "https://amirnaderi1997.github.io"

    local = client.options("/art", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    assert local.headers.get("access-control-allow-origin") == "http://localhost:5173"

    denied = client.options("/art", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in denied.headers


def test_health_endpoint():
    client = make_client(ok_handler(json.dumps(VALID_ART)))
    assert client.get("/health").json() == {"status": "ok"}
