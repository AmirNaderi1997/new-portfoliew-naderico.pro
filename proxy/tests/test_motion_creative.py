"""Creative direction gates and optional vision review; no network or browser required."""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import replace

import httpx
import pytest

from app.jarvis import JarvisTextClient
from app.motion_creative import creative_problems
from app.motion_director import parse_motion_plan
from app.motion_models import FORMATS, MotionPlan
from app.motion_prompt import (
    EXAMPLE_HTML, PERSIAN_EXAMPLE_HTML, REEL_20S_EXAMPLE_HTML, SYSTEM_PROMPT, build_user_input,
)
from app.motion_sanitize import UnsafeComposition, sanitize_composition
from app.motion_transitions import inject_transitions
from tests.test_motion import FakeRenderer, make_client, plan_json, post, wait_for


def concept():
    return {"visual_metaphor": "an idea becoming a line", "motif": "a growing line",
            "palette_rationale": "warm contrast keeps copy readable"}


def storyboard_json(**changes):
    value = json.loads(plan_json(**changes))
    value.pop("html")
    return json.dumps(value)


def fixture_plan(html: str, windows: list[tuple[float, float]], transitions: list[str],
                 archetypes: list[str]) -> MotionPlan:
    duration = int(windows[-1][0] + windows[-1][1])
    return MotionPlan.model_validate({
        "title": "Reference", "concept": concept(),
        "scenes": [{"text": "", "start": start, "duration": length, "transition": transition,
                    "archetype": archetype}
                   for (start, length), transition, archetype in zip(windows, transitions, archetypes)],
        "palette": ["#17211d", "#f8f2e6", "#ebad57"],
        "html": sanitize_composition(html, FORMATS["reel"], duration),
    })


EN = lambda html=REEL_20S_EXAMPLE_HTML: fixture_plan(  # noqa: E731 - compact fixture factory
    html, [(0, 3.8), (3.4, 3.6), (6.6, 3.6), (9.8, 3.6), (13, 3.8), (16.4, 3.6)],
    ["cut", "panel-wipe", "push-left", "iris", "zoom-through", "panel-wipe"],
    ["giant-numeral", "split-screen", "marquee", "drawn-chart", "stacked-words", "colour-block"],
)
FA = lambda html=PERSIAN_EXAMPLE_HTML: fixture_plan(  # noqa: E731
    html, [(0, 3), (2.6, 3), (5.2, 2.8)], ["cut", "panel-wipe", "iris"],
    ["quote-card", "giant-numeral", "colour-block"],
)


def test_reference_compositions_pass_sanitizer_and_transition_lint():
    assert not creative_problems(EN())
    assert not creative_problems(FA())
    assert '<html lang="fa" dir="rtl">' in FA().html
    assert "<svg" in EN().html
    assert EXAMPLE_HTML in SYSTEM_PROMPT and "8-second Persian RTL Reel" in SYSTEM_PROMPT
    assert "GSAP handoff tweens are injected by code" in SYSTEM_PROMPT


def test_missing_boundary_tween_is_left_to_the_injector_and_overlap_is_repairable():
    # The code writes every handoff, so a model that leaves one out is not sent to repair.
    no_tween = EN(re.sub(r"(tl\.fromTo\(\s*)'#s3 \.canvas'", r"\1'#missing .canvas'", REEL_20S_EXAMPLE_HTML))
    assert not [p for p in creative_problems(no_tween) if "tween" in p]
    assert "tl.fromTo('#s3 .canvas'" in inject_transitions(no_tween, 20.0).html
    # Excessive overlap is flagged (back-to-back or small overlap is fine; the code adds overlap)
    big_overlap = EN(REEL_20S_EXAMPLE_HTML.replace('data-start="3.4"', 'data-start="2.8"'))
    assert any("scene_overlap: scene 2" in p for p in creative_problems(big_overlap))


def test_early_model_canvas_tween_is_replaced_not_repaired():
    early = EN(REEL_20S_EXAMPLE_HTML.replace("        3.3,\n      );", "        3.1,\n      );", 1))
    assert not [p for p in creative_problems(early) if "tween" in p]
    injected = inject_transitions(early, 20.0).html
    assert "3.1,\n      );" not in injected


def test_adjacent_archetypes_and_three_matching_handoffs_are_rejected():
    plan = EN()
    scenes = [s.model_copy() for s in plan.scenes]
    scenes[1] = scenes[1].model_copy(update={"archetype": scenes[0].archetype})
    scenes[2] = scenes[2].model_copy(update={"transition": "panel-wipe"})
    scenes[3] = scenes[3].model_copy(update={"transition": "panel-wipe"})
    problems = creative_problems(plan.model_copy(update={"scenes": scenes}))
    assert any("scene_archetype_repeated" in p for p in problems)
    assert any("transition_repeated" in p for p in problems)


def test_unknown_transition_falls_back_to_cut_and_concept_is_parsed():
    plan = parse_motion_plan(json.dumps({
        "title": "Test", "concept": concept(), "scenes": [
            {"text": "One", "start": 0, "duration": 3.4, "transition": "cut", "archetype": "stacked-words"},
            {"text": "Two", "start": 3.4, "duration": 3.4, "transition": "unknown", "archetype": "giant-numeral"},
            {"text": "Three", "start": 6.8, "duration": 3.2, "transition": "scale swap", "archetype": "colour-block"}],
        "palette": ["#17211d", "#f8f2e6", "#ebad57"], "html": EXAMPLE_HTML,
    }), FORMATS["reel"], 10)
    assert plan.concept and plan.concept.motif == "a growing line"
    assert [s.transition for s in plan.scenes] == ["cut", "cut", "zoom-through"]


def test_long_prompt_scales_scene_count_and_midpoint_hook():
    short = build_user_input(prompt="A brand", lang="en", spec=FORMATS["reel"], duration=10, style="auto")
    long = build_user_input(prompt="A brand", lang="en", spec=FORMATS["reel"], duration=20, style="auto")
    assert "Long-form pacing" not in short
    assert "at least 6 scenes" in long and "re-hook" in long and "fast and slow" in long


@pytest.mark.parametrize("insertion", [
    "<script>console.log('x')</script>", "<image href='background.png'/>",
    "<animate attributeName='x' dur='1s'/>", "<foreignObject>bad</foreignObject>",
])
def test_inline_svg_rejects_active_or_referencing_content(insertion):
    altered = REEL_20S_EXAMPLE_HTML.replace('<path id="chart"', insertion + '<path id="chart"')
    with pytest.raises(UnsafeComposition):
        sanitize_composition(altered, FORMATS["reel"], 20)


class VisionText:
    provider = "jarvis"
    model = "CLAUDE_OPUS_5_5"

    def __init__(self, answers, critique):
        self.answers = list(answers)
        self.result = critique
        self.plans = 0
        self.reviews = 0

    async def generate(self, **_):
        self.plans += 1
        return self.answers.pop(0)

    async def generate_images(self, **_):
        self.reviews += 1
        return self.result


class SnapshotRenderer(FakeRenderer):
    def __init__(self):
        super().__init__()
        self.snapshots = 0

    async def snapshot(self, job, times):
        self.snapshots += 1
        assert len(times) == 4
        return [b"fake-jpeg"] * 4


def test_critique_off_skips_frames_and_model_call():
    vision = VisionText([storyboard_json()], None)
    renderer = SnapshotRenderer()
    with make_client(texts=[vision], renderer=renderer,
                     motion=replace(__import__("app.motion_config", fromlist=["MotionSettings"]).MotionSettings.from_env(),
                                    critique="off")) as client:
        done = wait_for(client, post(client, audio_mode="none").json()["id"], "done", "failed")
        assert done["status"] == "done"
    assert renderer.snapshots == vision.reviews == 0


def test_unsupported_images_skip_revision_and_one_review_only():
    vision = VisionText([storyboard_json()], None)
    renderer = SnapshotRenderer()
    with make_client(texts=[vision], renderer=renderer,
                     motion=replace(__import__("app.motion_config", fromlist=["MotionSettings"]).MotionSettings.from_env(),
                                    critique="auto")) as client:
        done = wait_for(client, post(client, audio_mode="none").json()["id"], "done", "failed")
        assert done["status"] == "done"
    assert renderer.snapshots == vision.reviews == vision.plans == 1


def test_critique_has_at_most_one_revision():
    review = json.dumps({"hierarchy": 7, "contrast": 8, "safe_areas": 9, "variety": 6,
                         "transitions": 7, "mechanism_fit": 8, "motion_causality": 8,
                         "material_restraint": 9, "novelty": 8,
                         "fixes": ["Make the middle contrast stronger"]})
    vision = VisionText([storyboard_json(), storyboard_json(title="Revised")], review)
    renderer = SnapshotRenderer()
    with make_client(texts=[vision], renderer=renderer,
                     motion=replace(__import__("app.motion_config", fromlist=["MotionSettings"]).MotionSettings.from_env(),
                                    critique="auto")) as client:
        done = wait_for(client, post(client, audio_mode="none").json()["id"], "done", "failed")
        assert done["status"] == "done" and done["title"] == "Stop scrolling"
    assert renderer.snapshots == vision.reviews == 1
    assert vision.plans == 2


def test_jarvis_image_route_decline_skips_cleanly_without_text_fallback():
    requests = []

    def decline(request):
        requests.append(request)
        return httpx.Response(400, json={"error": {"message": "image inputs unsupported"}})

    client = JarvisTextClient(api_key="fake", base_url="https://jarvis.test/v1",
                              model="CLAUDE_OPUS_5_5", timeout=1,
                              transport=httpx.MockTransport(decline))
    result = asyncio.run(client.generate_images(system="review", user="brief", images=[b"jpeg"], max_tokens=30))
    assert result is None
    assert len(requests) == 1 and requests[0].url.path.endswith("/chat/completions")
