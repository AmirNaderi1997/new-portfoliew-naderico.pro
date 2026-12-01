"""Build a safe, deterministic HyperFrames document from a validated storyboard.

The compact storyboard path deliberately keeps executable HTML local. A text provider supplies
visual direction and copy/timing; this composer turns both into one connected world instead of
mapping every scene to an unrelated slide template.
"""
from __future__ import annotations

import html

from .motion_models import FormatSpec, MotionPlan, Scene
from .motion_dynamic import effect_markup, effect_tweens, motion_pace, resolved_effect
from .motion_produce import PRODUCE_CSS, is_produce_delivery, produce_colors, produce_markup, produce_tweens
from .motion_workflow import WORKFLOW_CSS, is_workflow, workflow_headline_size, workflow_markup, workflow_tweens
from . import motion_workflow_reference


_MODE_WORDS = {
    "landscape": ("mountain", "ridge", "mist", "fog", "dawn", "horizon", "landscape", "forest", "ocean", "cloud"),
    "typography": ("letter", "word", "type", "typography", "sentence", "quote"),
    "editorial": ("editorial", "article", "story", "page", "paper", "journal"),
    "data": ("data", "metric", "chart", "count", "number", "statistics"),
    "product": ("product", "interface", "workflow", "pipeline", "app", "software", "tool"),
}

# Deliberately small pictogram vocabulary. Model output selects a name; it never
# supplies SVG, script, URLs or unsupported brand artwork. Each glyph uses the
# same geometry and stroke language so a sequence feels like one designed film.
_SYMBOLS = {
    "moon": "<path d='M153 24a91 91 0 1 0 63 156A84 84 0 0 1 153 24Z'/>",
    "lamp": "<path d='M72 44h96l22 91H50Z'/><path d='M120 135v50m-45 10h90M56 24l-16-10m160 0-16 10'/>",
    "breath": "<path d='M36 82c28-33 58-33 86 0s58 33 86 0M36 120c28-33 58-33 86 0s58 33 86 0M36 158c28-33 58-33 86 0s58 33 86 0'/>",
    "clock": "<circle cx='120' cy='120' r='88'/><path d='M120 55v65l43 27'/>",
    "heart": "<path d='M120 203 35 119C-10 73 56 16 103 62l17 18 17-18c47-46 113 11 68 57Z'/>",
    "leaf": "<path d='M203 32C77 39 28 75 36 153c7 71 114 85 156 7 20-38 11-92 11-128ZM49 186c40-53 85-86 130-112'/>",
    "phone": "<rect x='69' y='18' width='102' height='204' rx='16'/><path d='M94 43h52M111 197h18'/>",
    "chart": "<path d='M38 201V43m0 158h171M65 165l43-47 34 22 53-75'/><circle cx='65' cy='165' r='6'/><circle cx='108' cy='118' r='6'/><circle cx='142' cy='140' r='6'/><circle cx='195' cy='65' r='6'/>",
    "spark": "<path d='m120 20 20 77 77 23-77 23-20 77-20-77-77-23 77-23Z'/>",
    "book": "<path d='M120 61C85 39 51 38 22 53v134c31-13 65-12 98 8 33-20 67-21 98-8V53c-29-15-63-14-98 8Zm0 0v134'/>",
    "shield": "<path d='M120 19 205 53v56c0 58-29 91-85 115-56-24-85-57-85-115V53Z'/>",
    "package": "<path d='m120 22 91 47v103l-91 47-91-47V69Zm-91 47 91 48 91-48m-91 48v102M74 44l92 50'/>",
    "star": "<path d='m120 20 28 67 72 5-55 46 18 70-63-38-63 38 18-70-55-46 72-5Z'/>",
}


def _symbol_markup(scenes: list[Scene]) -> str:
    parts = []
    for index, scene in enumerate(scenes, 1):
        drawing = _SYMBOLS.get(scene.visual_symbol)
        if drawing:
            parts.append(
                f"<svg class='subject-symbol' id='symbol-{index}' viewBox='0 0 240 240' "
                f"aria-hidden='true'>{drawing}</svg>"
            )
    return "".join(parts)


def _visual_mode(plan: MotionPlan) -> str:
    """Use Opus's explicit mode, with a backwards-compatible concept-text fallback."""
    mode = plan.concept.visual_mode
    if mode != "abstract":
        return mode
    description = f"{plan.concept.visual_metaphor} {plan.concept.motif}".lower()
    for candidate, words in _MODE_WORDS.items():
        if any(word in description for word in words):
            return candidate
    return "abstract"


def _world_markup(mode: str, title: str, has_background: bool, scenes: list[Scene]) -> str:
    background = (
        "<img id='bgimg' class='background-image' src='background.png' alt='' aria-hidden='true'>"
        if has_background else ""
    )
    if mode == "landscape":
        pieces = (
            "<div class='sun' id='sun'></div>"
            "<svg class='terrain' viewBox='0 0 1200 1000' preserveAspectRatio='none' aria-hidden='true'>"
            "<path class='ridge ridge-far' id='ridge-far' d='M-200 710 C0 620 95 660 210 590 "
            "S385 540 500 620 S700 505 825 560 S1040 500 1400 620 L1400 1100 L-200 1100 Z'/>"
            "<path class='ridge ridge-mid' id='ridge-mid' d='M-200 825 C-20 740 110 780 250 670 "
            "S440 650 575 720 S755 595 900 670 S1120 630 1400 700 L1400 1100 L-200 1100 Z'/>"
            "<path class='ridge ridge-near' id='ridge-near' d='M-200 925 C-25 820 105 855 260 785 "
            "S480 750 620 825 S850 720 1010 800 S1230 755 1400 835 L1400 1100 L-200 1100 Z'/></svg>"
            "<div class='fog fog-a' id='fog-a' data-layout-allow-overflow></div>"
            "<div class='fog fog-b' id='fog-b' data-layout-allow-overflow></div>"
            "<svg class='journey-map' viewBox='0 0 1200 700' preserveAspectRatio='none' data-layout-allow-overflow>"
            "<path class='journey-line' id='journey-line' pathLength='1' d='M35 590 C175 560 205 430 350 470 "
            "S535 330 660 405 S870 300 1165 238'/></svg>"
            "<div class='fog-curtain' id='fog-curtain' data-layout-allow-overflow></div>"
        )
    elif mode == "typography":
        ghost = html.escape(title.upper())
        pieces = (
            f"<div class='world-word word-a' id='word-a'>{ghost}</div>"
            f"<div class='world-word word-b' id='word-b'>{ghost}</div>"
            "<div class='journey-line' id='journey-line'></div>"
            "<div class='focus-disc' id='focus-disc'></div>"
        )
    elif mode == "editorial":
        pieces = (
            "<div class='editorial-rule rule-a' id='rule-a'></div>"
            "<div class='editorial-rule rule-b' id='rule-b'></div>"
            "<div class='editorial-arc' id='editorial-arc'></div>"
            "<div class='focus-disc' id='focus-disc'></div>"
        ) + _symbol_markup(scenes)
    else:
        # Abstract, data and product briefs all get a connected causal field. It never
        # pretends to be a browser/dashboard and carries no invented labels or metrics.
        pieces = (
            "<div class='journey-line' id='journey-line'></div>"
            "<div class='node node-a' id='node-a'></div><div class='node node-b' id='node-b'></div>"
            "<div class='node node-c' id='node-c'></div><div class='node node-d' id='node-d'></div>"
            "<div class='focus-disc' id='focus-disc'></div>"
        ) + _symbol_markup(scenes)
    return (f"{background}<div class='world world-{mode}' id='world' aria-hidden='true' "
            f"data-layout-allow-overflow>{pieces}</div>")


def _camera_values(motion: str) -> tuple[float, float, float, float, float, float]:
    return {
        "push": (-1, 1, 2, -2, 1.0, 1.18),
        "pullback": (-1, 1, 1, -1, 1.18, 1.0),
        "track": (-8, 8, 2, -2, 1.06, 1.1),
        "locked": (-0.5, 0.5, 0.5, -0.5, 1.03, 1.045),
        "drift": (-4, 4, 3, -3, 1.04, 1.13),
    }[motion]


def _beat_actions(scenes: list[Scene], mode: str) -> list[str]:
    """Give older storyboards a visible progression without another model call."""
    cycle = ("reveal", "travel", "shift", "gather") if mode == "landscape" else (
        "gather", "travel", "shift", "reveal"
    )
    actions = []
    for index, scene in enumerate(scenes):
        action = scene.visual_action
        if action == "auto":
            action = "resolve" if index == len(scenes) - 1 else cycle[index % len(cycle)]
        if actions and action == actions[-1]:
            action = cycle[index % len(cycle)]
        actions.append(action)
    return actions


def _world_tweens(mode: str, motion: str, duration: int, has_background: bool,
                  scenes: list[Scene]) -> list[str]:
    x0, x1, y0, y1, z0, z1 = _camera_values(motion)
    tweens: list[str] = []
    if mode == "landscape":
        # Start inside the landscape and move to a new destination for each beat.
        # The world stays mounted behind every clip; only its camera and objects move.
        x0, x1, y0, y1, z0, z1 = -10, 7, 7, -3, 1.34, 1.02
    tweens.append(f"tl.set('#world',{{xPercent:{x0},yPercent:{y0},scale:{z0}}},0);")
    if has_background:
        tweens.append(
            f"tl.fromTo('#bgimg',{{scale:1.02,xPercent:-1}},"
            f"{{scale:1.12,xPercent:1,duration:{duration},ease:'sine.inOut'}},0);"
        )
    actions = _beat_actions(scenes, mode)
    for index, (scene, action) in enumerate(zip(scenes, actions)):
        progress = (index + 1) / len(scenes)
        # Let the next environmental action begin just before its copy arrives.
        # The previous action has already settled, so camera tweens do not fight.
        start = max(0.0, float(scene.start) - .18) if index else 0.0
        travel = max(.35, min(float(scene.duration) * .62, float(scene.duration) - .5))
        camera_x = x0 + (x1 - x0) * progress + (3 if action == "travel" else 0)
        camera_y = y0 + (y1 - y0) * progress + (1.5 if action == "shift" else 0)
        camera_scale = z0 + (z1 - z0) * progress + (.04 if action == "gather" else 0)
        # Action finishes before the next beat. This gives each destination a readable hold.
        tweens.append(
            f"tl.to('#world',{{xPercent:{camera_x:.2f},"
            f"yPercent:{camera_y:.2f},"
            f"scale:{camera_scale:.3f},duration:{travel:.3f},"
            f"ease:'power2.inOut'}},{start:.3f});"
        )
        if mode == "landscape":
            # Parallax, thinning fog and the path all progress with the storyboard,
            # rather than completing in the opening seconds and freezing thereafter.
            pace = 1.2 if action == "travel" else .8 if action == "resolve" else 1.0
            tweens.extend([
                f"tl.to('#ridge-far',{{xPercent:{2 * progress * pace:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#ridge-mid',{{xPercent:{-4 * progress * pace:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#ridge-near',{{xPercent:{16 * progress * pace:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#fog-curtain',{{xPercent:{48 * progress:.1f},opacity:{max(0, .85 - progress * .95):.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#fog-a',{{xPercent:{18 * progress:.1f},opacity:{max(.08, .60 - progress * .48):.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#fog-b',{{xPercent:{-16 * progress:.1f},opacity:{max(.08, .55 - progress * .45):.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#sun',{{opacity:{max(0, (progress - .35) * 1.4):.2f},scale:{.78 + progress * .22:.2f},duration:{travel:.3f},ease:'sine.out'}},{start:.3f});",
                f"tl.to('#journey-line',{{strokeDashoffset:{1 - progress:.3f},opacity:{.2 + .7 * progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
            ])
            if action == "gather":
                tweens.extend([
                    f"tl.to('#fog-a',{{scaleX:.76,yPercent:-5,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                    f"tl.to('#fog-b',{{scaleX:.82,yPercent:4,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                ])
            elif action == "shift":
                tweens.append(
                    f"tl.to('#sun',{{xPercent:-14,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});"
                )
            if action in {"reveal", "gather", "resolve"}:
                # The foreground ridge opens or closes around the copy; this is a
                # visible change of depth, not another independent title slide.
                lift = -8 if action == "reveal" else 4 if action == "gather" else -3
                tweens.append(
                    f"tl.to('#ridge-near',{{yPercent:{lift},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});"
                )
        elif mode == "typography":
            tweens.extend([
                f"tl.to('#word-a',{{xPercent:{-10 + 18 * progress:.2f},opacity:{.07 + .09 * progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#word-b',{{xPercent:{10 - 18 * progress:.2f},opacity:{.05 + .07 * progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#journey-line',{{scaleX:{progress:.3f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
            ])
        elif mode == "editorial":
            # Editorial worlds contain rules and a circular focus, not the nodes
            # used by abstract/data/product compositions.
            tweens.extend([
                f"tl.to('#rule-a',{{scaleX:{.4 + .6 * progress:.3f},xPercent:{-8 + 16 * progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#rule-b',{{scaleX:{1 - .5 * progress:.3f},xPercent:{7 - 14 * progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#editorial-arc',{{rotation:{-25 + 50 * progress:.1f},scale:{.82 + .25 * progress:.3f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#focus-disc',{{xPercent:{-12 + 24 * progress:.1f},opacity:{.18 + .3 * progress:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
            ])
        else:
            node = ("a", "b", "c", "d")[index % 4]
            node_entrance = (
                f"tl.fromTo('#node-{node}',{{scale:.55,opacity:.18}},{{scale:1.12,opacity:1,duration:{travel * .64:.3f},ease:'power3.out'}},{start:.3f});"
                if index < 4 else
                f"tl.to('#node-{node}',{{scale:1.08,opacity:1,duration:{travel * .64:.3f},ease:'power3.out'}},{start:.3f});"
            )
            tweens.extend([
                f"tl.to('#journey-line',{{scaleX:{progress:.3f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                node_entrance,
                f"tl.to('#focus-disc',{{xPercent:{(index % 4 - 1.5) * 22:.1f},scale:{.8 + .3 * progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
            ])
            if action == "gather":
                tweens.append(
                    f"tl.to('#node-{node}',{{xPercent:{(1.5 - index % 4) * 28:.1f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});"
                )
            elif action == "shift":
                tweens.append(
                    f"tl.to('#focus-disc',{{rotation:28,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});"
                )
            elif action == "resolve":
                tweens.append(
                    f"tl.to('#focus-disc',{{rotation:0,opacity:.2,duration:{travel:.3f},ease:'sine.out'}},{start:.3f});"
                )
        if mode in {"abstract", "data", "product", "editorial"} and scene.visual_symbol != "none":
            # One focal subject changes while the underlying diagram stays mounted.
            # Prior subjects recede into the same field instead of resetting a slide.
            preceding = next((j for j in range(index - 1, -1, -1)
                              if scenes[j].visual_symbol != "none"), None)
            if preceding is not None:
                tweens.append(
                    f"tl.to('#symbol-{preceding + 1}',{{opacity:.16,scale:.76,xPercent:-26,"
                    f"duration:.45,ease:'power2.inOut'}},{start:.3f});"
                )
            origin = "xPercent:-60,scale:.7" if action == "travel" else (
                "rotation:-28,scale:.7" if action == "shift" else "scale:.56"
            )
            tweens.append(
                f"tl.fromTo('#symbol-{index + 1}',{{{origin},opacity:0}},"
                f"{{xPercent:0,rotation:0,scale:1,opacity:.92,duration:{min(1.15, travel * .68):.3f},"
                f"ease:'power3.out'}},{start:.3f});"
            )
    return tweens


def _style_mechanism(plan: MotionPlan) -> str:
    mechanism = plan.concept.mechanism
    if mechanism == "product_interaction" and plan.concept.asset_strategy != "supplied_authentic":
        mechanism = "assembly"
    # Old storyboards gain a fitting mechanism from their already validated mode.
    if mechanism == "spatial_journey":
        mechanism = {
            "editorial": "editorial_choreography", "typography": "editorial_choreography",
            "data": "data_causality",
        }.get(_visual_mode(plan), mechanism)
    return mechanism


def _mechanism_markup(plan: MotionPlan, title: str, has_background: bool, scenes: list[Scene], lang: str = "en") -> str:
    mechanism = _style_mechanism(plan)
    mode = _visual_mode(plan)
    background = (
        "<img id='bgimg' class='background-image' src='background.png' alt='' aria-hidden='true'>"
        if has_background else ""
    )
    if is_produce_delivery(plan):
        return f"{background}<div class='world mechanism-produce' id='world' aria-hidden='true' data-layout-allow-overflow>{produce_markup()}</div>"
    symbols = _symbol_markup(scenes)
    if mechanism == "spatial_journey":
        if mode == "landscape":
            pieces = (
                "<div class='sun' id='sun'></div>"
                "<svg class='terrain' viewBox='0 0 1200 1000' preserveAspectRatio='none'>"
                "<path class='ridge ridge-far' id='ridge-far' d='M-200 710 C0 620 95 660 210 590 S385 540 500 620 S700 505 825 560 S1040 500 1400 620 L1400 1100 L-200 1100 Z'/>"
                "<path class='ridge ridge-mid' id='ridge-mid' d='M-200 825 C-20 740 110 780 250 670 S440 650 575 720 S755 595 900 670 S1120 630 1400 700 L1400 1100 L-200 1100 Z'/>"
                "<path class='ridge ridge-near' id='ridge-near' d='M-200 925 C-25 820 105 855 260 785 S480 750 620 825 S850 720 1010 800 S1230 755 1400 835 L1400 1100 L-200 1100 Z'/></svg>"
                "<div class='fog fog-a' id='fog-a'></div><div class='fog fog-b' id='fog-b'></div>"
                "<div class='fog-curtain' id='fog-curtain'></div>"
            )
        else:
            pieces = ""
        pieces += (
            "<svg class='journey-map' viewBox='0 0 1200 700' preserveAspectRatio='none'>"
            "<path class='journey-line' id='journey-line' pathLength='1' d='M35 585 C185 570 235 225 420 260 S675 580 835 390 S1015 155 1165 205'/></svg>"
            "<i class='station station-a' id='station-a'></i><i class='station station-b' id='station-b'></i>"
            "<i class='station station-c' id='station-c'></i><i class='station station-d' id='station-d'></i>"
        ) + symbols
    elif mechanism == "object_transformation":
        pieces = (
            "<div class='morph-orbit orbit-a' id='orbit-a'></div><div class='morph-orbit orbit-b' id='orbit-b'></div>"
            "<div class='morph-shadow' id='morph-shadow'></div>"
            "<div class='morph-core' id='morph-core'><div class='morph-cut' id='morph-cut'></div></div>"
        ) + symbols
    elif mechanism == "assembly":
        if is_workflow(plan):
            return (
                f"{background}<div class='world mechanism-assembly' id='world' "
                "aria-hidden='true' data-layout-allow-overflow>"
                f"{workflow_markup(lang, plan.concept.items, plan.concept.team)}</div>"
            )
        pieces = (
            "<svg class='assembly-route' viewBox='0 0 1000 760' preserveAspectRatio='none'>"
            "<path id='assembly-route-line' pathLength='1' d='M95 180 C235 80 350 250 455 320 S665 460 805 325 S880 170 930 120'/></svg>"
            "<svg class='assembly-guides' id='assembly-guides' viewBox='0 0 1000 760' preserveAspectRatio='none'>"
            "<path pathLength='1' d='M100 100 L455 330'/><path pathLength='1' d='M900 160 L545 330'/></svg>"
            "<i class='assembly-stop stop-a' id='assembly-stop-a'></i><i class='assembly-stop stop-b' id='assembly-stop-b'></i>"
            "<i class='assembly-stop stop-c' id='assembly-stop-c'></i><i class='assembly-stop stop-d' id='assembly-stop-d'></i>"
            "<div class='assembly-axis axis-a' id='axis-a'></div><div class='assembly-axis axis-b' id='axis-b'></div>"
            "<div class='assembly-core' id='assembly-core'>"
            "<i class='frame-edge edge-a' id='edge-a'></i><i class='frame-edge edge-b' id='edge-b'></i>"
            "<i class='frame-edge edge-c' id='edge-c'></i><i class='frame-edge edge-d' id='edge-d'></i>"
            "<i class='core-part core-a' id='core-a'></i>"
            "<i class='core-part core-b' id='core-b'></i><i class='core-part core-c' id='core-c'></i>"
            "<i class='core-part core-d' id='core-d'></i></div>"
        )
    elif mechanism == "editorial_choreography":
        pieces = (
            "<div class='editorial-rule rule-a' id='rule-a'></div><div class='editorial-rule rule-b' id='rule-b'></div>"
            "<div class='editorial-arc' id='editorial-arc'></div>"
            f"<div class='editorial-ghost' id='editorial-ghost'>{html.escape(title.upper())}</div>"
            "<div class='editorial-block block-a' id='block-a'></div><div class='editorial-block block-b' id='block-b'></div>"
        ) + symbols
    elif mechanism == "data_causality":
        pieces = (
            "<div class='data-axis data-x' id='data-x'></div><div class='data-axis data-y' id='data-y'></div>"
            "<div class='data-bars'><i id='bar-1'></i><i id='bar-2'></i><i id='bar-3'></i><i id='bar-4'></i></div>"
            "<svg class='data-plot' viewBox='0 0 800 500'><path id='data-line' pathLength='1' d='M20 430 C160 410 190 310 310 330 S470 210 560 250 S690 100 780 80'/></svg>"
            "<div class='data-pulse' id='data-pulse'></div>"
        )
    else:
        pieces = "<div class='authentic-focus' id='authentic-focus'></div>" + symbols
    return (
        f"{background}<div class='world world-{mode} mechanism-{mechanism} "
        f"topology-{plan.concept.spatial_topology} language-{plan.concept.graphic_language}' "
        f"id='world' aria-hidden='true' data-layout-allow-overflow>{pieces}{effect_markup()}</div>"
    )


def _visual_assembly_tweens(duration: int, has_background: bool) -> list[str]:
    """One scale reveal, then four bounded joins in a persistent world."""
    step = duration * .20
    approach = max(.35, duration * .13)
    base = max(.07, duration * .02)
    reveal = min(base + approach * .35, duration * .12)
    edge_time = min(.62, max(.20, duration * .045))
    finish = base + 3 * step + approach * 1.30
    payoff = max(.28, duration * .09)
    tweens = [
        "tl.set('#world',{xPercent:0,yPercent:0,scale:1.46},0);",
        "tl.set('#assembly-core',{xPercent:0,yPercent:0,rotation:-11,scale:1.08,opacity:1},0);",
        f"tl.to('#world',{{scale:1,duration:{min(1.7, duration*.115):.3f},"
        "ease:'power3.inOut'},.18);",
        "tl.set('#core-a',{xPercent:40,yPercent:45,rotation:-25,scale:2.4,opacity:1},0);",
    ]
    if has_background:
        tweens.append(f"tl.fromTo('#bgimg',{{scale:1.02}},{{scale:1.1,duration:{duration},ease:'sine.inOut'}},0);")
    sources = (
        ("b", 135, -110, 28), ("c", -135, 140, -20), ("d", 135, 140, 24),
    )
    for part, x, y, rotation in sources:
        tweens.extend([
            f"tl.set('#core-{part}',{{xPercent:{x},yPercent:{y},rotation:{rotation},"
            "scale:1.12,opacity:0},0);",
            f"tl.to('#core-{part}',{{opacity:1,duration:{min(.60, duration*.06):.3f},"
            f"ease:'power2.out'}},{reveal:.3f});",
        ])
    for index, part in enumerate("abcd"):
        start = base + index * step
        part_approach = approach * (1.30 if part == "d" else 1.0)
        edge_axis = "scaleX" if part in "ad" else "scaleY"
        tweens.extend([
            f"tl.to('#core-{part}',{{xPercent:0,yPercent:0,rotation:0,scale:1,"
            f"duration:{part_approach:.3f},ease:'power3.inOut'}},{start:.3f});",
            f"tl.to('#edge-{part}',{{{edge_axis}:1,opacity:1,duration:{edge_time:.3f},"
            f"ease:'power2.inOut'}},{start+part_approach*.88:.3f});",
        ])
    tweens.extend([
        f"tl.to('#assembly-core',{{scale:1.36,rotation:0,duration:{payoff:.3f},"
        f"ease:'power3.out'}},{finish:.3f});",
        f"tl.to('#world',{{scale:1.04,duration:{payoff:.3f},"
        f"ease:'power3.out'}},{finish:.3f});",
    ])
    return tweens


def _mechanism_tweens(plan: MotionPlan, duration: int, has_background: bool, scenes: list[Scene], lang: str = "en") -> list[str]:
    mechanism = _style_mechanism(plan)
    mode = _visual_mode(plan)
    visual_only = all(not scene.text.strip() for scene in scenes)
    if is_produce_delivery(plan):
        return produce_tweens(duration)
    if mechanism == "assembly" and is_workflow(plan):
        return workflow_tweens(duration, has_background, [float(scene.start) for scene in plan.scenes],
                               rtl=lang == "fa", detailed=bool(plan.concept.items or plan.concept.team))
    if mechanism == "assembly" and visual_only:
        return _visual_assembly_tweens(duration, has_background)
    camera = {
        "follow": (-7, 7, 4, -3, 1.10, 1.04), "reveal": (-2, 2, 2, -2, 1.28, 1.02),
        "pullback": (-1, 1, 1, -1, 1.30, 1.0), "macro_push": (-1, 1, 2, -2, 1.0, 1.22),
        "lateral_track": (-10, 10, 1, -1, 1.08, 1.08), "locked_action": (-.5, .5, .5, -.5, 1.04, 1.04),
    }.get(plan.concept.camera_grammar, _camera_values(plan.concept.camera_motion))
    x0, x1, y0, y1, z0, z1 = camera
    if mode == "landscape" and mechanism == "spatial_journey":
        x0, x1, y0, y1, z0, z1 = -10, 7, 7, -3, 1.34, 1.02
    tweens = [f"tl.set('#world',{{xPercent:{x0},yPercent:{y0},scale:{z0}}},0);"]
    if has_background:
        tweens.append(f"tl.fromTo('#bgimg',{{scale:1.02}},{{scale:1.1,duration:{duration},ease:'sine.inOut'}},0);")
    actions = _beat_actions(scenes, mode)
    for index, (scene, action) in enumerate(zip(scenes, actions)):
        progress = (index + 1) / len(scenes)
        amplitude, travel_multiplier, beat_offset = motion_pace(plan.concept, index, len(scenes))
        start = max(0.0, float(scene.start) - .18 + beat_offset) if index else 0.0
        travel = max(.38, min(float(scene.duration) * .58 * travel_multiplier,
                               float(scene.duration) - .5))
        # Repeated adjacent keys are implicit in the scene timing: travel finishes early and the
        # destination holds until the next scene begins.
        cx = x0 + (x1 - x0) * progress
        cy = y0 + (y1 - y0) * progress
        cz = z0 + (z1 - z0) * progress
        if mechanism == "assembly":
            # Four unmistakable camera destinations track the accumulating object,
            # with a final pullback that reveals the completed system.
            cx, cy, cz = [(-2, 2, 1.08), (2, -1, 1.12), (-2, -2, 1.10), (0, 0, 1.0)][index % 4]
        # Energy changes travel distance around the same anchor. Depth changes
        # the lens range without shifting any copy or audio boundaries.
        depth = {"flat": .55, "layered": 1.0, "deep": 1.35}[plan.concept.depth]
        cx = x0 + (cx - x0) * amplitude
        cy = y0 + (cy - y0) * amplitude
        cz = z0 + (cz - z0) * depth
        tweens.append(f"tl.to('#world',{{xPercent:{cx:.2f},yPercent:{cy:.2f},scale:{cz:.3f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});")
        if mechanism == "spatial_journey":
            station = chr(97 + index % 4)
            tweens.extend([
                f"tl.to('#journey-line',{{strokeDashoffset:{1-progress:.3f},opacity:{.25+.7*progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#station-{station}',{{scale:1.35,opacity:1,duration:{travel*.45:.3f},ease:'back.out(1.4)'}},{start:.3f});",
            ])
            if mode == "landscape":
                tweens.extend([
                    f"tl.to('#ridge-far',{{xPercent:{2*progress:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                    f"tl.to('#ridge-mid',{{xPercent:{-4*progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                    f"tl.to('#ridge-near',{{xPercent:{-8*progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                    f"tl.to('#fog-a',{{xPercent:{18*progress:.1f},opacity:{max(.08,.60-progress*.48):.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                    f"tl.to('#fog-b',{{xPercent:{-16*progress:.1f},opacity:{max(.08,.55-progress*.45):.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                ])
                if index == 0:
                    tweens.append("tl.to('#fog-curtain',{opacity:0,duration:1,ease:'power2.out'},.1);")
                if action == "gather":
                    tweens.extend([
                        f"tl.to('#fog-a',{{scaleX:.76,yPercent:-5,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                        f"tl.to('#fog-b',{{scaleX:.82,yPercent:4,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                    ])
        elif mechanism == "object_transformation":
            tweens.extend([
                f"tl.to('#morph-core',{{rotation:{index*46-14},scale:{.74+progress*.42:.3f},borderRadius:'{50 if index%2 else 14}%',duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#morph-cut',{{xPercent:{-38+index*24},yPercent:{20-index*14},rotation:{index*-35},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#orbit-a',{{rotation:{index*82},scale:{.82+progress*.3:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
            ])
        elif mechanism == "assembly":
            # Each source is the actual final core part, animated from outside its
            # slot. No source/result crossfade can imply an attachment that did not
            # visibly happen. The assembled object persists between scene windows.
            core_x, core_y, core_scale = [(-28, -20, .62), (24, -6, .86), (-22, 20, 1.10), (0, -8, 1.08)][index % 4]
            stop = chr(97 + index % 4)
            tweens.extend([
                f"tl.to('#assembly-core',{{xPercent:{core_x},yPercent:{core_y},scale:{core_scale},"
                f"rotation:{index*22-12},opacity:1,duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#assembly-stop-{stop}',{{scale:1.45,opacity:1,duration:{travel*.45:.3f},"
                f"ease:'back.out(1.4)'}},{start:.3f});",
                f"tl.to('#assembly-route-line',{{strokeDashoffset:{(1 if index < 2 else .08 if index == 2 else 0):.3f},"
                f"opacity:{0 if index < 2 else 1},duration:{travel:.3f},"
                f"ease:'power2.inOut'}},{start:.3f});",
            ])
            if index == 1:
                tweens.extend([
                    f"tl.to('#assembly-guides',{{opacity:.72,duration:.35,ease:'sine.out'}},{start:.3f});",
                    f"tl.to('#assembly-guides path',{{strokeDashoffset:0,duration:{travel*.82:.3f},"
                    f"ease:'power2.inOut'}},{start+.08:.3f});",
                ])
            elif index == 2:
                tweens.append(
                    f"tl.to('#assembly-guides',{{opacity:0,duration:.42,ease:'sine.in'}},{start:.3f});"
                )
            if index < len(scenes) - 1:
                # A quiet continuation during the copy hold keeps the same object
                # alive between assembly steps without destabilizing the next beat.
                hold = max(.25, min(.8, float(scene.duration) - travel - .4))
                tweens.append(
                    f"tl.to('#assembly-core',{{rotation:{index*22-6},duration:{hold:.3f},"
                    f"ease:'sine.inOut'}},{start+travel:.3f});"
                )
            part_start = round(index * 4 / len(scenes))
            part_end = round((index + 1) * 4 / len(scenes))
            for part_index in range(part_start, part_end):
                part = chr(97 + part_index)
                source_x, source_y, source_rotation = (
                    (-260, -190, -28), (270, -190, 28),
                    (-260, 230, -20), (270, 230, 24),
                )[part_index]
                approach = max(.65, travel * .76)
                enter_at = start + .12 + (part_index - part_start) * .12
                tweens.append(
                    f"tl.fromTo('#core-{part}',{{xPercent:{source_x},yPercent:{source_y},"
                    f"rotation:{source_rotation},scale:1.12,opacity:1}},"
                    f"{{xPercent:0,yPercent:0,rotation:0,scale:1,opacity:1,"
                    f"duration:{approach:.3f},ease:'power3.inOut',immediateRender:false}},{enter_at:.3f});"
                )
            if index == len(scenes) - 1:
                tweens.extend([
                    f"tl.to('#assembly-core',{{xPercent:0,yPercent:-18,rotation:0,scale:1.34,"
                    f"duration:{max(.6, travel*.72):.3f},ease:'power3.out'}},{start+travel*.58:.3f});",
                    f"tl.to('.assembly-axis',{{opacity:0,duration:.4,ease:'none'}},{start+travel*.64:.3f});",
                ])
        elif mechanism == "editorial_choreography":
            tweens.extend([
                f"tl.to('#rule-a',{{xPercent:{-10+20*progress:.2f},scaleX:{.35+.65*progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#rule-b',{{xPercent:{10-20*progress:.2f},scaleX:{.9-.35*progress:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
                f"tl.to('#editorial-arc',{{rotation:{-22+44*progress:.2f},scale:{.86+.2*progress:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#editorial-ghost',{{xPercent:{-18+28*progress:.2f},yPercent:{8-16*progress:.2f},opacity:{.08+progress*.12:.2f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
            ])
        elif mechanism == "data_causality":
            bar = index % 4 + 1
            tweens.extend([
                f"tl.to('#bar-{bar}',{{scaleY:{.35+progress*.65:.2f},opacity:1,duration:{travel*.68:.3f},ease:'power3.out'}},{start:.3f});",
                f"tl.to('#data-line',{{strokeDashoffset:{1-progress:.3f},duration:{travel:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#data-pulse',{{xPercent:{index*74-110},yPercent:{80-index*48},scale:{.8+progress*.4:.2f},duration:{travel:.3f},ease:'sine.inOut'}},{start:.3f});",
            ])
        if mechanism != "assembly" and scene.visual_symbol in _SYMBOLS:
            origin = "xPercent:-60,scale:.7" if action == "travel" else "rotation:-24,scale:.7" if action == "shift" else "scale:.56"
            tweens.append(f"tl.fromTo('#symbol-{index+1}',{{{origin},opacity:0}},{{xPercent:0,rotation:0,scale:1,opacity:.94,duration:{min(1.1,travel*.68):.3f},ease:'power3.out'}},{start:.3f});")
            if index:
                tweens.append(f"tl.to('#symbol-{index}',{{opacity:0,duration:.18,ease:'none'}},{start:.3f});")
    return tweens + effect_tweens(plan.concept, mechanism, scenes)


def _luminance(color: str) -> float:
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in channels]
    return .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2]


def _surface_colors(plan: MotionPlan) -> tuple[str, str, str, str]:
    colors = list(plan.palette)
    accent = colors[2]
    secondary = colors[3] if len(colors) > 3 else accent
    dark = min(colors, key=_luminance)
    light = max(colors, key=_luminance)
    if plan.concept.surface in {"clean_dark", "dark_grid"}:
        return (dark if _luminance(dark) < .14 else "#151719", light if _luminance(light) > .55 else "#F4F0E8", accent, secondary)
    return (light if _luminance(light) > .68 else "#F4F0E8", dark if _luminance(dark) < .20 else "#17202A", accent, secondary)


def compose_storyboard(plan: MotionPlan, spec: FormatSpec, duration: int, *, lang: str, footage: bool = False) -> str:
    """Compose a connected, camera-led world from a bounded model storyboard."""
    bg, fg, accent, secondary = _surface_colors(plan)
    font = plan.fonts[0] if plan.fonts else ("Vazirmatn" if lang == "fa" else "Inter")
    direction = "rtl" if lang == "fa" else "ltr"
    mode = _visual_mode(plan)
    has_background = bool(plan.background_image_prompt) and not footage
    mechanism = _style_mechanism(plan)
    visual_only = all(not scene.text.strip() for scene in plan.scenes)
    workflow = mechanism == "assembly" and is_workflow(plan)
    produce = is_produce_delivery(plan) and not footage
    workflow = workflow and not footage
    if produce:
        accent, secondary = produce_colors(plan.palette)
    world = _mechanism_markup(plan, "" if visual_only else plan.title, has_background, plan.scenes, lang)
    scene_html: list[str] = []
    tweens = _mechanism_tweens(plan, duration, has_background, plan.scenes, lang) if not footage else []
    if footage:
        world = (f"<video id='bgvideo' class='background-video' src='footage.mp4' muted playsinline "
                 f"preload='auto' data-start='0' data-duration='{duration}' data-track-index='0'></video>")
    zones = {
        "path": ("zone-left", "zone-right", "zone-center"),
        "orbit": ("zone-center", "zone-left", "zone-right"),
        "wall": ("zone-left", "zone-left", "zone-right"),
        "diagonal": ("zone-right", "zone-center", "zone-left"),
        "split_field": ("zone-left", "zone-right", "zone-left"),
        "layered_depth": ("zone-center", "zone-right", "zone-left"),
    }[plan.concept.spatial_topology]
    if mechanism == "assembly":
        zones = ("zone-center", "zone-left", "zone-left", "zone-center")
    actions = _beat_actions(plan.scenes, mode)
    # Copy never enters from outside its safe box: lateral and clip-path entrances
    # exposed isolated glyphs for several frames in the rendered MP4.
    entrances = (
        ("y:24,opacity:0", "power3.out", 0.42),
        ("y:-18,opacity:0", "power2.out", 0.40),
        ("scale:.96,opacity:0", "sine.out", 0.44),
        ("y:16,opacity:0", "circ.out", 0.40),
    )
    for index, scene in enumerate(plan.scenes, 1):
        scene_id = f"s{index}"
        if visual_only:
            # HyperFrames still needs each timed clip for scene boundaries, while
            # the one persistent world carries the whole visual-only film.
            scene_html.append(
                f"<section class='clip scene' id='{scene_id}' "
                f"data-start='{scene.start:g}' data-duration='{scene.duration:g}'>"
                "<div class='canvas'></div></section>"
            )
            continue
        copy = html.escape(scene.text, quote=True)
        zone = zones[(index - 1) % len(zones)]
        archetype = scene.archetype if scene.archetype in {
            "giant-numeral", "split-screen", "marquee", "masked-text", "stacked-words",
            "tile-reveal", "radial", "colour-block", "drawn-chart", "quote-card", "checklist",
        } else "masked-text"
        action = actions[index - 1]
        copy_style = ""
        if produce and index == len(plan.scenes) and len(scene.text) > 26:
            # Keep a typical Persian brand+CTA in two lines above its caption.
            # Preserve exact wording; long-copy jobs still pass the layout gate.
            size = (96 if spec.height >= spec.width * 1.5 else 80) if len(scene.text) <= 40 else 64
            copy_style = f" style='font-size:{size}px'"
        if workflow and (size := workflow_headline_size(scene.text, spec.height < spec.width * 1.5)):
            copy_style = f" style='--wf-size:{size}px'"
        scene_html.append(
            f"<section class='clip scene {html.escape(scene.archetype)}' id='{scene_id}' "
            f"data-start='{scene.start:g}' data-duration='{scene.duration:g}'>"
            "<div class='canvas'>"
            f"<div class='safe {zone} type-{archetype} action-{action}'>"
            f"<span class='motion-mark' aria-hidden='true'></span><h1 class='headline'{copy_style}>{copy}</h1>"
            "</div></div></section>"
        )
        entrance = float(scene.start) + (0 if index == 1 else .08)
        state, ease, speed = entrances[(index - 1) % len(entrances)]
        # HyperFrames owns clip visibility. Fade only the copy in inactive clips;
        # the transition injector needs to animate each full-frame canvas.
        tweens.append(
            f"tl.fromTo('#{scene_id} .safe',{{autoAlpha:0}},"
            f"{{autoAlpha:1,duration:.08,ease:'none'}},{entrance:g});"
        )
        tweens.append(
            f"tl.from('#{scene_id} .headline',{{{state},duration:{speed},ease:'{ease}'}},{entrance:g});"
        )
        tweens.append(
            f"tl.fromTo('#{scene_id} .motion-mark',{{scaleX:0,opacity:.15}},"
            f"{{scaleX:1,opacity:1,duration:{min(.75, float(scene.duration) * .28):.3f},"
            f"ease:'power3.out'}},{entrance + .14:g});"
        )
        next_start = float(plan.scenes[index].start) if index < len(plan.scenes) else float(duration)
        if index < len(plan.scenes):
            exit_at = max(entrance + .08, next_start - .30)
            tweens.append(
                f"tl.to('#{scene_id} .safe',{{autoAlpha:0,duration:.20,ease:'none'}},{exit_at:g});"
            )

    symbol_size = 330 if spec.height > 1350 else 220
    symbol_top = "23%" if spec.height > 1350 else "17%"
    style = f"""
:root{{--bg:{bg};--fg:{fg};--accent:{accent};--secondary:{secondary}}}
html,body{{margin:0;background:var(--bg);color:var(--fg);font-family:'{font}',sans-serif}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;background:var(--bg)}}
#root.surface-light_grid,#root.surface-dark_grid{{background-color:var(--bg);background-image:linear-gradient(color-mix(in srgb,var(--fg) 7%,transparent) 1px,transparent 1px),linear-gradient(90deg,color-mix(in srgb,var(--fg) 7%,transparent) 1px,transparent 1px);background-size:72px 72px}}
.background-image{{position:absolute;inset:-4%;width:108%;height:108%;object-fit:cover;opacity:.55}}
.world{{position:absolute;left:-22%;top:-12%;width:144%;height:124%;overflow:hidden;transform-origin:50% 55%}}
.visual-only .world.mechanism-assembly{{top:0;width:150%;left:-25%}}
.visual-only .assembly-core{{left:34%;width:32%;opacity:1;border:0}}
.visual-only .assembly-axis,.visual-only .assembly-stop,.visual-only .assembly-route,.visual-only .assembly-guides{{display:none}}
.scene{{position:absolute;inset:0}}.canvas{{position:absolute;inset:0;overflow:hidden;background:transparent}}
.safe{{position:absolute;left:{spec.safe_side}px;right:{spec.safe_side}px;top:{spec.safe_top}px;bottom:{spec.safe_bottom}px;display:flex;flex-direction:column;justify-content:center;gap:26px;overflow:hidden;visibility:hidden;opacity:0}}
.zone-left{{align-items:flex-start;text-align:{'right' if direction == 'rtl' else 'left'}}}
.zone-right{{align-items:flex-end;text-align:{'left' if direction == 'rtl' else 'right'}}}
.zone-center{{align-items:center;text-align:center}}
.headline{{font:700 clamp(72px,9.6vw,104px)/1.06 '{font}',sans-serif;letter-spacing:-.035em;max-width:820px;margin:0;overflow-wrap:anywhere;text-wrap:balance;color:var(--fg)}}
.motion-mark{{display:block;width:clamp(100px,21vw,220px);height:8px;border-radius:999px;background:var(--accent);transform-origin:{'right' if direction == 'rtl' else 'left'} center}}
.type-quote-card .headline{{font-weight:500;font-style:italic;max-width:760px}}
.type-giant-numeral .headline,.type-stacked-words .headline{{font-weight:800;letter-spacing:-.055em}}
.type-marquee .headline,.type-colour-block .headline{{text-transform:uppercase}}
.type-radial .motion-mark{{width:70px;height:70px;border:7px solid var(--accent);background:transparent;border-radius:50%}}
.action-resolve .motion-mark{{width:clamp(170px,34vw,350px)}}
.world-landscape ~ .scene .safe{{justify-content:flex-start;padding-top:19%}}
.world-landscape ~ .scene .zone-right{{padding-top:37%}}
.world-landscape ~ .scene .zone-center{{padding-top:10%}}
.sun{{position:absolute;left:58%;top:23%;width:230px;height:230px;border-radius:50%;background:var(--accent);opacity:0;transform:scale(.78)}}
.terrain{{position:absolute;inset:0;width:100%;height:100%;overflow:visible}}
.ridge{{transform-origin:center bottom}}
.ridge-far{{fill:color-mix(in srgb,var(--secondary) 48%,var(--bg))}}
.ridge-mid{{fill:color-mix(in srgb,var(--fg) 31%,var(--bg))}}
.ridge-near{{fill:color-mix(in srgb,var(--fg) 72%,var(--bg))}}
.fog{{position:absolute;left:-20%;width:140%;height:130px;border-radius:50%;background:color-mix(in srgb,var(--secondary) 62%,var(--bg))}}
.fog-a{{top:43%}}.fog-b{{top:57%;height:190px}}
.fog-curtain{{position:absolute;inset:-8%;background:color-mix(in srgb,var(--secondary) 78%,var(--bg));opacity:.96}}
.journey-line{{position:absolute;left:9%;right:9%;top:54%;height:5px;background:var(--accent);transform-origin:{'right' if direction == 'rtl' else 'left'} center;transform:scaleX(0)}}
.journey-map{{position:absolute;left:26%;top:27%;width:48%;height:50%;overflow:visible}}
.world-landscape .journey-line{{fill:none;stroke:var(--accent);stroke-width:5;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;transform:none}}
.node{{position:absolute;width:86px;height:86px;border-radius:50%;background:var(--bg);border:14px solid var(--accent);opacity:.12;transform:scale(.55)}}
.node-a{{left:12%;top:59%}}.node-b{{left:36%;top:59%}}.node-c{{left:61%;top:59%}}.node-d{{left:84%;top:59%}}
.focus-disc{{position:absolute;left:39%;top:{symbol_top};width:{symbol_size}px;height:{symbol_size}px;border-radius:50%;border:5px solid var(--accent);opacity:.26}}
.world:not(.world-landscape):not(.world-typography) .journey-line{{top:62%;height:4px}}
.subject-symbol{{position:absolute;left:39%;top:{symbol_top};width:{symbol_size}px;height:{symbol_size}px;overflow:visible;fill:none;stroke:var(--accent);stroke-width:10;stroke-linecap:round;stroke-linejoin:round;opacity:0;filter:drop-shadow(0 18px 28px rgba(0,0,0,.2))}}
.world-word{{position:absolute;left:-8%;width:116%;font:700 330px/.9 '{font}',sans-serif;white-space:nowrap;color:var(--fg)}}.word-a{{top:19%}}.word-b{{top:57%}}
.editorial-rule{{position:absolute;height:6px;background:var(--accent);width:74%;left:13%}}.rule-a{{top:31%}}.rule-b{{top:69%}}
.editorial-arc{{position:absolute;left:21%;top:23%;width:58%;height:54%;border:6px solid var(--fg);border-radius:50%;opacity:.24}}
.station{{position:absolute;width:58px;height:58px;border-radius:50%;background:var(--bg);border:10px solid var(--accent);opacity:.18;transform:scale(.65)}}
.station-a{{left:9%;top:68%}}.station-b{{left:34%;top:35%}}.station-c{{left:62%;top:55%}}.station-d{{left:85%;top:25%}}
.mechanism-spatial_journey .journey-line{{fill:none;stroke:var(--accent);stroke-width:8;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;background:none;transform:none}}
.morph-core{{position:absolute;left:31%;top:25%;width:38%;aspect-ratio:1;background:var(--accent);border-radius:14%;overflow:hidden}}
.morph-cut{{position:absolute;inset:22%;background:var(--bg);border-radius:50%}}
.morph-orbit{{position:absolute;left:22%;top:17%;width:56%;aspect-ratio:1;border:5px solid var(--fg);border-radius:50%;opacity:.16}}
.orbit-b{{left:29%;top:24%;width:42%;border-style:dashed}}.morph-shadow{{position:absolute;left:26%;top:66%;width:48%;height:34px;border-radius:50%;background:var(--fg);opacity:.12}}
.assembly-route{{position:absolute;left:12%;top:14%;width:76%;height:64%;overflow:visible}}.assembly-route path{{fill:none;stroke:var(--accent);stroke-width:6;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;opacity:0}}
.assembly-guides{{position:absolute;left:12%;top:14%;width:76%;height:64%;overflow:visible;opacity:0}}
.assembly-guides path{{fill:none;stroke:var(--fg);stroke-width:5;stroke-dasharray:1;stroke-dashoffset:1;opacity:.55}}
.assembly-stop{{position:absolute;width:34px;height:34px;border-radius:50%;border:7px solid var(--accent);background:var(--bg);opacity:.2;transform:scale(.7)}}.stop-a{{left:18%;top:27%}}.stop-b{{left:43%;top:42%}}.stop-c{{left:64%;top:55%}}.stop-d{{left:80%;top:25%}}
.assembly-core{{position:absolute;left:38%;top:30%;width:24%;aspect-ratio:1;border:14px solid var(--accent);background:transparent;opacity:0;overflow:visible;transform-origin:center}}
.frame-edge{{position:absolute;background:var(--accent);opacity:0;pointer-events:none}}.edge-a{{left:-14px;right:-14px;top:-17px;height:20px;transform:scaleX(0);transform-origin:left center}}.edge-b{{right:-17px;top:-14px;bottom:-14px;width:20px;transform:scaleY(0);transform-origin:center top}}.edge-c{{left:-17px;top:-14px;bottom:-14px;width:20px;transform:scaleY(0);transform-origin:center bottom}}.edge-d{{left:-14px;right:-14px;bottom:-17px;height:20px;transform:scaleX(0);transform-origin:right center}}
.core-part{{position:absolute;opacity:0;transform:scale(.2);background:var(--accent)}}.core-a{{left:8%;top:8%;width:38%;height:38%}}.core-b{{right:8%;top:8%;width:38%;height:38%;border-radius:50%}}.core-c{{left:8%;bottom:8%;width:38%;height:38%;border-radius:50%}}.core-d{{right:8%;bottom:8%;width:38%;height:38%}}
.assembly-axis{{position:absolute;background:var(--fg);opacity:.12}}.axis-a{{left:10%;right:10%;top:49%;height:4px}}.axis-b{{top:12%;bottom:12%;left:50%;width:4px}}
.mechanism-assembly ~ .scene .safe{{justify-content:flex-end;padding-bottom:12%}}.mechanism-assembly ~ .scene .headline{{max-width:760px}}
.editorial-ghost{{position:absolute;left:-8%;top:37%;width:116%;font:800 220px/.86 '{font}',sans-serif;white-space:nowrap;color:var(--fg);opacity:.08}}
.editorial-block{{position:absolute;background:var(--secondary);opacity:.3}}.block-a{{left:10%;top:14%;width:25%;height:17%}}.block-b{{right:9%;bottom:16%;width:38%;height:20%}}
.data-axis{{position:absolute;background:var(--fg);opacity:.28}}.data-x{{left:16%;right:10%;bottom:23%;height:5px}}.data-y{{left:16%;top:18%;bottom:23%;width:5px}}
.data-bars{{position:absolute;left:23%;right:16%;top:23%;bottom:23%;display:flex;align-items:flex-end;gap:7%}}.data-bars i{{flex:1;height:82%;background:var(--secondary);transform:scaleY(.08);transform-origin:center bottom;opacity:.22}}.data-bars i:nth-child(2n){{background:var(--accent)}}
.data-plot{{position:absolute;left:18%;top:22%;width:72%;height:54%;overflow:visible}}.data-plot path{{fill:none;stroke:var(--accent);stroke-width:8;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1}}
.data-pulse{{position:absolute;left:50%;top:50%;width:42px;height:42px;border-radius:50%;background:var(--accent)}}
.mechanism-data_causality ~ .scene .safe{{justify-content:flex-start}}
.dynamic-focus{{position:absolute;left:46%;top:44%;width:8%;aspect-ratio:1;border:7px solid var(--accent);border-radius:12%;opacity:0;pointer-events:none;box-sizing:border-box;filter:drop-shadow(0 10px 12px rgba(0,0,0,.12))}}
.dynamic-occluder{{position:absolute;left:37%;top:35%;width:26%;height:30%;background:var(--secondary);border-radius:18%;opacity:0;pointer-events:none;transform:rotate(-12deg)}}
.language-cut_paper .morph-core{{border-radius:4px;transform:rotate(-3deg)}}
.language-outlined_technical .morph-core{{background:transparent;border:7px solid var(--accent)}}
.language-editorial .subject-symbol{{stroke-width:6}}
.topology-diagonal .data-bars{{transform:skewY(-8deg)}}.topology-split_field .morph-core{{left:12%}}.topology-layered_depth .editorial-block{{transform:rotate(-8deg)}}
"""
    style += (motion_workflow_reference.WORKFLOW_CSS
              if workflow and not (plan.concept.items or plan.concept.team) else WORKFLOW_CSS)
    if footage:
        style += (".background-video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}"
                  "#root{background:#101014;background-image:none}"
                  ".headline{color:#fff;background:rgb(0 0 0 / .35);padding:18px 24px;border-radius:12px;"
                  "width:fit-content;max-width:100%;text-shadow:none}"
                  ".safe{z-index:1}.motion-mark{display:none}")
    if font == "Bebas Neue":
        # Bebas ships one weight; a synthesized bold smears its strokes (a stray bar on D).
        style += (".headline,.world-word,.editorial-ghost{font-weight:400!important;letter-spacing:.01em!important}"
                  "html,body{font-synthesis:none}")
    if produce:
        style += PRODUCE_CSS
    return (
        f"<!doctype html><html lang='{lang}' dir='{direction}'><head><meta charset='UTF-8'>"
        f"<title>{html.escape(plan.title)}</title><style>{style}</style></head><body>"
        f"<div id='root' data-composition-id='main' data-start='0' data-width='{spec.width}' "
        f"data-height='{spec.height}' data-duration='{duration}' data-continuous-world='1' "
        f"data-style-mechanism='{mechanism}' data-transition-grammar='{plan.concept.transition_grammar}' "
        f"data-accent-effect='{resolved_effect(plan.concept)}' "
        f"data-native-handoffs='{1 if workflow or produce else 0}' "
        f"class='surface-{plan.concept.surface}{' workflow-film' if workflow else ''}{' workflow-compact' if workflow and spec.height < spec.width * 1.5 else ''}{' produce-film' if produce else ''}{' produce-compact' if produce and spec.height < spec.width * 1.5 else ''}{' visual-only' if visual_only else ''}'>{world}"
        + "".join(scene_html) + "</div><script>const tl=gsap.timeline({paused:true});"
        + "".join(tweens) + "window.__timelines['main']=tl;</script></body></html>"
    )
