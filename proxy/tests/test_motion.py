"""Motion video tests: director parsing, the composition sanitizer, job lifecycle, rate
limits and process safety. Jarvis is mocked and the renderer is a fake, so nothing here needs
the network, Chrome, Node or ffmpeg."""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.jarvis import JarvisTextClient, NoCreditsError
from app.main import create_app
from app.motion import MotionStore, fail_code
from app.motion_categories import CLASSIFIER_PROMPT
from app.motion_config import MotionSettings
from app.motion_director import (
    CLASSIFIER_MAX_TOKENS, DirectorError, MotionDirector, extract_json_object, parse_motion_plan,
)
from app.motion_models import FORMATS, MotionRequest
from app.motion_prompt import EXAMPLE_HTML, SYSTEM_PROMPT, build_user_input
from app.motion_render import (
    RenderError, RenderJob, RenderResult, RenderTimeout, inject_runtime, run_process, solid_png, write_project,
)
from app.motion_text import build_text_clients
from app.motion_sanitize import MAX_COMPOSITION_BYTES, UnsafeComposition, sanitize_composition
from app.upstream import UpstreamError

REEL = FORMATS["reel"]
SECRET = "jarvis-secret-do-not-leak-1234567890"


def plan_json(html: str = EXAMPLE_HTML, **overrides) -> str:
    plan = {
        "title": "Stop scrolling",
        "concept": {"visual_metaphor": "attention becoming momentum", "motif": "a moving rule",
                    "palette_rationale": "warm coral contrasts with deep plum"},
        "scenes": [
            {"text": "Stop scrolling.", "start": 0, "duration": 3.4, "transition": "hard cut", "archetype": "stacked-words"},
            {"text": "3 seconds", "start": 3.4, "duration": 3.4, "transition": "push left", "archetype": "giant-numeral"},
            {"text": "Make every second count.", "start": 6.8, "duration": 3.2, "transition": "scale swap", "archetype": "colour-block"},
        ],
        "palette": ["#0d0b14", "#f5efe6", "#ff4d2e"],
        "fonts": ["Bebas Neue", "Inter", "Comic Sans"],
        "html": html,
    }
    plan.update(overrides)
    return json.dumps(plan)


# --- sanitizer --------------------------------------------------------------------


def test_example_composition_passes_and_is_normalised():
    html = sanitize_composition(EXAMPLE_HTML, FORMATS["post"], 8)
    assert "data-width='1080'" not in html.split("<div id='root'")[1].split(">")[0]
    root = re.search(r"<div id='root'[^>]*>", html).group(0)
    assert 'data-width="1080"' in root and 'data-height="1350"' in root
    assert 'data-duration="8"' in root and 'data-fps="30"' in root
    assert "data-composition-id='main'" in root


def test_vendored_gsap_script_and_fonts_link_are_stripped():
    html = EXAMPLE_HTML.replace("<style>", "<link rel='stylesheet' href='fonts.css'><script src='gsap.min.js'></script><style>", 1)
    cleaned = sanitize_composition(html, REEL, 10)
    assert "gsap.min.js" not in cleaned and "fonts.css" not in cleaned


def tamper(old: str, new: str) -> str:
    assert old in EXAMPLE_HTML
    return EXAMPLE_HTML.replace(old, new, 1)


UNSAFE = {
    "external script": tamper("<style>", "<script src='https://cdn.example.com/x.js'></script><style>"),
    "relative script": tamper("<style>", "<script src='evil.js'></script><style>"),
    "absolute url in text": tamper("Your feed, interrupted", "see https://example.com"),
    "scheme-relative img": tamper("</section>", "<img src='//evil.example/p.png'></section>"),
    "remote img": tamper("</section>", "<img src='http://evil.example/p.png'></section>"),
    "other local file": tamper("</section>", "<img src='../../etc/passwd'></section>"),
    "iframe": tamper("</section>", "<iframe src='background.png'></iframe></section>"),
    "embed": tamper("</section>", "<embed src='background.png'></section>"),
    "object": tamper("</section>", "<object data='background.png'></object></section>"),
    "form": tamper("</section>", "<form action='#'><input name='x'></form></section>"),
    "video tag": tamper("</section>", "<video src='background.png'></video></section>"),
    "base tag": tamper("<style>", "<base href='/'><style>"),
    "meta refresh": tamper("<title>", "<meta http-equiv='refresh' content='0;url=x'><title>"),
    "inline handler": tamper("<h1 class='hook'>", "<h1 class='hook' onclick='1'>"),
    "javascript url": tamper("</section>", "<a href='javascript:alert(1)'>x</a></section>"),
    "data uri": tamper("</section>", "<img src='data:image/png;base64,AAAA'></section>"),
    "css import": tamper("</style>", "@import 'x.css';</style>"),
    "css remote url": tamper("</style>", ".x{background:url(https://evil.example/a.png)}</style>"),
    "css unknown local url": tamper("</style>", ".x{background:url(secret.png)}</style>"),
    "css font-face": tamper("</style>", "@font-face{font-family:'X';src:local('x')}</style>"),
    "unshipped font": tamper("'Space Grotesk',sans-serif;letter-spacing", "'Roboto',sans-serif;letter-spacing"),
    "fetch": tamper("const counter", "fetch('/x');const counter"),
    "xhr": tamper("const counter", "new XMLHttpRequest();const counter"),
    "websocket": tamper("const counter", "new WebSocket('ws://x');const counter"),
    "sendBeacon": tamper("const counter", "navigator.sendBeacon('/x');const counter"),
    "worker": tamper("const counter", "new Worker('w.js');const counter"),
    "eval": tamper("const counter", "eval('1');const counter"),
    "Function ctor": tamper("const counter", "new Function('return 1')();const counter"),
    "constructor escape": tamper("const counter", "[].constructor.constructor('1')();const counter"),
    "dynamic window access": tamper("const counter", "window['fe'+'tch']('/x');const counter"),
    "src assignment": tamper("const counter", "document.body.src='x';const counter"),
    "setAttribute src": tamper("const counter", "document.body.setAttribute('src','x');const counter"),
    "createElement script": tamper("const counter", "document.createElement('script');const counter"),
    "new Image": tamper("const counter", "new Image();const counter"),
    "location": tamper("const counter", "location.href='x';const counter"),
    "localStorage": tamper("const counter", "localStorage.x=1;const counter"),
    "document.write": tamper("const counter", "document.write('x');const counter"),
    "dynamic import": tamper("const counter", "import('x');const counter"),
    "setTimeout": tamper("const counter", "setTimeout(()=>1,10);const counter"),
    "requestAnimationFrame": tamper("const counter", "requestAnimationFrame(()=>1);const counter"),
    "Date.now": tamper("const counter", "Date.now();const counter"),
    "performance.now": tamper("const counter", "performance.now();const counter"),
    "sub-composition": tamper("<section class='clip scene' id='s2'", "<section class='clip scene' id='s2' data-composition-src='x.html'"),
    "srcdoc": tamper("</section>", "<div srcdoc='x'></div></section>"),
    "wrong timeline id": tamper("__timelines['main']", "__timelines['other']"),
    "no timeline": tamper("window.__timelines['main'] = tl;", ""),
    "two roots": tamper("</section>\n</div>", "</section>\n</div><div data-composition-id='main'></div>"),
    "script before head": tamper("<head>", "<script>const f = fetch;</script><head>"),
    "decoy head in a comment": tamper("<head>", "<!-- <head> --><script>1</script><head>"),
    "not a document": "<div id='root' data-composition-id='main'></div><script>window.__timelines['main']=1</script>",
}


@pytest.mark.parametrize("name", sorted(UNSAFE))
def test_unsafe_compositions_are_rejected(name):
    with pytest.raises(UnsafeComposition):
        sanitize_composition(UNSAFE[name], REEL, 10)


def test_oversized_composition_is_rejected():
    padded = EXAMPLE_HTML.replace("</body>", "<!--" + "x" * MAX_COMPOSITION_BYTES + "--></body>")
    with pytest.raises(UnsafeComposition, match="200 KB"):
        sanitize_composition(padded, REEL, 10)


def test_svg_namespace_urls_are_allowed():
    svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'><circle cx='5' cy='5' r='4'/></svg>"
    cleaned = sanitize_composition(tamper("</section>", svg + "</section>"), REEL, 10)
    assert "<circle" in cleaned


def test_prompt_vendors_the_skills_and_credits_the_source():
    assert "Apache License 2.0" in __import__("app.motion_prompt", fromlist=["x"]).__doc__
    assert "window.__timelines['main']" in SYSTEM_PROMPT and "data-composition-id" in SYSTEM_PROMPT
    assert "Vazirmatn" in SYSTEM_PROMPT and "NEVER set letter-spacing on Persian" in SYSTEM_PROMPT


def test_user_input_carries_format_safe_area_and_language():
    story = build_user_input(prompt="a coffee brand", lang="fa", spec=FORMATS["story"], duration=8, style="neon")
    assert "1080x1920" in story and "top 250 px" in story and "bottom 340 px" in story
    assert "Persian" in story and "neon" in story and "data-duration='8'" in story
    post = build_user_input(prompt="x y z", lang="en", spec=FORMATS["post"], duration=8, style="auto")
    assert "1080x1350" in post and "4:5" in post


# --- director parsing ---------------------------------------------------------------


def test_extract_json_tolerates_fences_and_prose():
    assert extract_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json_object('Sure! {"a": {"b": 2}} done') == {"a": {"b": 2}}


def test_extract_json_allows_raw_newlines_inside_strings():
    assert extract_json_object('{"html": "a\nb"}')["html"] == "a\nb"


@pytest.mark.parametrize("text", ["no json", "{not json}", "[1, 2]", ""])
def test_extract_json_rejects_garbage(text):
    with pytest.raises(DirectorError):
        extract_json_object(text)


def test_parse_plan_validates_and_filters_fonts():
    plan = parse_motion_plan(plan_json(), REEL, 10)
    assert plan.title == "Stop scrolling"
    assert plan.fonts == ["Bebas Neue", "Inter"]
    assert plan.background_image_prompt is None
    assert 'data-duration="10"' in plan.html


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": ""},
        {"scenes": []},
        {"palette": ["#fff", "#000", "#123456"]},
        {"palette": ["#112233"]},
        {"html": "short"},
    ],
)
def test_parse_plan_rejects_invalid_shapes(overrides):
    with pytest.raises(DirectorError):
        parse_motion_plan(plan_json(**overrides), REEL, 10)


def test_parse_plan_rejects_unsafe_html_without_echoing_it():
    bad = tamper("const counter", "fetch('https://evil.example');const counter")
    with pytest.raises(DirectorError) as excinfo:
        parse_motion_plan(plan_json(bad), REEL, 10)
    assert "evil.example" not in str(excinfo.value)


class ScriptedText:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    async def generate(self, *, system, user, max_tokens):
        self.calls.append((system, user, max_tokens))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_director_falls_back_when_primary_is_unusable():
    primary = ScriptedText("this is not json")
    fallback = ScriptedText(plan_json())
    director = MotionDirector(primary, fallback)
    plan = asyncio.run(director.direct(prompt="a bakery", lang="en", spec=REEL, duration=10, style="auto", category="product_promo"))
    assert plan.title == "Stop scrolling" and len(primary.calls) == 1 and len(fallback.calls) == 1


def test_director_falls_back_on_upstream_error_and_raises_when_both_fail():
    director = MotionDirector(ScriptedText(UpstreamError("x")), ScriptedText(UpstreamError("y")))
    with pytest.raises(UpstreamError):
        asyncio.run(director.direct(prompt="a bakery", lang="en", spec=REEL, duration=10, style="auto", category="product_promo"))


@pytest.mark.parametrize("direction_answer", [
    json.dumps({"visual_metaphor": "idea becomes a frame", "motif": "a moving dot",
                "palette_rationale": "warm coral on plum", "visual_mode": "product",
                "camera_motion": "track", "beats": ["idea spark", "wireframe", "product view"]}),
    UpstreamError("gateway unavailable"),
])
def test_jarvis_opus_directs_briefly_and_next_model_writes_full_composition(direction_answer):
    from app.motion_director import OPUS_DIRECTION_MAX_TOKENS

    bounded_storyboard = json.dumps({key: value for key, value in json.loads(plan_json()).items() if key != "html"})
    opus = (ScriptedText(direction_answer, bounded_storyboard)
            if isinstance(direction_answer, str) else ScriptedText(direction_answer))
    opus.provider, opus.model = "jarvis", "CLAUDE_OPUS_5_5"
    sonnet = ScriptedText(bounded_storyboard)
    sonnet.provider, sonnet.model = "jarvis", "CLAUDE_SONNET_5_5"
    director = MotionDirector(opus, sonnet)

    plan = asyncio.run(director.direct(prompt="An idea becomes a digital product", lang="en",
                                       spec=REEL, duration=10, style="auto", category="product_promo"))

    assert plan.title == "Stop scrolling"
    assert len(opus.calls) == 2 and opus.calls[0][2] == OPUS_DIRECTION_MAX_TOKENS
    if isinstance(direction_answer, str):
        assert len(sonnet.calls) == 0 and opus.calls[1][2] == 3000
        assert "idea spark" in opus.calls[1][1]
    else:
        assert len(sonnet.calls) == 1 and sonnet.calls[0][2] == 3000
    if isinstance(direction_answer, str):
        assert plan.concept.visual_mode == "product" and plan.concept.camera_motion == "track"
        assert plan.concept.beats == ["idea spark", "wireframe", "product view"]


@pytest.mark.parametrize("provider,model", [
    ("jarvis", "CLAUDE_SONNET_5_5"),
    ("avalai", "anthropic/claude-sonnet-5"),
])
def test_provider_composition_uses_validated_storyboard_then_local_html(provider, model):
    from app.motion_prompt import STORYBOARD_PROMPT

    complete = json.loads(plan_json())
    storyboard = {key: value for key, value in complete.items() if key != "html"}
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append(body)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(storyboard)}}]})

    client = JarvisTextClient(api_key=SECRET, base_url=f"https://{provider}.test/v1",
                              model=model, timeout=5, provider=provider,
                              transport=httpx.MockTransport(handler))
    plan = asyncio.run(MotionDirector(client).direct(prompt="a bakery", lang="en", spec=REEL,
                                                      duration=10, style="auto", category="product_promo"))
    assert plan.title == complete["title"] and plan.html.startswith("<!doctype html>")
    assert len(requests) == 1
    assert requests[0]["messages"][0]["content"] == STORYBOARD_PROMPT
    assert '"html"' not in requests[0]["messages"][1]["content"]
    assert requests[0]["max_tokens"] == 3000


def test_avalai_repair_sends_storyboard_without_html_document():
    complete = json.loads(plan_json())
    storyboard = {key: value for key, value in complete.items() if key != "html"}
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps(storyboard),
        }}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://avalai.test/v1",
                              model="anthropic/claude-sonnet-5", timeout=5, provider="avalai",
                              transport=httpx.MockTransport(handler))
    director = MotionDirector(client)
    original = asyncio.run(director.direct(prompt="a bakery", lang="en", spec=REEL,
                                           duration=10, style="auto", category="product_promo"))
    repaired = asyncio.run(director.repair(previous=original, problems=["content_overlap: scene 1"],
                                           spec=REEL, duration=10))
    assert len(requests) == 2 and repaired.html.startswith("<!doctype html>")
    assert requests[1]["messages"][0]["content"] == requests[0]["messages"][0]["content"]
    assert '"html"' not in requests[1]["messages"][1]["content"]
    assert "content_overlap" in requests[1]["messages"][1]["content"]
    assert requests[1]["max_tokens"] == 3000


def test_avalai_storyboard_normalizes_descriptive_enums_and_narration_list():
    complete = json.loads(plan_json())
    storyboard = {key: value for key, value in complete.items() if key != "html"}
    storyboard["concept"].update({"visual_mode": "misty mountain landscape",
                                 "camera_motion": "slow drifting camera",
                                 "beats": "One continuous visual journey"})
    storyboard["narration"] = [{"text": "Stop scrolling.", "start": 0.3, "end": 2.6}]

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps(storyboard),
        }}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://avalai.test/v1",
                              model="anthropic/claude-sonnet-5", timeout=5, provider="avalai",
                              transport=httpx.MockTransport(handler))
    plan = asyncio.run(MotionDirector(client)._run("English (en)", REEL, 10, narration_required=True))
    assert plan.concept.visual_mode == "landscape"
    assert plan.concept.camera_motion == "drift"
    assert plan.concept.beats == ["One continuous visual journey"]
    assert plan.narration is not None and plan.narration.lines[0].text == "Stop scrolling."
    assert plan.html.startswith("<!doctype html>")


def test_jarvis_repairs_one_schema_rejection_without_relaxing_validation():
    value = {key: val for key, val in json.loads(plan_json()).items() if key != "html"}
    invalid = json.loads(json.dumps(value))
    invalid['concept']['beats'] = {'unexpected': 'mapping'}
    client = ScriptedText(json.dumps(invalid), json.dumps(value))
    client.provider, client.model = 'jarvis', 'CLAUDE_OPUS_5_5'
    plan = asyncio.run(MotionDirector(client)._run('English (en)', REEL, 10))
    assert len(client.calls) == 2
    assert 'concept.beats:list_type' in client.calls[1][1]
    assert 'COMPLETE corrected JSON storyboard' in client.calls[1][1]
    assert client.calls[1][2] == 3000
    assert plan.concept.beats == []
    assert plan.html.startswith('<!doctype html>')


def test_jarvis_schema_repair_is_bounded_across_fallback_models():
    invalid = json.dumps({'title': 'Missing scenes and palette'})
    primary = ScriptedText(invalid, invalid)
    primary.provider, primary.model = 'jarvis', 'CLAUDE_OPUS_5_5'
    fallback = ScriptedText(invalid)
    fallback.provider, fallback.model = 'jarvis', 'CLAUDE_SONNET_5_5'
    with pytest.raises(DirectorError, match='storyboard failed validation'):
        asyncio.run(MotionDirector(primary, fallback)._run('English (en)', REEL, 10))
    assert len(primary.calls) == 2
    assert len(fallback.calls) == 1


def test_jarvis_upstream_failure_uses_fallback_without_schema_retry():
    value = {key: val for key, val in json.loads(plan_json()).items() if key != 'html'}
    primary = ScriptedText(UpstreamError('unavailable'))
    primary.provider, primary.model = 'jarvis', 'CLAUDE_OPUS_5_5'
    fallback = ScriptedText(json.dumps(value))
    fallback.provider, fallback.model = 'jarvis', 'CLAUDE_SONNET_5_5'
    asyncio.run(MotionDirector(primary, fallback)._run('English (en)', REEL, 10))
    assert len(primary.calls) == len(fallback.calls) == 1


def test_avalai_sonnet_repairs_one_rejected_storyboard_before_fallback():
    complete = json.loads(plan_json())
    storyboard = {key: value for key, value in complete.items() if key != "html"}
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        answer = {"title": "incomplete"} if len(requests) == 1 else storyboard
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps(answer),
        }}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://avalai.test/v1",
                              model="anthropic/claude-sonnet-5", timeout=5, provider="avalai",
                              transport=httpx.MockTransport(handler))
    plan = asyncio.run(MotionDirector(client)._run("English (en)", REEL, 10))
    assert plan.title == storyboard["title"]
    assert len(requests) == 2
    assert "storyboard failed validation" in requests[1]["messages"][1]["content"]
    assert '"html"' not in requests[1]["messages"][1]["content"]
    assert all(request["max_tokens"] == 3000 for request in requests)


def test_spoken_storyboard_retries_before_tts_when_scenes_cannot_fit_voice():
    from app.motion_director import spoken_storyboard_problem
    from app.motion_models import MotionPlan

    template = {key: value for key, value in json.loads(plan_json()).items() if key != "html"}

    def storyboard(count):
        result = dict(template)
        span = 15 / count
        result["scenes"] = [
            {"text": f"Tip {i + 1}", "start": round(i * span, 3), "duration": round(span, 3),
             "transition": "cut", "archetype": ("masked-text", "radial")[i % 2]}
            for i in range(count)
        ]
        result["narration"] = {"lines": [
            {"text": f"A short tip {i + 1}.", "start": round(i * span + .25, 3),
             "end": round((i + 1) * span - .4, 3)} for i in range(count)
        ]}
        return result

    assert "at most 4" in spoken_storyboard_problem(
        MotionPlan.model_validate({**storyboard(6), "html": " " * 200}), 15
    )
    assert not spoken_storyboard_problem(
        MotionPlan.model_validate({**storyboard(4), "html": " " * 200}), 15
    )
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        answer = storyboard(6 if len(calls) == 1 else 4)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps(answer),
        }}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://avalai.test/v1",
                              model="anthropic/claude-sonnet-5", timeout=5, provider="avalai",
                              transport=httpx.MockTransport(handler))
    plan = asyncio.run(MotionDirector(client)._run(
        "English (en)", REEL, 15, narration_required=True, speech_pacing=True,
    ))
    assert len(calls) == 2 and len(plan.scenes) == 4
    assert "at most 4" in calls[1]["messages"][1]["content"]


def test_spoken_storyboard_fits_short_scene_without_another_provider_call():
    from app.motion_director import spoken_storyboard_problem

    value = {key: val for key, val in json.loads(plan_json()).items() if key != "html"}
    value["scenes"] = [
        {"text": text, "start": start, "duration": span, "transition": "cut", "archetype": "radial"}
        for text, start, span in [("First idea", 0, 3.5), ("Second idea", 3.5, 4), ("Finish", 7.5, 2.5)]
    ]
    value["narration"] = {"lines": [
        {"text": text, "start": start + .2, "end": start + span - .2}
        for text, start, span in [("Keep the first idea.", 0, 3.5), ("Keep the second idea.", 3.5, 4), ("Keep this ending.", 7.5, 2.5)]
    ]}
    client = ScriptedText(json.dumps(value))
    client.provider, client.model = "avalai", "anthropic/claude-sonnet-5"
    plan = asyncio.run(MotionDirector(client)._run(
        "English (en)", REEL, 10, narration_required=True, speech_pacing=True,
    ))
    assert not spoken_storyboard_problem(plan, 10)
    assert [scene.text for scene in plan.scenes] == [scene["text"] for scene in value["scenes"]]
    assert [line.text for line in plan.narration.lines] == [line["text"] for line in value["narration"]["lines"]]
    assert abs(sum(scene.duration for scene in plan.scenes) - 10) < 1e-6
    for scene, line in zip(plan.scenes, plan.narration.lines):
        assert scene.start <= line.start < line.end <= scene.start + scene.duration


def test_local_storyboard_composer_builds_one_world_without_slide_templates():
    from app.motion_compose import compose_storyboard
    from app.motion_models import CreativeConcept, MotionPlan
    from app.motion_transitions import inject_transitions

    plan = MotionPlan.model_validate(json.loads(plan_json())).model_copy(update={
        "concept": CreativeConcept(
            visual_metaphor="Fog releases to reveal layered mountain ridges",
            motif="one ridge line travels through mist toward dawn",
            palette_rationale="muted atmospheric depth with one warm dawn accent",
            visual_mode="landscape",
            camera_motion="drift",
            beats=["fog moves", "ridges reveal", "dawn settles"],
        ),
    })
    document = compose_storyboard(plan, REEL, 10, lang="en")
    assert "id='world'" in document and "world-landscape" in document
    assert all(marker in document for marker in ("ridge-far", "ridge-mid", "ridge-near", "fog-a", "sun"))
    assert "01 /" not in document and "class='visual browser'" not in document and "mock-hero" not in document
    assert "tl.set('#world',{xPercent:-10,yPercent:7,scale:1.34},0)" in document
    assert "id='fog-curtain'" in document and "strokeDashoffset:" in document
    # A beat has a camera destination and scenery action before the next scene.
    assert document.count("tl.to('#world'") == len(plan.scenes)
    assert document.count("tl.to('#ridge-near',{xPercent:") == len(plan.scenes)
    assert "zone-low" not in document
    # HyperFrames owns clip visibility. Hide captions outside their scene windows
    # while preserving the canvases for the transition system.
    assert "visibility:hidden;opacity:0" in document
    assert "scene-tint" not in document
    assert "tl.fromTo('#s1 .safe',{autoAlpha:0},{autoAlpha:1,duration:.08,ease:'none'},0)" in document
    assert "tl.to('#s1 .safe',{autoAlpha:0,duration:.20,ease:'none'}" in document
    assert "tl.fromTo('#s2 .safe',{autoAlpha:0},{autoAlpha:1,duration:.08,ease:'none'},3.48)" in document
    assert "xPercent:-18,opacity:0" not in document
    assert "color:var(--fg)" in document and "text-shadow:" not in document
    assert "background:rgba(8,15,30,.82)" not in document
    assert "data-continuous-world='1'" in document
    assert "class='motion-mark'" in document
    parsed = parse_motion_plan(json.dumps({**json.loads(plan_json()), "html": document}), REEL, 10)
    # One continuous world uses object handoffs, never a full-frame clip wipe.
    handed = inject_transitions(parsed, 10)
    assert "/* motion-dynamic-handoffs */" in handed.html
    assert "#dynamic-focus" in handed.html
    assert " .canvas'" not in handed.html
    assert inject_transitions(handed, 10).html == handed.html
    assert handed._pre_injection_windows == [(scene.start, scene.duration) for scene in plan.scenes]


@pytest.mark.parametrize(("grammar", "marker"), [
    ("camera_bridge", "scale:.74,opacity:0"),
    ("object_morph", "borderRadius:'50%'"),
    ("match_move", "yPercent:20.0"),
    ("occlusion", "#dynamic-occluder"),
    ("spatial_handoff", "yPercent:36,scale:.54"),
])
def test_continuous_transition_grammars_have_distinct_world_handoffs(grammar, marker):
    from app.motion_compose import compose_storyboard
    from app.motion_models import MotionPlan
    from app.motion_transitions import inject_transitions

    value = json.loads(plan_json())
    value["concept"].update({"transition_grammar": grammar, "accent_effect": "pulse"})
    plan = MotionPlan.model_validate(value)
    composed = compose_storyboard(plan, REEL, 10, lang="en")
    delivered = inject_transitions(plan.model_copy(update={"html": composed}), 10)
    assert marker in delivered.html
    assert delivered.html.count("/* motion-dynamic-handoffs */") == 1
    assert "tl.to('#world'" in delivered.html
    assert "transition-flash" not in delivered.html
    assert delivered._pre_injection_windows == [(s.start, s.duration) for s in plan.scenes]


def test_storyboard_visual_actions_change_world_motion_without_rejecting_old_or_noisy_plans():
    from app.motion_compose import compose_storyboard
    from app.motion_creative import creative_problems
    from app.motion_models import MotionPlan

    base = json.loads(plan_json())
    base["concept"]["visual_mode"] = "landscape"
    base["scenes"][0]["visual_action"] = "travel"
    base["scenes"][0]["visual_symbol"] = "lamp"
    base["scenes"][1]["visual_action"] = "gather"
    base["scenes"][1]["visual_symbol"] = "moon"
    base["scenes"][2]["visual_action"] = ["untrusted", "value"]
    base["scenes"][2]["visual_symbol"] = "<script>"
    plan = MotionPlan.model_validate(base)
    assert [scene.visual_action for scene in plan.scenes] == ["travel", "gather", "auto"]
    assert [scene.visual_symbol for scene in plan.scenes] == ["lamp", "moon", "none"]
    directed = compose_storyboard(plan, REEL, 10, lang="en")
    assert "tl.to('#fog-a',{scaleX:.76,yPercent:-5" in directed
    assert directed.count("tl.to('#world'") == len(plan.scenes)
    assert "id='world'" in directed and "scene-tint" not in directed

    editorial = MotionPlan.model_validate({
        **base, "concept": {**base["concept"], "visual_mode": "editorial"}
    })
    editorial_doc = compose_storyboard(editorial, REEL, 10, lang="en")
    assert "tl.to('#editorial-arc'" in editorial_doc
    assert "tl.to('#node-a'" not in editorial_doc
    assert "id='symbol-1'" in editorial_doc and "id='symbol-2'" in editorial_doc
    assert "<script>" not in editorial_doc.replace("<script>const tl=", "")

    # A continuous-world plan must not pay for a storyboard repair merely
    # because all slide-transition fields are cuts.
    cut_scenes = [scene.model_copy(update={"transition": "cut"}) for scene in plan.scenes]
    cut_plan = plan.model_copy(update={"scenes": cut_scenes})
    cut_plan = cut_plan.model_copy(update={"html": compose_storyboard(cut_plan, REEL, 10, lang="en")})
    assert "transition_repeated" not in " ".join(creative_problems(cut_plan))


@pytest.mark.parametrize(("mechanism", "marker"), [
    ("spatial_journey", "class='journey-map'"),
    ("object_transformation", "id='morph-core'"),
    ("assembly", "id='assembly-core'"),
    ("editorial_choreography", "id='editorial-ghost'"),
    ("data_causality", "id='data-line'"),
])
def test_style_mechanisms_build_distinct_causal_worlds(mechanism, marker):
    from app.motion_compose import compose_storyboard
    from app.motion_models import MotionPlan

    value = json.loads(plan_json())
    value["concept"].update({
        "mechanism": mechanism, "surface": "warm_light", "spatial_topology": "diagonal",
        "graphic_language": "cut_paper", "camera_grammar": "reveal",
        "transition_grammar": "object_morph", "asset_strategy": "abstract",
    })
    document = compose_storyboard(MotionPlan.model_validate(value), REEL, 10, lang="en")
    assert marker in document
    assert f"data-style-mechanism='{mechanism}'" in document
    assert "surface-warm_light" in document and "topology-diagonal" in document
    if mechanism != "spatial_journey":
        assert "id='node-a'" not in document and "id='station-a'" not in document
    if mechanism == "assembly":
        assert "id='assembly-route-line'" in document
        assert "id='assembly-guides'" in document
        assert all(f"id='core-{part}'" in document for part in "abcd")
        assert "tl.fromTo('#core-a',{xPercent:-260,yPercent:-190" in document
        assert "tl.fromTo('#core-c',{xPercent:-260,yPercent:230" in document
        assert "tl.fromTo('#core-d',{xPercent:270,yPercent:230" in document
        assert "id='fragment-1'" not in document
        assert "id='symbol-1'" not in document  # no unrelated icon swaps in this grammar


def test_product_interaction_requires_authentic_assets_and_falls_back_to_assembly():
    from app.motion_compose import compose_storyboard
    from app.motion_models import MotionPlan

    value = json.loads(plan_json())
    value["concept"].update({"mechanism": "product_interaction", "asset_strategy": "abstract"})
    document = compose_storyboard(MotionPlan.model_validate(value), REEL, 10, lang="en")
    assert "data-style-mechanism='assembly'" in document
    assert "id='assembly-core'" in document and "fake-dashboard" not in document


def test_auto_direction_rotates_away_from_recent_style_but_explicit_style_is_stable():
    from app.motion_style import diversify_direction

    direction = {
        "mechanism": "assembly", "surface": "warm_light", "spatial_topology": "path",
        "graphic_language": "solid_geometric", "camera_grammar": "follow",
        "transition_grammar": "camera_bridge", "visual_mode": "abstract",
    }
    recent = [dict(direction) for _ in range(4)]
    varied = diversify_direction(direction, category="educational", prompt="three sleep tips",
                                  recent=recent, explicit_style=False)
    assert varied["mechanism"] != "assembly"
    assert diversify_direction(direction, category="educational", prompt="three sleep tips",
                                recent=recent, explicit_style=True) == direction


def test_auto_variety_preserves_explicit_assembly_action():
    from app.motion_style import diversify_direction

    direction = {
        "mechanism": "editorial_choreography", "surface": "warm_light",
        "spatial_topology": "diagonal", "camera_grammar": "locked_action",
        "transition_grammar": "match_move", "accent_effect": "slice",
    }
    brief = "Four coral modules assemble into one emblem; each piece joins the frame."
    for recent in ([], [{"mechanism": "assembly"} for _ in range(4)]):
        selected = diversify_direction(direction, category="general", prompt=brief,
                                       recent=recent, explicit_style=False)
        assert selected["mechanism"] == "assembly"
        assert selected["accent_effect"] == "assemble"


def test_opus_direction_recomposes_storyboard_in_selected_world():
    storyboard = {key: value for key, value in json.loads(plan_json()).items() if key != "html"}
    storyboard["concept"].update({"mechanism": "editorial_choreography", "visual_mode": "editorial"})
    direction = {
        "visual_metaphor": "four parts become one emblem", "motif": "modules enter one core",
        "palette_rationale": "warm paper and coral", "mechanism": "assembly",
        "visual_mode": "abstract", "beats": ["first module", "second module", "route", "complete emblem"],
    }
    opus = ScriptedText(json.dumps(direction), json.dumps(storyboard))
    opus.provider, opus.model = "jarvis", "CLAUDE_OPUS_5_5"
    sonnet = ScriptedText(json.dumps(storyboard))
    sonnet.provider, sonnet.model = "jarvis", "CLAUDE_SONNET_5_5"
    plan = asyncio.run(MotionDirector(opus, sonnet).direct(
        prompt="Four geometric modules assemble into one emblem", lang="en", spec=REEL,
        duration=10, style="auto", category="general",
    ))
    assert plan.concept.mechanism == "assembly"
    assert "data-style-mechanism='assembly'" in plan.html
    assert "id='assembly-core'" in plan.html
    assert "id='editorial-ghost'" not in plan.html


def test_first_auto_job_keeps_explicit_assembly_brief():
    storyboard = {key: value for key, value in json.loads(plan_json()).items() if key != "html"}
    storyboard["concept"].update({"mechanism": "editorial_choreography", "visual_mode": "abstract"})
    client = ScriptedText(json.dumps(storyboard))
    client.provider, client.model = "avalai", "anthropic/claude-sonnet-5"
    plan = asyncio.run(MotionDirector(client).direct(
        prompt="Four coral modules assemble into one emblem", lang="en", spec=REEL,
        duration=10, style="auto", category="general", recent_styles=[],
    ))
    assert plan.concept.mechanism == "assembly"
    assert "data-style-mechanism='assembly'" in plan.html


def test_silent_visual_brief_uses_object_led_world_without_headline_slides():
    from app.motion_transitions import inject_transitions

    storyboard = {key: value for key, value in json.loads(plan_json()).items() if key != "html"}
    storyboard["concept"].update({"mechanism": "assembly", "visual_mode": "abstract"})
    client = ScriptedText(json.dumps(storyboard))
    client.provider, client.model = "avalai", "anthropic/claude-sonnet-5"
    plan = asyncio.run(MotionDirector(client).direct(
        prompt="Four coral modules assemble into one emblem. No cards, page numbers, or text slides.",
        lang="en", spec=REEL, duration=10, style="auto", category="general",
    ))
    assert all(scene.text == "" for scene in plan.scenes)
    assert "class='surface-warm_light visual-only'" in plan.html
    assert "class='headline'" not in plan.html
    assert "width:150%;left:-25%" in plan.html
    assert "tl.set('#world',{xPercent:0,yPercent:0,scale:1.46},0)" in plan.html
    assert "tl.set('#core-a',{xPercent:40,yPercent:45,rotation:-25,scale:2.4,opacity:1},0)" in plan.html
    handed = inject_transitions(plan, 10)
    assert "/* motion-dynamic-handoffs */" in handed.html
    assert handed._pre_injection_windows == [(scene.start, scene.duration) for scene in plan.scenes]


def test_silent_brief_without_visual_only_request_keeps_scene_copy():
    storyboard = {key: value for key, value in json.loads(plan_json()).items() if key != "html"}
    client = ScriptedText(json.dumps(storyboard))
    client.provider, client.model = "avalai", "anthropic/claude-sonnet-5"
    plan = asyncio.run(MotionDirector(client).direct(
        prompt="Four coral modules assemble into one emblem", lang="en", spec=REEL,
        duration=10, style="auto", category="general",
    ))
    assert any(scene.text for scene in plan.scenes)
    assert "class='headline'" in plan.html


@pytest.mark.parametrize("mechanism", ["spatial_journey", "object_transformation", "assembly", "editorial_choreography", "data_causality"])
def test_visual_only_composition_does_not_leak_title_as_background_copy(mechanism):
    from app.motion_compose import compose_storyboard
    from app.motion_models import MotionPlan

    value = json.loads(plan_json())
    value["title"] = "UNREQUESTED TITLE"
    value["concept"].update({"mechanism": mechanism, "visual_mode": "typography"})
    for scene in value["scenes"]:
        scene["text"] = ""
    document = compose_storyboard(MotionPlan.model_validate(value), REEL, 10, lang="en")
    body = document.split("<body>", 1)[1].split("<script>", 1)[0]
    assert "UNREQUESTED TITLE" not in body
    assert "class='headline'" not in body


def test_avalai_first_auto_recomposes_with_recent_style_diversification():
    value = json.loads(plan_json())
    value["concept"].update({
        "mechanism": "assembly", "surface": "warm_light", "spatial_topology": "path",
        "graphic_language": "solid_geometric", "camera_grammar": "follow",
        "transition_grammar": "camera_bridge", "visual_mode": "abstract",
    })
    value.pop("html")
    client = ScriptedText(json.dumps(value))
    client.provider, client.model = "avalai", "anthropic/claude-sonnet-5"
    recent = [{key: str(value["concept"][key]) for key in (
        "mechanism", "surface", "spatial_topology", "graphic_language",
        "camera_grammar", "transition_grammar", "visual_mode",
    )}]

    plan = asyncio.run(MotionDirector(client).direct(
        prompt="three practical sleep tips", lang="en", spec=REEL, duration=10,
        style="auto", category="educational", recent_styles=recent,
    ))

    assert plan.concept.mechanism != "assembly"
    assert f"data-style-mechanism='{plan.concept.mechanism}'" in plan.html


def test_recent_style_history_uses_successful_jobs_only(tmp_path):
    store = MotionStore(tmp_path / "motion.sqlite3")
    request = MotionRequest(prompt="a motion test")
    store.create_job(job_id="a" * 32, request=request, duration=10, ip_hash="one")
    store.update_job("a" * 32, style_fingerprint='{"mechanism":"assembly"}')
    store.create_job(job_id="b" * 32, request=request, duration=10, ip_hash="two")
    store.update_job("b" * 32, status="done", style_fingerprint='{"mechanism":"object_transformation"}')
    assert store.recent_style_fingerprints() == [{"mechanism": "object_transformation"}]
    store.close()


def test_jarvis_storyboard_must_validate_before_composition(monkeypatch):
    requests = []

    def reject_invalid_composition(*args, **kwargs):
        pytest.fail('A rejected storyboard must never reach composition')

    monkeypatch.setattr('app.motion_director.compose_storyboard', reject_invalid_composition)

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": '{"title":"only"}'}}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://jarvis.test/v1",
                              model="CLAUDE_SONNET_5_5", timeout=5,
                              transport=httpx.MockTransport(handler))
    with pytest.raises(DirectorError, match="storyboard failed validation"):
        asyncio.run(MotionDirector(client).direct(prompt="a bakery", lang="en", spec=REEL,
                                                   duration=10, style="auto", category="product_promo"))
    # One bounded schema repair is allowed; both invalid replies must be rejected.
    assert len(requests) == 2
    assert all(json.loads(request.content)['max_tokens'] == 3000 for request in requests)


# --- Jarvis text client --------------------------------------------------------------


def test_jarvis_text_client_request_and_errors():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hello"}}]})

    client = JarvisTextClient(
        api_key=SECRET, base_url="https://jarvis.test/v1", model="CLAUDE_OPUS_5_5", timeout=5,
        transport=httpx.MockTransport(handler),
    )
    assert asyncio.run(client.generate(system="s", user="u", max_tokens=99)) == "hello"
    assert seen["path"] == "/v1/chat/completions" and seen["auth"] == f"Bearer {SECRET}"
    assert seen["body"]["model"] == "CLAUDE_OPUS_5_5" and seen["body"]["max_tokens"] == 99

    failing = JarvisTextClient(
        api_key=SECRET, base_url="https://jarvis.test/v1", model="m", timeout=5,
        transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"error": {"message": SECRET}})),
    )
    with pytest.raises(UpstreamError) as excinfo:
        asyncio.run(failing.generate(system="s", user="u", max_tokens=1))
    assert SECRET not in str(excinfo.value)
    with pytest.raises(UpstreamError):
        asyncio.run(JarvisTextClient(api_key="", base_url="x", model="m", timeout=1).generate(system="", user="", max_tokens=1))


def test_jarvis_text_reports_truncated_empty_response_without_content():
    client = JarvisTextClient(api_key=SECRET, base_url="https://jarvis.test/v1",
                              model="CLAUDE_SONNET_5_5", timeout=5,
                              transport=httpx.MockTransport(lambda request: httpx.Response(200, json={
                                  "choices": [{"finish_reason": "length", "message": {"content": ""}}],
                                  "usage": {"completion_tokens": 123},
                              })))
    with pytest.raises(UpstreamError, match="output limit"):
        asyncio.run(client.generate(system="s", user="u", max_tokens=512))
    assert client.observations[0]["status"] == 200
    assert client.observations[0]["finish_reason"] == "length"
    assert client.observations[0]["response_shape"] == "str"
    assert client.observations[0]["content_chars"] == 0
    assert client.observations[0]["completion_tokens"] == 123
    assert SECRET not in str(client.observations)


def test_jarvis_text_retries_one_gateway_failure_and_keeps_other_errors_terminal(monkeypatch):
    async def no_wait(_seconds):
        pass

    monkeypatch.setattr("app.jarvis.asyncio.sleep", no_wait)
    attempts = []

    def transient(request: httpx.Request) -> httpx.Response:
        attempts.append(json.loads(request.content)["model"])
        if len(attempts) == 1:
            return httpx.Response(502, json={"error": {"code": "UNKNOWN"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ready"}}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://jarvis.test/v1", model="m", timeout=5,
                              transport=httpx.MockTransport(transient))
    assert asyncio.run(client.generate(system="s", user="u", max_tokens=1)) == "ready"
    assert attempts == ["m", "m"]

    attempts.clear()
    blocked = JarvisTextClient(api_key=SECRET, base_url="https://jarvis.test/v1", model="m", timeout=5,
                               transport=httpx.MockTransport(lambda request: (
                                   attempts.append("called") or httpx.Response(401))))
    with pytest.raises(UpstreamError):
        asyncio.run(blocked.generate(system="s", user="u", max_tokens=1))
    assert attempts == ["called"]


def test_jarvis_text_retries_one_connection_drop(monkeypatch):
    async def no_wait(_seconds):
        pass

    monkeypatch.setattr("app.jarvis.asyncio.sleep", no_wait)
    attempts = []

    def transient(_request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        if len(attempts) == 1:
            raise httpx.RemoteProtocolError("connection closed")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ready"}}]})

    client = JarvisTextClient(api_key=SECRET, base_url="https://jarvis.test/v1", model="m", timeout=5,
                              transport=httpx.MockTransport(transient))
    assert asyncio.run(client.generate(system="s", user="u", max_tokens=1)) == "ready"
    assert len(attempts) == 2


# --- text provider (Jarvis or AvalAI) ---------------------------------------------------


def text_settings(**kwargs):
    return Settings(jarvis_api_key="jarvis-key", jarvis_base_url="https://jarvis.test/v1",
                    avalai_api_key="avalai-key", avalai_base_url="https://avalai.test/v1", **kwargs)


def chain(clients):
    return [(c.provider, c._model) for c in clients]


def test_text_provider_puts_avalai_first_with_jarvis_behind_it():
    ms = MotionSettings()
    assert ms.text_provider == "avalai" and ms.text_providers == ("avalai", "jarvis")
    assert ms.director_models("avalai") == ("claude-opus-5-5", "claude-sonnet-5-5")
    assert ms.director_models("jarvis") == ("CLAUDE_OPUS_5_5", "CLAUDE_SONNET_5_5")
    director, classifier, reviewer = build_text_clients(text_settings(), ms)
    assert chain(director) == [("avalai", "claude-opus-5-5"), ("avalai", "claude-sonnet-5-5"),
                               ("jarvis", "CLAUDE_OPUS_5_5"), ("jarvis", "CLAUDE_SONNET_5_5")]
    assert chain(classifier)[:2] == [("avalai", "claude-haiku-5-5"), ("jarvis", "CLAUDE_6_5_HAIKU")]
    assert chain(reviewer)[:2] == [("avalai", "claude-sonnet-5-5"), ("jarvis", "CLAUDE_SONNET_5_5")]
    assert chain(classifier)[2:] == chain(director) and chain(reviewer)[2:] == chain(director)
    assert {c._base_url for c in director} == {"https://avalai.test/v1", "https://jarvis.test/v1"}


def test_jarvis_can_be_put_first_again(monkeypatch):
    monkeypatch.setenv("MOTION_TEXT_PROVIDER", "jarvis")
    ms = MotionSettings.from_env()
    assert ms.text_providers == ("jarvis", "avalai")
    director, _, _ = build_text_clients(text_settings(), ms)
    assert chain(director)[0] == ("jarvis", "CLAUDE_OPUS_5_5")
    assert chain(director)[-1] == ("avalai", "claude-sonnet-5-5")


def test_unknown_provider_value_keeps_avalai_first(monkeypatch):
    monkeypatch.setenv("MOTION_TEXT_PROVIDER", "retired-gateway")
    assert MotionSettings.from_env().text_providers == ("avalai", "jarvis")


def test_avalai_models_are_configurable_and_small_roles_can_be_disabled(monkeypatch):
    monkeypatch.setenv("AVALAI_MOTION_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("AVALAI_MOTION_FALLBACK_MODEL", "")
    monkeypatch.setenv("AVALAI_MOTION_CLASSIFIER_MODEL", "")
    monkeypatch.setenv("AVALAI_MOTION_REVIEWER_MODEL", "")
    ms = MotionSettings.from_env()
    director, classifier, reviewer = build_text_clients(Settings(avalai_api_key="k"), ms)
    assert chain(director) == [("avalai", "claude-sonnet-5-5")]
    assert chain(classifier) == chain(director) and chain(reviewer) == chain(director)


def test_jarvis_models_are_configurable_and_small_roles_can_be_disabled(monkeypatch):
    monkeypatch.setenv("JARVIS_MOTION_MODEL", "GPT_6_LUNA")
    monkeypatch.setenv("JARVIS_MOTION_FALLBACK_MODEL", "CLAUDE_SONNET_5_5")
    monkeypatch.setenv("JARVIS_MOTION_CLASSIFIER_MODEL", "")
    monkeypatch.setenv("JARVIS_MOTION_REVIEWER_MODEL", "")
    ms = MotionSettings.from_env()
    director, classifier, reviewer = build_text_clients(Settings(jarvis_api_key="k"), ms)
    assert chain(director)[0] == ("jarvis", "GPT_6_LUNA")
    assert chain(classifier) == chain(director) and chain(reviewer) == chain(director)


def test_a_provider_without_a_key_is_skipped():
    only_avalai = build_text_clients(Settings(avalai_api_key="k"), MotionSettings())
    assert all(c.provider == "avalai" for group in only_avalai for c in group) and all(only_avalai)
    only_jarvis = build_text_clients(Settings(jarvis_api_key="k"), MotionSettings())
    assert all(c.provider == "jarvis" for group in only_jarvis for c in group) and all(only_jarvis)
    assert build_text_clients(Settings(), MotionSettings()) == ([], [], [])


def test_402_skips_the_rest_of_that_provider_and_asks_the_other_one():
    """A spent key refuses every model it serves, so the chain jumps to the next provider."""
    spent = ScriptedText(NoCreditsError("jarvis"))
    spent.provider = "jarvis"
    sibling = ScriptedText(plan_json())
    sibling.provider = "jarvis"
    other = ScriptedText(plan_json())
    other.provider = "avalai"
    director = MotionDirector(spent, sibling, other)
    plan = asyncio.run(director.direct(prompt="a bakery", lang="en", spec=REEL, duration=10,
                                       style="auto", category="product_promo"))
    assert plan.title == "Stop scrolling"
    assert len(spent.calls) == 1 and sibling.calls == [] and len(other.calls) == 1


def test_a_plain_failure_still_tries_the_next_model_of_the_same_provider():
    primary = ScriptedText(UpstreamError("overloaded"))
    primary.provider = "jarvis"
    fallback = ScriptedText(plan_json())
    fallback.provider = "jarvis"
    director = MotionDirector(primary, fallback)
    plan = asyncio.run(director.direct(prompt="a bakery", lang="en", spec=REEL, duration=10,
                                       style="auto", category="product_promo"))
    assert plan.title == "Stop scrolling" and len(fallback.calls) == 1


def test_classifier_uses_its_own_chain_and_the_director_does_not():
    small = ScriptedText(json.dumps({"category": "quote", "confidence": 0.9, "reason": "a quotation"}))
    plan = ScriptedText(plan_json())
    director = MotionDirector(plan, classifier=[small])
    classification = asyncio.run(director.classify("a quote video", "en"))
    assert classification.category == "quote"
    assert len(small.calls) == 1 and plan.calls == []
    # A chatty small model needs room: a truncated answer is a parse failure, not a saving.
    assert small.calls[0][0] == CLASSIFIER_PROMPT
    assert small.calls[0][2] == CLASSIFIER_MAX_TOKENS and CLASSIFIER_MAX_TOKENS >= 2000


def test_classifier_trims_verbose_explanations_without_a_second_call():
    small = ScriptedText(json.dumps({
        "category": "general", "confidence": 0.8, "reason": "r" * 280,
        "audio": {"audio_mode": "speech", "language": "en", "voice_gender": "female",
                  "tone": "t" * 100, "subtitle_languages": ["en"], "reason": "a" * 280},
    }))
    classification = asyncio.run(MotionDirector(small, classifier=[small]).classify("a calm video", "en"))
    assert len(small.calls) == 1
    assert len(classification.reason) == 240
    assert classification.audio is not None
    assert len(classification.audio.tone) == 80 and len(classification.audio.reason) == 240


def test_translation_review_uses_its_own_chain_while_translating_does_not():
    from app.motion_translate import MotionLinguist, REVIEWER_PROMPT, TRANSLATOR_PROMPT

    translator = ScriptedText(json.dumps({"lines": ["سلام"], "protected_terms": []}))
    reviewer = ScriptedText(json.dumps({"back_translation": ["Hello"], "score": 0.95,
                                        "terms_preserved": True, "issues": []}))
    linguist = MotionLinguist([translator], reviewer=[reviewer])
    assert asyncio.run(linguist.translate(["Hello"], "en", "fa")).lines == ["سلام"]
    assert asyncio.run(linguist.review(["Hello"], ["سلام"], "en", "fa")).score == 0.95
    assert [c[0] for c in translator.calls] == [TRANSLATOR_PROMPT]
    assert [c[0] for c in reviewer.calls] == [REVIEWER_PROMPT]


def test_text_client_turns_402_into_a_no_credits_error_naming_its_provider():
    client = JarvisTextClient(
        api_key=SECRET, base_url="https://avalai.test/v1", model="anthropic/claude-opus-5.5", timeout=5,
        provider="avalai",
        transport=httpx.MockTransport(lambda r: httpx.Response(
            402, json={"error": {"code": "INSUFFICIENT_CREDITS", "message": SECRET}})),
    )
    with pytest.raises(NoCreditsError) as excinfo:
        asyncio.run(client.generate(system="s", user="u", max_tokens=1))
    assert excinfo.value.provider == "avalai" and SECRET not in str(excinfo.value)


def test_avalai_opus_runs_the_bounded_creative_direction_step():
    director, _, _ = build_text_clients(text_settings(), MotionSettings())
    assert MotionDirector(*director)._bounded_opus is True
    assert MotionDirector._is_jarvis_opus(director[0])


def test_motion_text_sends_no_reasoning_override_on_either_gateway():
    seen = []
    def handler(request):
        payload = json.loads(request.content)
        seen.append((request.url.host, payload.get("reasoning_effort")))
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})
    director, _, _ = build_text_clients(text_settings(), MotionSettings(), httpx.MockTransport(handler))
    for client in director:
        asyncio.run(client.generate(system="s", user="u", max_tokens=10))
    assert seen == [("avalai.test", None)] * 2 + [("jarvis.test", None)] * 2

# --- the per-video credit cap -------------------------------------------------------------


def _readings(*values):
    """A balance reader that returns each value in turn."""
    remaining = iter(values)

    async def read():
        return next(remaining)

    return read


def test_credit_budget_stops_the_video_once_its_allowance_is_spent():
    from app.motion_credits import CreditBudget, CreditLimitReached

    readings = iter([100, 95, 60, 39])  # opening, then before each paid call

    async def balance():
        return next(readings)

    budget = CreditBudget(60, balance)
    asyncio.run(budget.open())
    asyncio.run(budget.check("text"))  # 5 spent
    asyncio.run(budget.check("audio"))  # 40 spent
    with pytest.raises(CreditLimitReached):
        asyncio.run(budget.check("audio"))  # 61 spent: over the cap
    assert budget.spent == 61


def test_credit_budget_is_off_without_a_limit_or_a_readable_balance():
    from app.motion_credits import CreditBudget

    async def balance():
        return 10

    async def no_balance():
        return None

    uncapped = CreditBudget(0, balance)
    asyncio.run(uncapped.open())
    assert not uncapped.active
    asyncio.run(uncapped.check("text"))

    unreadable = CreditBudget(60, no_balance)
    asyncio.run(unreadable.open())
    assert not unreadable.active
    asyncio.run(unreadable.check("text"))


def test_a_reservation_released_when_the_call_settles_is_not_counted_as_spend():
    """The provider holds credits while a call runs (118 for one song) and gives back what the
    call did not use, so the dip while it is in flight must not fail the job."""
    from app.motion_credits import CreditBudget

    budget = CreditBudget(60, _readings(100, 50, 90, 95))
    asyncio.run(budget.open())
    asyncio.run(budget.check("audio"))  # the hold alone would read as 50 spent
    asyncio.run(budget.check("audio"))
    assert budget.spent == 10
    asyncio.run(budget.check("audio"))
    assert budget.spent == 5


def test_a_balance_above_the_opening_one_is_never_negative_spending():
    from app.motion_credits import CreditBudget

    budget = CreditBudget(60, _readings(100, 400))
    asyncio.run(budget.open())
    asyncio.run(budget.check("text"))
    assert budget.spent == 0


def test_the_budget_only_meters_calls_inside_its_own_job():
    from app.motion_credits import CreditBudget, CreditLimitReached, check_budget, reset_budget, use_budget

    readings = iter([100, 0])  # opening, then everything is spent

    async def balance():
        return next(readings)

    async def scenario():
        await check_budget("text")  # no budget set: nothing to meter
        budget = CreditBudget(60, balance)
        await budget.open()
        token = use_budget(budget)
        try:
            with pytest.raises(CreditLimitReached):
                await check_budget("text")
        finally:
            reset_budget(token)
        await check_budget("text")  # outside the job again

    asyncio.run(scenario())


def test_balance_reader_returns_none_rather_than_raising():
    from app.motion_credits import provider_balance_reader

    ok = provider_balance_reader(SECRET, "https://avalai.test/v1", httpx.MockTransport(
        lambda r: httpx.Response(200, json={"balance_credits": 2500})))
    assert asyncio.run(ok()) == 2500
    for response in (httpx.Response(500, text="boom"), httpx.Response(200, json={"nope": 1})):
        reader = provider_balance_reader(SECRET, "https://avalai.test/v1",
                                       httpx.MockTransport(lambda r, resp=response: resp))
        assert asyncio.run(reader()) is None
    assert asyncio.run(provider_balance_reader("", "https://avalai.test/v1")()) is None


def test_max_credits_per_video_defaults_to_500_and_is_configurable(monkeypatch):
    assert MotionSettings().max_credits_per_video == 500
    monkeypatch.setenv("MOTION_MAX_CREDITS_PER_VIDEO", "80")
    assert MotionSettings.from_env().max_credits_per_video == 80
    monkeypatch.setenv("MOTION_MAX_CREDITS_PER_VIDEO", "0")
    assert MotionSettings.from_env().max_credits_per_video == 0


# --- rendering helpers -----------------------------------------------------------------


def test_solid_png_is_a_valid_png():
    data = solid_png("#336699")
    assert data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB`\x82")


def test_project_is_written_with_vendored_runtime_and_no_remote_urls(tmp_path):
    html = sanitize_composition(EXAMPLE_HTML, REEL, 10)
    job = RenderJob("abc", html, REEL, 10, solid_png("#101010"), tmp_path, tmp_path / "out")
    project = write_project(job)
    page = (project / "index.html").read_text()
    assert "gsap.min.js" in page and "@font-face" in page and "Math.imul" in page
    assert (project / "gsap.min.js").stat().st_size > 50_000
    assert (project / "fonts" / "Vazirmatn-arabic.woff2").exists() and (project / "background.png").exists()
    assert not re.search(r"https?://", page.replace("http://www.w3.org", ""))
    assert page.index("<meta charset") < page.index("gsap.min.js") < page.index("<style>", page.index("gsap.min.js"))
    assert inject_runtime(html, REEL).count("<meta charset") == 1


def test_runtime_csp_comes_before_any_composition_markup():
    page = inject_runtime(sanitize_composition(EXAMPLE_HTML, REEL, 10), REEL)
    csp = page.index("Content-Security-Policy")
    assert "<script" not in page[:csp] and "<!--" not in page[:csp]
    with pytest.raises(RenderError):
        inject_runtime(EXAMPLE_HTML.replace("<head>", "<script>1</script><head>", 1), REEL)


def test_chrome_wrapper_blackholes_the_network():
    script = (Path(__file__).resolve().parents[1] / "app/motion_assets/chrome-offline.sh").read_text()
    assert "--host-resolver-rules=MAP * ~NOTFOUND" in script and "--proxy-server=http://127.0.0.1:9" in script


def test_default_render_scratch_uses_output_volume(tmp_path, monkeypatch):
    """A memory-backed /tmp is too small for HyperFrames' render preflight."""
    output = tmp_path / "motion"
    monkeypatch.setenv("MOTION_DIR", str(output))
    monkeypatch.delenv("MOTION_WORK_DIR", raising=False)
    settings = MotionSettings.from_env()
    assert Path(settings.work_dir) == output.with_name("motion-work")


def test_timeout_kills_the_whole_process_tree(tmp_path):
    marker = tmp_path / "child.pid"
    script = f"sleep 30 & echo $! > {marker}; wait"

    async def go():
        with pytest.raises(RenderTimeout):
            await run_process(["sh", "-c", script], cwd=tmp_path, env={"PATH": os.environ["PATH"]}, timeout=1.0)

    asyncio.run(go())
    pid = int(marker.read_text())
    time.sleep(0.3)
    stat = Path(f"/proc/{pid}/stat")
    if Path("/proc/self/stat").exists():
        # Linux: an orphan waits as a zombie until PID 1 reaps it; dead either way.
        try:
            assert stat.read_text().rsplit(")", 1)[1].split()[0] == "Z"
        except FileNotFoundError:
            pass
    else:
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)


def test_subprocess_env_has_no_secrets(tmp_path, monkeypatch):
    from app.motion_render import subprocess_env

    monkeypatch.setenv("JARVIS_API_KEY", SECRET)
    monkeypatch.setenv("AVALAI_API_KEY", SECRET)
    env = subprocess_env(MotionSettings(chrome_path="/bin/true"), tmp_path)
    assert SECRET not in json.dumps(env) and "JARVIS_API_KEY" not in env


# --- API: job lifecycle, limits, safety --------------------------------------------------------


class FakeRenderer:
    """Writes a real file where the MP4 would go; no Chrome, no ffmpeg."""

    def __init__(self, *, problems=None, error=None, delay=0.0):
        self.problems = list(problems or [])
        self.error = error
        self.delay = delay
        self.checked = []
        self.rendered = []
        self.running = 0
        self.max_running = 0

    async def check(self, job):
        self.checked.append(job.html)
        return self.problems.pop(0) if self.problems else []

    async def render(self, job, progress):
        self.running += 1
        self.max_running = max(self.max_running, self.running)
        try:
            self.rendered.append(job)
            progress(0.5)
            await asyncio.sleep(self.delay)
            if self.error:
                raise self.error
            job.out_dir.mkdir(parents=True, exist_ok=True)
            (job.out_dir / "video.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"v" * 2000)
            (job.out_dir / "poster.png").write_bytes(solid_png("#202020"))
            progress(1.0)
            return RenderResult(job.out_dir / "video.mp4", job.out_dir / "poster.png", 2012)
        finally:
            self.running -= 1


def make_client(*, texts=None, renderer=None, motion: MotionSettings | None = None, clock=None, image_ok=True, jarvis_key=SECRET):
    # Paths come from the autouse fixture in conftest.py; limits are the production defaults.
    ms = motion or replace(MotionSettings.from_env(), cleanup_interval_s=3600, audio_enabled=False)
    workdir = Path(ms.output_dir).parent
    settings = Settings(
        jarvis_api_key=jarvis_key, jarvis_base_url="https://jarvis.test/v1", trust_forwarded_for=True,
        art_db_path=str(workdir / "art.sqlite3"), image_db_path=str(workdir / "img.sqlite3"),
        speech_db_path=str(workdir / "speech.sqlite3"), chat_db_path=str(workdir / "chat.sqlite3"),
    )
    renderer = renderer or FakeRenderer()
    image_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        # Only image generation goes through the shared transport in these tests.
        image_calls.append(json.loads(request.content)["prompt"])
        import base64
        if not image_ok:
            return httpx.Response(500, json={"error": {"code": "BOOM"}})
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(solid_png("#445566")).decode()}]})

    app = create_app(
        settings,
        transport=httpx.MockTransport(handler),
        motion_settings=ms,
        motion_text_clients=texts if texts is not None else [ScriptedText(plan_json())],
        motion_renderer=renderer,
        clock=clock,
        downloader_backends={},
    )
    client = TestClient(app)
    client.renderer = renderer
    client.image_calls = image_calls
    client.ms = ms
    return client


def post(client, *, ip="203.0.113.5", **body):
    payload = {"prompt": "a launch video for a coffee brand", "lang": "en", "format": "reel", "duration": 10, "category": "product_promo", **body}
    return client.post("/motion", json=payload, headers={"X-Forwarded-For": ip})


def wait_for(client, job_id, *states, timeout=8.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = client.get(f"/motion/{job_id}").json()
        if data["status"] in states:
            return data
        time.sleep(0.05)
    raise AssertionError(f"job stuck at {data}")


def test_job_lifecycle_done_serves_video_and_poster():
    with make_client() as client:
        response = post(client)
        assert response.status_code == 202
        job = response.json()
        assert job["status"] == "queued" and re.fullmatch(r"[0-9a-f]{32}", job["id"])
        done = wait_for(client, job["id"], "done", "failed")
        assert done["status"] == "done" and done["progress"] == 1.0
        assert done["title"] == "Stop scrolling" and done["format"] == "reel" and done["duration"] == 10
        assert "prompt" not in done and "ip_hash" not in done

        video = client.get(f"/motion/{job['id']}/video.mp4")
        assert video.status_code == 200 and video.headers["content-type"] == "video/mp4"
        assert video.content.startswith(b"\x00\x00\x00\x18ftyp")
        ranged = client.get(f"/motion/{job['id']}/video.mp4", headers={"Range": "bytes=0-9"})
        assert ranged.status_code == 206 and len(ranged.content) == 10
        poster = client.get(f"/motion/{job['id']}/poster.png")
        assert poster.status_code == 200 and poster.content.startswith(b"\x89PNG")
        # The rendered job received a sanitised, normalised composition.
        rendered = client.renderer.rendered[0]
        assert rendered.spec.key == "reel" and rendered.duration == 10 and 'data-duration="10"' in rendered.html
        assert not Path(client.ms.work_dir).exists() or not any(Path(client.ms.work_dir).iterdir())


def test_progress_and_statuses_are_reported_while_rendering():
    with make_client(renderer=FakeRenderer(delay=0.6)) as client:
        job = post(client).json()
        seen = set()
        deadline = time.time() + 6
        while time.time() < deadline:
            data = client.get(f"/motion/{job['id']}").json()
            seen.add(data["status"])
            if data["status"] == "done":
                break
            time.sleep(0.02)
        assert {"rendering", "done"} <= seen
        assert 0 <= data["progress"] <= 1


def test_background_image_is_generated_with_the_image_client():
    with make_client(texts=[ScriptedText(plan_json(background_image_prompt="foggy neon alley at night"))]) as client:
        job = post(client).json()
        wait_for(client, job["id"], "done", "failed")
        assert len(client.image_calls) == 1 and client.image_calls[0].startswith("foggy neon alley at night")
        assert client.renderer.rendered[0].background_png.startswith(b"\x89PNG")


def test_failed_background_image_falls_back_to_a_flat_colour():
    with make_client(texts=[ScriptedText(plan_json(background_image_prompt="x" * 20))], image_ok=False) as client:
        job = post(client).json()
        assert wait_for(client, job["id"], "done", "failed")["status"] == "done"
        assert client.renderer.rendered[0].background_png == solid_png("#0d0b14")


def test_lint_problems_trigger_one_repair_then_render():
    repaired = plan_json(title="Repaired")
    text = ScriptedText(plan_json(), repaired)
    renderer = FakeRenderer(problems=[["gsap_css_transform_conflict: x"], []])
    with make_client(texts=[text], renderer=renderer) as client:
        job = post(client).json()
        done = wait_for(client, job["id"], "done", "failed")
        assert done["status"] == "done" and len(text.calls) == 2
        assert "gsap_css_transform_conflict" in text.calls[1][1]


def test_repair_sees_only_the_directors_own_composition():
    scenes = [
        {"text": "Stop scrolling.", "start": 0, "duration": 3.4, "transition": "cut", "archetype": "stacked-words"},
        {"text": "3 seconds", "start": 3.4, "duration": 3.4, "transition": "zoom-through", "archetype": "giant-numeral"},
        {"text": "Make every second count.", "start": 6.8, "duration": 3.2, "transition": "push-left", "archetype": "colour-block"},
    ]
    text = ScriptedText(plan_json(scenes=scenes), plan_json(scenes=scenes, title="Repaired"))
    renderer = FakeRenderer(problems=[["gsap_css_transform_conflict: x"], []])
    with make_client(texts=[text], renderer=renderer) as client:
        job = post(client).json()
        assert wait_for(client, job["id"], "done", "failed")["status"] == "done"
        # The injected handoff never reaches the model, and is written once on the repaired plan.
        assert "tl.to('#s1 .canvas'" not in text.calls[1][1]
        assert renderer.rendered[0].html.count("tl.to('#s1 .canvas'") == 1


def test_lint_repair_can_fix_new_problems_on_a_later_attempt():
    text = ScriptedText(plan_json(), plan_json(title="First repair"), plan_json(title="Second repair"))
    renderer = FakeRenderer(problems=[["scene_overlap: scene 2"], ["persian_split_word: scene 1"], []])
    with make_client(texts=[text], renderer=renderer) as client:
        job = post(client).json()
        done = wait_for(client, job["id"], "done", "failed")
        assert done["status"] == "done" and len(text.calls) == 3
        assert "scene_overlap" in text.calls[1][1]
        assert "persian_split_word" in text.calls[2][1]


def test_lint_failing_after_repair_fails_the_job_generically():
    text = ScriptedText(plan_json())
    renderer = FakeRenderer(problems=[["bad: one"], ["bad: still"], ["bad: still"], ["bad: still"]])
    with make_client(texts=[text], renderer=renderer) as client:
        job = post(client).json()
        failed = wait_for(client, job["id"], "done", "failed")
        assert failed["status"] == "failed" and failed["error"] == "failed" and renderer.rendered == []
        assert len(text.calls) == 4 and len(renderer.checked) == 4
        assert client.get(f"/motion/{job['id']}/video.mp4").status_code == 409


def test_render_failure_is_generic_and_leaks_nothing():
    renderer = FakeRenderer(error=RenderError(f"chrome crashed with key {SECRET} at /srv/secret/path"))
    with make_client(renderer=renderer) as client:
        job = post(client).json()
        failed = wait_for(client, job["id"], "done", "failed")
        assert failed["status"] == "failed" and failed["error"] == "failed"
        assert SECRET not in json.dumps(failed) and "/srv" not in json.dumps(failed)
        assert not (Path(client.ms.output_dir) / job["id"]).exists()


def test_render_timeout_is_reported_as_timeout_code():
    with make_client(renderer=FakeRenderer(error=RenderTimeout("ffmpeg timed out after 180s"))) as client:
        job = post(client).json()
        assert wait_for(client, job["id"], "failed")["error"] == "timeout"


def test_director_failure_is_unavailable_and_refunds_the_daily_slot():
    texts = [ScriptedText(UpstreamError("down")), ScriptedText(UpstreamError("down"))]
    with make_client(texts=texts) as client:
        for _ in range(5):
            job = post(client).json()
            assert wait_for(client, job["id"], "failed")["error"] == "unavailable"
        # Five failures, yet the per-IP limit of 3 never trips because slots are refunded.
        assert post(client).status_code == 202


def test_per_ip_daily_limit_then_other_ip_is_unaffected():
    with make_client() as client:
        for _ in range(3):
            assert post(client).status_code == 202
        blocked = post(client)
        assert blocked.status_code == 429 and blocked.json()["code"] == "rate_limited"
        assert int(blocked.headers["retry-after"]) > 0
        assert client.post(
            "/motion", json={"prompt": "something else entirely", "format": "story"}, headers={"X-Forwarded-For": "198.51.100.9"}
        ).status_code == 202


def test_global_daily_cap(tmp_path):
    ms = replace(MotionSettings.from_env(), rate_per_day=10, global_daily_cap=2, max_queued=10)
    with make_client(motion=ms) as client:
        for index in range(2):
            assert client.post("/motion", json={"prompt": "a nice video", "category": "general"}, headers={"X-Forwarded-For": f"10.0.0.{index}"}).status_code == 202
        capped = client.post("/motion", json={"prompt": "a nice video", "category": "general"}, headers={"X-Forwarded-For": "10.0.0.99"})
        assert capped.status_code == 429 and capped.json()["code"] == "rate_limited"


def test_limits_reset_on_the_next_day():
    class Clock:
        now = 1_700_000_000.0

        def __call__(self):
            return self.now

    clock = Clock()
    with make_client(clock=clock) as client:
        for _ in range(3):
            assert post(client).status_code == 202
        assert post(client).status_code == 429
        clock.now += 86_400
        assert post(client).status_code == 202


def test_only_one_render_runs_at_a_time():
    renderer = FakeRenderer(delay=0.25)
    ms = replace(MotionSettings.from_env(), rate_per_day=10, global_daily_cap=30, max_queued=10, max_concurrent=1)
    with make_client(renderer=renderer, motion=ms) as client:
        ids = [client.post("/motion", json={"prompt": "a nice video", "category": "general"}, headers={"X-Forwarded-For": "7.7.7.7"}).json()["id"] for _ in range(3)]
        for job_id in ids:
            assert wait_for(client, job_id, "done", "failed")["status"] == "done"
        assert renderer.max_running == 1


def test_queue_cap_returns_busy_without_charging_a_slot():
    ms = replace(MotionSettings.from_env(), rate_per_day=10, max_queued=1)
    with make_client(renderer=FakeRenderer(delay=1.0), motion=ms) as client:
        assert post(client).status_code == 202
        busy = post(client)
        assert busy.status_code == 503 and busy.json()["code"] == "unavailable"


def test_unconfigured_server_says_so():
    with make_client(texts=[], jarvis_key="") as client:
        response = post(client)
        assert response.status_code == 503 and response.json()["code"] == "unconfigured"


@pytest.mark.parametrize(
    "body",
    [
        {"prompt": "ab"},
        {"prompt": "x" * 401},
        {"prompt": "valid prompt", "format": "tv"},
        {"prompt": "valid prompt", "duration": 2},
        {"prompt": "valid prompt", "duration": 120},
        {"prompt": "valid prompt", "lang": "de"},
        {"prompt": "valid prompt", "extra": 1},
    ],
)
def test_invalid_requests_are_rejected(body):
    with make_client() as client:
        assert client.post("/motion", json=body).status_code in {422}


@pytest.mark.parametrize(
    "fmt,duration,ok",
    [("reel", 30, True), ("reel", 31, False), ("story", 15, True), ("story", 16, False),
     ("post", 30, True), ("post", 31, False), ("square", 30, True), ("square", 31, False)],
)
def test_per_format_duration_limits(fmt, duration, ok):
    with make_client() as client:
        response = client.post("/motion", json={"prompt": "valid prompt", "format": fmt, "duration": duration})
        assert (response.status_code == 202) is ok


def test_default_duration_per_format():
    with make_client() as client:
        for fmt, expected in (("reel", 10), ("story", 8), ("post", 8), ("square", 8)):
            job = client.post(
                "/motion", json={"prompt": "valid prompt", "format": fmt, "category": "general"}, headers={"X-Forwarded-For": f"9.9.9.{expected}{fmt}"[:15]}
            ).json()
            assert client.get(f"/motion/{job['id']}").json()["duration"] == expected


def test_story_and_post_sizes_reach_the_renderer():
    with make_client(renderer=FakeRenderer()) as client:
        ids = {}
        for fmt in ("story", "post", "square"):
            ids[fmt] = client.post("/motion", json={"prompt": "valid prompt", "format": fmt, "category": "general"}, headers={"X-Forwarded-For": f"5.5.5.{len(ids)}"}).json()["id"]
        for job_id in ids.values():
            wait_for(client, job_id, "done", "failed")
        sizes = {job.spec.key: (job.spec.width, job.spec.height) for job in client.renderer.rendered}
        assert sizes == {"story": (1080, 1920), "post": (1080, 1350), "square": (1080, 1080)}


def test_unknown_malformed_and_traversal_ids_are_404():
    with make_client() as client:
        for bad in ("0" * 32, "../../etc/passwd", "nope"):
            assert client.get(f"/motion/{bad}").status_code == 404
            assert client.get(f"/motion/{bad}/video.mp4").status_code == 404


def test_files_are_deleted_after_24_hours():
    class Clock:
        now = 1_700_000_000.0

        def __call__(self):
            return self.now

    clock = Clock()
    with make_client(clock=clock) as client:
        job = post(client).json()
        wait_for(client, job["id"], "done")
        folder = Path(client.ms.output_dir) / job["id"]
        assert folder.exists()
        clock.now += 24 * 3600 - 5
        client.app.state.motion.cleanup_once()
        assert folder.exists() and client.get(f"/motion/{job['id']}/video.mp4").status_code == 200
        clock.now += 10
        assert client.get(f"/motion/{job['id']}/video.mp4").status_code == 410
        client.app.state.motion.cleanup_once()
        assert not folder.exists()
        assert client.get(f"/motion/{job['id']}").json()["status"] == "expired"
        assert client.get(f"/motion/{job['id']}/poster.png").status_code == 410


def test_interrupted_jobs_fail_on_restart(tmp_path):
    store = MotionStore(tmp_path / "m.sqlite3")
    store.create_job(job_id="a" * 32, request=MotionRequest(prompt="abc def"), duration=10, ip_hash="h")
    store.fail_interrupted_jobs()
    assert store.get_job("a" * 32)["status"] == "failed"


def test_startup_removes_only_leftover_motion_folders(tmp_path):
    work_dir = tmp_path / "motion-work"
    stale = work_dir / "motion-x"
    unrelated = work_dir / "unrelated"
    stale.mkdir(parents=True)
    unrelated.mkdir()
    (stale / "scratch.txt").write_text("stale")
    (unrelated / "keep.txt").write_text("keep")

    settings = replace(MotionSettings.from_env(), work_dir=str(work_dir))
    with make_client(motion=settings):
        assert not stale.exists()
        assert (unrelated / "keep.txt").read_text() == "keep"


def test_fail_code_mapping():
    assert fail_code(UpstreamError("x")) == "unavailable"
    assert fail_code(DirectorError("x")) == "unavailable"
    assert fail_code(RenderTimeout("x")) == "timeout"
    assert fail_code(RuntimeError("x")) == "failed"
    assert fail_code(RenderError("x")) == "failed"


def test_cors_allows_the_site_origin():
    with make_client() as client:
        response = client.options(
            "/motion", headers={"Origin": "https://naderico.pro", "Access-Control-Request-Method": "POST"}
        )
        assert response.headers["access-control-allow-origin"] == "https://naderico.pro"

# Semantic recognition must influence the composition request, not just its label.
def test_auto_category_guides_director_and_survives_repair():
    client = ScriptedText(json.dumps({"category": "educational", "confidence": 0.93, "reason": "Three learning steps"}), plan_json())
    director = MotionDirector(client)
    plan = asyncio.run(director.direct(prompt="سه نکته برای خواب بهتر", lang="fa", spec=REEL, duration=10, style="minimal"))
    assert plan.category == "educational" and plan.category_confidence == .93
    assert "causal diagrams" in client.calls[1][1] and "minimal" in client.calls[1][1]
    repaired = asyncio.run(director.repair(previous=plan, problems=["layout"], spec=REEL, duration=10))
    assert repaired.category == "educational" and repaired.category_reason == plan.category_reason


def test_invalid_category_uses_classifier_fallback():
    primary = ScriptedText('{"category":"unknown","confidence":2,"reason":"bad"}', plan_json())
    fallback = ScriptedText('{"category":"quote","confidence":0.9,"reason":"A supplied quotation"}')
    plan = asyncio.run(MotionDirector(primary, fallback).direct(prompt="Quote: keep going", lang="en", spec=REEL, duration=10, style="auto"))
    assert plan.category == "quote" and "Preserve the supplied quote verbatim" in primary.calls[1][1]


def test_auto_category_persisted_in_job_status():
    text = ScriptedText('{"category":"event","confidence":0.8,"reason":"Opening announcement"}', plan_json())
    with make_client(texts=[text]) as client:
        job = post(client, category="auto").json()
        done = wait_for(client, job["id"], "done", "failed")
        assert done["status"] == "done"
        assert done["category"] == "event" and done["category_reason"] == "Opening announcement"
        assert post(client, category="invalid").status_code == 422


def test_injected_policy_denies_connections_and_other_origins():
    html = inject_runtime(EXAMPLE_HTML, REEL)
    assert 'Content-Security-Policy' in html
    assert "connect-src 'none'" in html and "img-src 'self'" in html


@pytest.mark.parametrize("code, output", [(1, "crashed"), (0, "{}"), (1, '{"findings":[]}')])
def test_lint_cannot_silently_pass_on_tool_failure(tmp_path, monkeypatch, code, output):
    from app import motion_render
    async def run(*args, **kwargs):
        return code, output
    monkeypatch.setattr(motion_render, "run_process", run)
    renderer = motion_render.HyperframesRenderer(MotionSettings(chrome_path="/bin/true"))
    job = RenderJob("a", EXAMPLE_HTML, REEL, 10, solid_png("#123456"), tmp_path, tmp_path / "out")
    with pytest.raises(RenderError):
        asyncio.run(renderer.check(job))


@pytest.mark.parametrize("metaphor", ["Scattered team tasks form a daily plan", "گردش کار و وظایف روزانه"])
def test_workflow_assembly_uses_task_to_plan_motion_and_preserves_original_timing(metaphor):
    from app.motion_compose import compose_storyboard
    from app.motion_models import MotionPlan
    from app.motion_transitions import inject_transitions

    value = json.loads(plan_json())
    value["concept"].update({"mechanism": "assembly", "visual_metaphor": metaphor})
    plan = MotionPlan.model_validate(value)
    document = sanitize_composition(compose_storyboard(plan, REEL, 10, lang="en"), REEL, 10)
    assert "workflow-film" in document
    assert all(f"id='task-{i}'" in document for i in range(6))
    assert "id='assembly-core'" not in document  # no unrelated emblem substitution
    assert "id='dynamic-focus'" not in document
    handed = inject_transitions(plan.model_copy(update={"html": document}), 10)
    assert "motion-dynamic-handoffs" not in handed.html
    assert handed._pre_injection_windows == [(scene.start, scene.duration) for scene in plan.scenes]
    assert [scene.text for scene in handed.scenes] == [scene.text for scene in plan.scenes]


def test_task_brief_keeps_workflow_subject_through_auto_style_diversity():
    storyboard = {key: val for key, val in json.loads(plan_json()).items() if key != "html"}
    storyboard["concept"].update({"mechanism": "assembly", "motif": "geometric pieces", "visual_metaphor": "Separate parts form a whole"})
    client = ScriptedText(json.dumps(storyboard))
    client.provider, client.model = "avalai", "anthropic/claude-sonnet-5"
    plan = asyncio.run(MotionDirector(client).direct(
        prompt="Organize scattered team tasks into one daily plan", lang="en", spec=REEL,
        duration=10, style="auto", category="general",
        recent_styles=[{"mechanism": "assembly"}],
    ))
    assert plan.concept.mechanism == "assembly"
    assert "workflow-film" in plan.html
    assert "id='task-0'" in plan.html
    assert "id='assembly-core'" not in plan.html
