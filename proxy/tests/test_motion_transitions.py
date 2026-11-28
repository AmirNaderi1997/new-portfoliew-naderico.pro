"""Deterministic transition injection tests — no network, no browser."""
from __future__ import annotations

import re

import pytest

from app.motion_creative import creative_problems
from app.motion_models import FORMATS, MotionPlan
from app.motion_sanitize import sanitize_composition
from app.motion_transitions import OVERLAP_S, RECIPES, inject_transitions, pre_injection_windows


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SPEC = FORMATS["reel"]
DURATION = 15


def _make_html(scenes: list[dict], *, rtl: bool = False, extra_tweens: str = "", quote: str = '"') -> str:
    lang = "fa" if rtl else "en"
    direction = "rtl" if rtl else "ltr"
    bg = "#0d0b14"
    q = quote
    sections = []
    for s in scenes:
        sid = s["id"]
        sections.append(
            f"<section class={q}clip scene{q} id={q}{sid}{q} data-start={q}{s['start']}{q} data-duration={q}{s['duration']}{q}>"
            f"<div class={q}canvas{q} style={q}background:{bg}{q}><div class={q}safe{q}>"
            f"<div style={q}font:400 120px/1 'Inter',sans-serif{q}>{s.get('text', '')}</div>"
            f"</div></div></section>"
        )
    body = "\n".join(sections)
    script = f"""<script>
const tl = gsap.timeline({{ paused: true }});
{extra_tweens}
window.__timelines['main'] = tl;
</script>"""
    return (
        f"<!doctype html><html lang={q}{lang}{q} dir={q}{direction}{q}><head><meta charset={q}UTF-8{q}>"
        f"<title>Test</title><style>"
        f"html,body{{margin:0;background:{bg};color:#fff;font-family:'Inter',sans-serif}}"
        f"#root{{position:relative;width:100%;height:100%;overflow:hidden;background:{bg}}}"
        f".scene{{position:absolute;inset:0}}"
        f".canvas{{position:absolute;inset:0;overflow:hidden;background:{bg}}}"
        f".safe{{position:absolute;left:64px;right:64px;top:250px;bottom:340px;display:flex;flex-direction:column;justify-content:center}}"
        f"</style></head><body>"
        f"<div id={q}root{q} data-composition-id={q}main{q} data-start={q}0{q} data-width={q}1080{q} data-height={q}1920{q} data-duration={q}{DURATION}{q}>"
        f"{body}</div>{script}</body></html>"
    )


def _make_plan(
    windows: list[tuple[float, float]],
    transitions: list[str],
    *,
    rtl: bool = False,
    extra_tweens: str = "",
    quote: str = '"',
) -> MotionPlan:
    scenes_data = []
    html_scenes = []
    for i, ((start, dur), trans) in enumerate(zip(windows, transitions)):
        sid = f"s{i + 1}"
        scenes_data.append({
            "text": f"Scene {i + 1}",
            "start": start,
            "duration": dur,
            "transition": trans,
            "archetype": ["giant-numeral", "split-screen", "marquee", "colour-block", "stacked-words"][i % 5],
        })
        html_scenes.append({"id": sid, "start": start, "duration": dur, "text": f"Scene {i + 1}"})

    html = _make_html(html_scenes, rtl=rtl, extra_tweens=extra_tweens, quote=quote)
    html = sanitize_composition(html, SPEC, DURATION)
    return MotionPlan.model_validate({
        "title": "Test",
        "concept": {"visual_metaphor": "test", "motif": "line", "palette_rationale": "contrast"},
        "scenes": scenes_data,
        "palette": ["#0d0b14", "#ffffff", "#ff0000"],
        "html": html,
    })


# Four scenes, no overlap yet
WINDOWS = [(0, 3.5), (3.5, 3.5), (7.0, 4.0), (11.0, 4.0)]
TRANSITIONS = ["cut", "panel-wipe", "push-left", "iris"]


def _tween_positions(html: str) -> list[tuple[str, float]]:
    """Extract (target, position) from tl.fromTo/tl.to/tl.set calls."""
    pattern = re.compile(
        r"tl\.(?:to|from|fromTo|set)\s*\(\s*['\"]([^'\"]+)['\"].*?,\s*(\d+(?:\.\d+)?)\s*\)",
        re.DOTALL,
    )
    return [(m.group(1), float(m.group(2))) for m in pattern.finditer(html)]


def _clip_attr(html: str, clip_id: str, attr: str) -> float | None:
    """Extract a numeric attribute from a clip, supporting both quote styles."""
    m = re.search(rf"""id=['"]{re.escape(clip_id)}['"][^>]*{attr}=['"]([\d.]+)['"]""", html)
    if not m:
        m = re.search(rf"""{attr}=['"]([\d.]+)['"][^>]*id=['"]{re.escape(clip_id)}['"]""", html)
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_overlap_is_exactly_overlap_s():
    plan = _make_plan(WINDOWS, TRANSITIONS)
    result = inject_transitions(plan, float(DURATION))
    for i in range(len(WINDOWS) - 1):
        sid = f"s{i + 1}"
        new_dur = _clip_attr(result.html, sid, "data-duration")
        assert new_dur is not None, f"clip {sid} not found"
        original_dur = WINDOWS[i][1]
        expected = min(original_dur + OVERLAP_S, DURATION - WINDOWS[i][0])
        assert abs(new_dur - expected) < 0.01, f"{sid}: expected {expected}, got {new_dur}"


def test_overlap_clamped_at_end():
    windows = [(0, 3), (3, 4), (7, 4), (11, 3.5), (14.5, 0.5)]
    transitions = ["cut", "push-left", "iris", "blur-swap", "zoom-through"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    d4 = _clip_attr(result.html, "s4", "data-duration")
    assert d4 == pytest.approx(min(3.5 + OVERLAP_S, DURATION - 11), abs=0.01)
    d5 = _clip_attr(result.html, "s5", "data-duration")
    assert d5 == pytest.approx(0.5, abs=0.01)


def test_recipes_produce_tweens_within_tolerance():
    plan = _make_plan(WINDOWS, TRANSITIONS)
    result = inject_transitions(plan, float(DURATION))
    tweens = _tween_positions(result.html)
    boundaries = [w[0] for w in WINDOWS[1:]]
    for boundary in boundaries:
        transition = TRANSITIONS[boundaries.index(boundary) + 1]
        if transition == "cut":
            continue
        near = [(t, p) for t, p in tweens if abs(p - boundary) < 0.5 and ".canvas" in t]
        assert len(near) > 0, f"no tweens near boundary {boundary} for {transition}"
        for target, pos in near:
            assert abs(pos - boundary) <= 0.1, f"tween at {pos} too far from boundary {boundary}"


def test_rtl_mirroring():
    windows = [(0, 5), (5, 5), (10, 5)]
    transitions = ["cut", "panel-wipe", "push-left"]
    plan_ltr = _make_plan(windows, transitions, rtl=False)
    plan_rtl = _make_plan(windows, transitions, rtl=True)
    result_ltr = inject_transitions(plan_ltr, float(DURATION))
    result_rtl = inject_transitions(plan_rtl, float(DURATION))
    assert "clipPath:'inset(0 100% 0 0)'" in result_ltr.html
    assert "clipPath:'inset(0 0 0 100%)'" in result_rtl.html
    assert "xPercent:-100" in result_ltr.html
    assert "xPercent:100" in result_rtl.html


@pytest.mark.parametrize("recipe", ["panel-wipe", "colour-flash", "zoom-through"])
def test_rtl_wipe_reveals_the_same_inset_edge(recipe):
    ltr = "\n".join(RECIPES[recipe]("#s1", "#s2", 3.0, False))
    rtl = "\n".join(RECIPES[recipe]("#s1", "#s2", 3.0, True))
    assert "clipPath:'inset(0 100% 0 0)'" in ltr
    assert "clipPath:'inset(0 0% 0 0)'" in ltr
    assert "clipPath:'inset(0 0 0 100%)'" in rtl
    assert "clipPath:'inset(0 0 0 0%)'" in rtl


def test_unknown_transition_falls_back_to_cut():
    windows = [(0, 5), (5, 5), (10, 5)]
    transitions = ["cut", "sparkle-magic", "cut"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    tweens = _tween_positions(result.html)
    canvas_tweens_at_5 = [t for t, p in tweens if abs(p - 5) < 0.5 and ".canvas" in t]
    assert len(canvas_tweens_at_5) == 0


def test_injected_html_passes_sanitizer():
    plan = _make_plan(WINDOWS, TRANSITIONS)
    result = inject_transitions(plan, float(DURATION))
    sanitize_composition(result.html, SPEC, DURATION)


def test_audio_scene_windows_unchanged():
    windows = [(0, 3.5), (3.5, 3.5), (7.0, 4.0), (11.0, 4.0)]
    transitions = ["cut", "panel-wipe", "push-left", "iris"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    for orig, new in zip(plan.scenes, result.scenes):
        assert orig.start == new.start
        assert orig.duration == new.duration


def test_non_first_canvases_start_hidden():
    plan = _make_plan(WINDOWS, TRANSITIONS)
    result = inject_transitions(plan, float(DURATION))
    for i in range(1, len(WINDOWS)):
        sid = f"s{i + 1}"
        m = re.search(rf"""id=['"]{sid}['"][^>]*>.*?<div\b[^>]*class=['"][^'"]*canvas[^'"]*['"][^>]*""", result.html, re.DOTALL)
        assert m and "opacity:0" in m.group(), f"{sid} canvas not hidden"


def test_flash_recipe_adds_layer():
    windows = [(0, 5), (5, 5), (10, 5)]
    transitions = ["cut", "colour-flash", "cut"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    assert "transition-flash-s1" in result.html
    assert "opacity" in result.html


def test_model_transition_tweens_stripped():
    model_tween = "tl.fromTo('#s2 .canvas',{xPercent:100},{xPercent:0,duration:0.45,ease:'power3.out'},3.5);"
    plan = _make_plan(WINDOWS, TRANSITIONS, extra_tweens=model_tween)
    result = inject_transitions(plan, float(DURATION))
    assert "xPercent:100},{xPercent:0,duration:0.45,ease:'power3.out'},3.5" not in result.html


def test_reference_fixtures_pass_after_injection():
    """The 20s EN and FA reference compositions should still pass creative_problems after injection."""
    from app.motion_prompt import PERSIAN_EXAMPLE_HTML, REEL_20S_EXAMPLE_HTML

    en_plan = MotionPlan.model_validate({
        "title": "Ref EN",
        "concept": {"visual_metaphor": "test", "motif": "line", "palette_rationale": "contrast"},
        "scenes": [
            {"text": "", "start": 0, "duration": 3.8, "transition": "cut", "archetype": "giant-numeral"},
            {"text": "", "start": 3.4, "duration": 3.6, "transition": "panel-wipe", "archetype": "split-screen"},
            {"text": "", "start": 6.6, "duration": 3.6, "transition": "push-left", "archetype": "marquee"},
            {"text": "", "start": 9.8, "duration": 3.6, "transition": "iris", "archetype": "drawn-chart"},
            {"text": "", "start": 13, "duration": 3.8, "transition": "zoom-through", "archetype": "stacked-words"},
            {"text": "", "start": 16.4, "duration": 3.6, "transition": "panel-wipe", "archetype": "colour-block"},
        ],
        "palette": ["#17211d", "#f8f2e6", "#ebad57"],
        "html": sanitize_composition(REEL_20S_EXAMPLE_HTML, SPEC, 20),
    })
    result_en = inject_transitions(en_plan, 20.0)
    sanitize_composition(result_en.html, SPEC, 20)

    fa_plan = MotionPlan.model_validate({
        "title": "Ref FA",
        "concept": {"visual_metaphor": "test", "motif": "line", "palette_rationale": "contrast"},
        "scenes": [
            {"text": "", "start": 0, "duration": 3, "transition": "cut", "archetype": "quote-card"},
            {"text": "", "start": 2.6, "duration": 3, "transition": "panel-wipe", "archetype": "giant-numeral"},
            {"text": "", "start": 5.2, "duration": 2.8, "transition": "iris", "archetype": "colour-block"},
        ],
        "palette": ["#0a0f1a", "#f5efe6", "#c59b4f"],
        "html": sanitize_composition(PERSIAN_EXAMPLE_HTML, SPEC, 8),
    })
    result_fa = inject_transitions(fa_plan, 8.0)
    sanitize_composition(result_fa.html, SPEC, 8)


def test_single_scene_unchanged():
    windows = [(0, 15)]
    transitions = ["cut"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    assert result.html == plan.html


# ---------------------------------------------------------------------------
# New tests for the fix
# ---------------------------------------------------------------------------


def test_single_quote_html_works():
    """The EXAMPLE_HTML from motion_prompt.py uses single quotes — the injector must handle them."""
    from app.motion_prompt import EXAMPLE_HTML

    plan = MotionPlan.model_validate({
        "title": "Example",
        "concept": {"visual_metaphor": "hook", "motif": "line", "palette_rationale": "contrast"},
        "scenes": [
            {"text": "Stop scrolling", "start": 0, "duration": 3.4, "transition": "cut", "archetype": "stacked-words"},
            {"text": "3 seconds", "start": 3.4, "duration": 3.4, "transition": "push-left", "archetype": "giant-numeral"},
            {"text": "Make every second count", "start": 6.8, "duration": 3.2, "transition": "zoom-through", "archetype": "colour-block"},
        ],
        "palette": ["#0d0b14", "#f5efe6", "#ff4d2e"],
        "html": EXAMPLE_HTML,
    })
    result = inject_transitions(plan, 10.0)

    # s1 should be extended by OVERLAP_S
    d1 = _clip_attr(result.html, "s1", "data-duration")
    assert d1 is not None, "s1 data-duration not found after injection"
    assert d1 == pytest.approx(3.4 + OVERLAP_S, abs=0.01), f"s1 duration {d1} not extended"

    # Transition tweens should be injected
    tweens = _tween_positions(result.html)
    canvas_tweens = [(t, p) for t, p in tweens if ".canvas" in t]
    assert len(canvas_tweens) > 0, "no transition tweens injected into single-quote HTML"


def test_single_quote_plan_gets_tweens():
    """Plans built with single-quote HTML should have transition tweens inserted."""
    plan = _make_plan(WINDOWS, TRANSITIONS, quote="'")
    result = inject_transitions(plan, float(DURATION))
    tweens = _tween_positions(result.html)
    canvas_tweens = [(t, p) for t, p in tweens if ".canvas" in t]
    assert len(canvas_tweens) >= 2, f"expected transition tweens, got {len(canvas_tweens)}"


def test_model_overlap_normalised():
    """If the model already overlaps scenes, the injector normalises to exactly OVERLAP_S."""
    # s2 starts at 3.2, overlapping s1 (which ends at 3.5) by 0.3
    windows = [(0, 3.5), (3.2, 3.8), (7.0, 4.0), (11.0, 4.0)]
    transitions = ["cut", "push-left", "push-right", "iris"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))

    # The overlap should be exactly OVERLAP_S, not doubled
    d1 = _clip_attr(result.html, "s1", "data-duration")
    assert d1 is not None
    # After normalising: s1 original was 3.5, model overlap was 0.3, so corrected to 3.2,
    # then extended by OVERLAP_S = 3.6
    assert d1 == pytest.approx(3.2 + OVERLAP_S, abs=0.05)


def test_no_canvas_wraps_content():
    """If a scene has no .canvas child, content is wrapped in one."""
    # Build HTML without .canvas
    bg = "#0d0b14"
    sections = (
        f'<section class="clip scene" id="s1" data-start="0" data-duration="7">'
        f'<div class="safe"><p>Hello</p></div></section>'
        f'<section class="clip scene" id="s2" data-start="7" data-duration="8">'
        f'<div class="safe"><p>World</p></div></section>'
    )
    html = (
        f'<!doctype html><html lang="en" dir="ltr"><head><meta charset="UTF-8">'
        f'<title>Test</title><style>'
        f'html,body{{margin:0;background:{bg};color:#fff}}'
        f'#root{{position:relative;width:100%;height:100%;overflow:hidden;background:{bg}}}'
        f'.scene{{position:absolute;inset:0}}'
        f'.safe{{position:absolute;left:64px;right:64px;top:250px;bottom:340px}}'
        f'</style></head><body>'
        f'<div id="root" data-composition-id="main" data-start="0" data-width="1080" data-height="1920" data-duration="{DURATION}">'
        f'{sections}</div>'
        f'<script>const tl = gsap.timeline({{ paused: true }});\n'
        f"window.__timelines['main'] = tl;\n</script></body></html>"
    )
    plan = MotionPlan.model_validate({
        "title": "No canvas",
        "concept": {"visual_metaphor": "test", "motif": "line", "palette_rationale": "contrast"},
        "scenes": [
            {"text": "Hello", "start": 0, "duration": 7, "transition": "cut", "archetype": "stacked-words"},
            {"text": "World", "start": 7, "duration": 8, "transition": "push-left", "archetype": "giant-numeral"},
        ],
        "palette": ["#0d0b14", "#ffffff", "#ff0000"],
        "html": html,
    })
    result = inject_transitions(plan, float(DURATION))
    # Both scenes should now have .canvas wrapping
    assert 'class="canvas"' in result.html


def test_exit_tweens_stripped_in_overlap():
    """Model-written exit tweens on the outgoing scene's .safe/text during overlap are stripped."""
    # An exit tween at the boundary that fades out #s1-label
    exit_tween = "tl.to('#s1-label',{opacity:0,duration:0.3,ease:'power2.in'},3.3);"
    plan = _make_plan(WINDOWS, TRANSITIONS, extra_tweens=exit_tween)
    result = inject_transitions(plan, float(DURATION))
    # The exit tween should be stripped so content stays visible during push
    assert "opacity:0,duration:0.3,ease:'power2.in'},3.3" not in result.html


def test_flash_layer_inside_root():
    """Flash layers are inserted inside the [data-composition-id] root, not before last </div>."""
    windows = [(0, 5), (5, 5), (10, 5)]
    transitions = ["cut", "colour-flash", "cut"]
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    # The flash layer should appear after the data-composition-id opening tag
    root_pos = result.html.find('data-composition-id=')
    flash_pos = result.html.find('transition-flash-s1')
    assert root_pos < flash_pos, "flash layer not inside root element"
    # And before the scenes
    s1_pos = result.html.find("id=\"s1\"") if "id=\"s1\"" in result.html else result.html.find("id='s1'")
    assert flash_pos < s1_pos, "flash layer not before first scene"


def test_pre_injection_windows_stored():
    """Pre-injection scene windows are stored on the result plan for audio timing."""
    plan = _make_plan(WINDOWS, TRANSITIONS)
    result = inject_transitions(plan, float(DURATION))
    pre = pre_injection_windows(result)
    assert pre is not None
    assert len(pre) == len(WINDOWS)
    for (orig_start, orig_dur), (pre_start, pre_dur) in zip(WINDOWS, pre):
        assert pre_start == pytest.approx(orig_start, abs=0.01)
        assert pre_dur == pytest.approx(orig_dur, abs=0.01)


def test_voice_subtitle_windows_identical_with_and_without_injection():
    """Voice and subtitle windows must be the same whether or not injection happened."""
    from app.motion_subtitles import scene_windows

    windows = [(0, 3.5), (3.5, 3.5), (7.0, 4.0), (11.0, 4.0)]
    transitions = ["cut", "panel-wipe", "push-left", "iris"]

    # Windows before injection
    before_windows = scene_windows(windows, float(DURATION))

    # Windows after injection (via pre_injection_windows)
    plan = _make_plan(windows, transitions)
    result = inject_transitions(plan, float(DURATION))
    pre = pre_injection_windows(result)
    assert pre is not None
    after_windows = scene_windows(pre, float(DURATION))

    assert len(before_windows) == len(after_windows)
    for (bs, be), (as_, ae) in zip(before_windows, after_windows):
        assert bs == pytest.approx(as_, abs=0.001), f"start mismatch: {bs} vs {as_}"
        assert be == pytest.approx(ae, abs=0.001), f"end mismatch: {be} vs {ae}"


def test_outgoing_canvases_never_fade():
    """HyperFrames reads a full-frame canvas faded to 0 as an overlay that starts visible."""
    for name in RECIPES:
        plan = _make_plan(WINDOWS, ["cut", name, name, name])
        html = inject_transitions(plan, float(DURATION)).html
        for line in html.splitlines():
            if line.startswith("tl.") and ("'#s1 .canvas'" in line):
                assert "opacity" not in line, f"{name} fades the outgoing canvas: {line}"


def test_cut_scene_canvas_is_not_hidden():
    plan = _make_plan(WINDOWS, ["cut", "cut", "push-left", "cut"])
    html = inject_transitions(plan, float(DURATION)).html
    for sid, hidden in (("s2", False), ("s3", True), ("s4", False)):
        m = re.search(rf"""id=['"]{sid}['"][^>]*>\s*<div\b[^>]*>""", html)
        assert m and ("opacity:0" in m.group()) is hidden, sid


def test_hard_cut_does_not_extend_the_outgoing_scene():
    plan = _make_plan(WINDOWS, ["cut", "panel-wipe", "cut", "cut"])
    html = inject_transitions(plan, float(DURATION)).html
    assert _clip_attr(html, "s1", "data-duration") == pytest.approx(3.5 + OVERLAP_S)
    assert _clip_attr(html, "s2", "data-duration") == pytest.approx(3.5)
    assert _clip_attr(html, "s3", "data-duration") == pytest.approx(4.0)


def test_single_quoted_canvas_style_stays_well_formed():
    plan = _make_plan(WINDOWS, TRANSITIONS, quote="'")
    html = inject_transitions(plan, float(DURATION)).html
    assert "style='opacity:0;background:#0d0b14'" in html
    assert "style=\"opacity:0;background:#0d0b14'" not in html


def test_model_canvas_tweens_are_all_replaced():
    model = "tl.set('#s3 .canvas',{opacity:0},0);\ntl.fromTo('#s2 .canvas',{opacity:0},{opacity:1,duration:0.4},2.9);"
    plan = _make_plan(WINDOWS, TRANSITIONS, extra_tweens=model)
    html = inject_transitions(plan, float(DURATION)).html
    assert "{opacity:0},0)" not in html and ",2.9)" not in html


def test_incoming_entrances_are_pulled_to_the_boundary_and_exits_dropped():
    # WINDOWS: s2 enters at 3.5 by panel-wipe; s4 enters at 11.0 by iris; s1 leaves at 3.5.
    model = (
        "tl.from('#s2-title',{opacity:0,y:40,duration:0.5},3.9);\n"
        "tl.to('#s1-title',{opacity:0,duration:0.3},3.1);\n"
        "tl.from('#s2-body',{opacity:0,duration:0.5},5.0);\n"
    )
    html = _make_html(
        [{"id": f"s{i + 1}", "start": s, "duration": d, "text": f"<span id='s{i + 1}-title'>x</span>"}
         for i, (s, d) in enumerate(WINDOWS)],
        extra_tweens=model,
    )
    plan = _make_plan(WINDOWS, TRANSITIONS).model_copy(update={"html": html})
    out = inject_transitions(plan, float(DURATION)).html
    assert "tl.from('#s2-title',{opacity:0,y:40,duration:0.5},3.0000);" in out
    assert "'#s1-title'" not in out
    assert "tl.from('#s2-body',{opacity:0,duration:0.5},5.0);" in out


def test_cut_boundaries_keep_the_models_own_exits_and_entrances():
    model = "tl.to('#s1-a',{opacity:0,duration:0.3},3.2);\ntl.from('#s2-a',{opacity:0,duration:0.3},3.9);\n"
    html = _make_html(
        [{"id": f"s{i + 1}", "start": s, "duration": d, "text": f"<b id='s{i + 1}-a'>x</b>"}
         for i, (s, d) in enumerate(WINDOWS)],
        extra_tweens=model,
    )
    plan = _make_plan(WINDOWS, ["cut", "cut", "push-left", "iris"]).model_copy(update={"html": html})
    out = inject_transitions(plan, float(DURATION)).html
    assert "tl.to('#s1-a',{opacity:0,duration:0.3},3.2);" in out
    assert "tl.from('#s2-a',{opacity:0,duration:0.3},3.9);" in out


def test_geometric_reveals_do_not_fade_the_incoming_scene():
    for name in ("panel-wipe", "iris", "push-left", "push-right", "split-slide"):
        plan = _make_plan(WINDOWS, ["cut", name, "cut", "cut"])
        out = inject_transitions(plan, float(DURATION)).html
        reveal = [line for line in out.splitlines() if line.startswith("tl.fromTo('#s2 .canvas'")]
        assert reveal and "opacity" not in reveal[0], name
        assert "tl.set('#s2 .canvas',{opacity:1},3.5000);" in out, name


def test_push_canvases_share_one_easing_curve_so_their_edges_do_not_overlap():
    for name in ("push-left", "push-right"):
        html = inject_transitions(_make_plan(WINDOWS, ["cut", name, "cut", "cut"]), float(DURATION)).html
        assert "tl.to('#s1 .canvas',{xPercent:" in html
        assert "ease:'power3.inOut'" in html.split("tl.to('#s1 .canvas'")[1].split(";")[0]
        assert "ease:'power3.inOut'" in html.split("tl.fromTo('#s2 .canvas'")[1].split(";")[0]


def test_flash_is_a_narrow_sweep_over_a_full_strength_wipe():
    html = inject_transitions(_make_plan(WINDOWS, ["cut", "colour-flash", "cut", "cut"]), float(DURATION)).html
    assert "width:5%" in html and "position:absolute;inset:0;background:var(--accent" not in html
    assert "tl.set('#s2 .canvas',{opacity:1},3.5000);" in html
    assert "clipPath:'inset(0 100% 0 0)'" in html


def test_zoom_reveals_opaque_headline_and_removes_fromto_exits():
    model = "tl.fromTo('#s1-title',{opacity:1},{opacity:0,duration:0.5},2.2);"
    plan = _make_plan(WINDOWS, ["cut", "zoom-through", "cut", "cut"], extra_tweens=model)
    html = inject_transitions(plan, float(DURATION)).html
    assert model not in html
    assert "tl.set('#s2 .canvas',{opacity:1},3.5000);" in html
    assert "clipPath:'inset(0 100% 0 0)'" in html
    assert "scale:0.7,opacity:0" not in html
