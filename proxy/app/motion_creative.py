"""Small, explainable checks on the director's storyboard.

HyperFrames owns timed clip visibility and motion_transitions writes legacy scene handoffs;
the local continuous-world composer owns its own. These checks cover the model's archetypes,
meaningful transition variety when used, and timed scene windows. HyperFrames' browser lint
runs afterwards.
"""
from __future__ import annotations

from html.parser import HTMLParser
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .motion_models import MotionPlan


TRANSITIONS = (
    "cut", "push-left", "push-right", "panel-wipe", "iris", "split-slide",
    "zoom-through", "blur-swap", "colour-flash",
)
ARCHETYPES = (
    "giant-numeral", "split-screen", "marquee", "masked-text", "stacked-words",
    "tile-reveal", "radial", "colour-block", "drawn-chart", "quote-card", "checklist",
)
_ALIASES = {
    "hard cut": "cut", "push left": "push-left", "push right": "push-right",
    "scale swap": "zoom-through", "crossfade": "blur-swap", "dissolve": "blur-swap",
    "color flash": "colour-flash", "colour flash": "colour-flash",
}


def normalize_transition(value: object) -> str:
    """Preserve a string field, but fail safely to a cut on unrecognised output."""
    name = str(value or "cut").strip().lower().replace("_", "-")
    name = _ALIASES.get(name, name)
    return name if name in TRANSITIONS else "cut"


class _Clips(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.windows: dict[str, tuple[float, float]] = {}

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "section":
            return
        values = dict(attrs)
        if "clip" not in values.get("class", "").split():
            return
        try:
            self.windows[values["id"]] = (float(values["data-start"]), float(values["data-duration"]))
        except (KeyError, TypeError, ValueError):
            return


def creative_problems(plan: MotionPlan) -> list[str]:
    """Return repairable storyboard errors in the director's own plan, before injection.

    The GSAP handoffs and overlaps are written by motion_transitions, so this checks only what
    the model controls: archetypes, transition variety and the scene windows.
    """
    problems: list[str] = []
    scenes = plan.scenes
    if len(scenes) < 2:
        return problems
    clips = _Clips()
    clips.feed(plan.html)
    # The existing soundtrack fallback also accepts compositions without timed scene
    # clips. With no visual boundaries, the storyboard only guides voice timing.
    if not clips.windows:
        return problems
    if scenes[0].archetype not in ARCHETYPES:
        problems.append(f"scene_archetype_unknown: scene 1 uses {scenes[0].archetype}")
    repeated = 1
    continuous_world = "data-continuous-world='1'" in plan.html or 'data-continuous-world="1"' in plan.html
    for index, (previous, current) in enumerate(zip(scenes, scenes[1:]), 2):
        if previous.archetype and current.archetype == previous.archetype:
            problems.append(f"scene_archetype_repeated: scenes {index - 1} and {index} use {current.archetype}")
        if current.archetype and current.archetype not in ARCHETYPES:
            problems.append(f"scene_archetype_unknown: scene {index} uses {current.archetype}")
        repeated = (repeated + 1 if current.transition == previous.transition else 1) if index > 2 else 1
        if repeated > 2 and not continuous_world:
            problems.append(f"transition_repeated: scene {index} repeats {current.transition} three times")
        previous_window = clips.windows.get(f"s{index - 1}")
        current_window = clips.windows.get(f"s{index}")
        if plan.concept and (not previous_window or not current_window):
            problems.append(f"scene_window_missing: scene {index} has no matching timed clip")
            continue
        if current_window and abs(current_window[0] - current.start) > 0.07:
            problems.append(f"scene_window_mismatch: scene {index} HTML start differs from plan")
        if current_window and not (current.duration - 0.07 <= current_window[1] <= current.duration + 0.5):
            problems.append(f"scene_window_mismatch: scene {index} HTML duration differs from plan")
        if previous_window and current_window and current.transition != "cut" and plan.concept:
            overlap = previous_window[0] + previous_window[1] - current_window[0]
            # Scenes should be back-to-back (overlap ~0) or have a small overlap (0.29-0.61).
            # The injector adds the overlap, so accept both.
            if overlap > 0.61:
                problems.append(f"scene_overlap: scene {index} has excessive overlap {overlap:.2f}s")
    return problems
