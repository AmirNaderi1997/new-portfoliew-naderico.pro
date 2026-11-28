"""Bounded, deterministic effects for connected HyperFrames compositions.

The director selects vocabulary, never executable animation. Every accent belongs to
the shared world and every handoff is timed from the original scene windows.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from .motion_style import DEFAULT_EFFECTS

if TYPE_CHECKING:
    from .motion_models import CreativeConcept, Scene


def resolved_effect(concept: "CreativeConcept") -> str:
    return (DEFAULT_EFFECTS.get(concept.mechanism, "trace")
            if concept.accent_effect == "auto" else concept.accent_effect)


def motion_pace(concept: "CreativeConcept", index: int, count: int) -> tuple[float, float, float]:
    """Return camera amplitude, travel duration multiplier, and bounded beat offset."""
    amplitude = {"low": .82, "medium": 1.0, "high": 1.14}[concept.energy]
    travel = {"low": 1.12, "medium": 1.0, "high": .88}[concept.energy]
    if concept.rhythm == "building":
        amplitude *= .88 + .12 * (index + 1) / max(1, count)
    elif concept.rhythm == "syncopated" and index % 2:
        travel *= .86
    offset = .08 if concept.rhythm == "syncopated" and index % 2 else 0.0
    return amplitude, travel, offset


def effect_markup() -> str:
    # A focal marker belongs to the persistent world. Occlusion is a world foreground
    # surface; both sit behind all text and never create a full-screen slide.
    return (
        "<i class='dynamic-focus' id='dynamic-focus'></i>"
        "<i class='dynamic-occluder' id='dynamic-occluder'></i>"
    )


def effect_tweens(concept: "CreativeConcept", mechanism: str, scenes: list["Scene"]) -> list[str]:
    """One restrained effect tied to each beat's actual world subject."""
    effect = resolved_effect(concept)
    tweens: list[str] = []
    for index, scene in enumerate(scenes):
        start = float(scene.start) + min(.42, float(scene.duration) * .18)
        span = min(.52, max(.28, float(scene.duration) * .22))
        if effect == "trace":
            target = {
                "spatial_journey": "#journey-line", "assembly": "#assembly-route-line",
                "data_causality": "#data-line", "editorial_choreography": "#rule-a",
                "object_transformation": "#orbit-a",
            }.get(mechanism)
            if target:
                tweens.append(
                    f"tl.to('{target}',{{opacity:.95,duration:{span:.3f},ease:'sine.out'}},{start:.3f});"
                )
        elif effect == "pulse":
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{scale:.68,opacity:0}},"
                f"{{scale:1,opacity:.72,duration:{span:.3f},ease:'power2.out'}},{start:.3f});",
                f"tl.to('#dynamic-focus',{{opacity:0,duration:.24,ease:'none'}},{start+span:.3f});",
            ])
        elif effect == "slice":
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{scaleX:.12,opacity:0}},"
                f"{{scaleX:1,opacity:.72,duration:{span:.3f},ease:'power3.out'}},{start:.3f});",
                f"tl.to('#dynamic-focus',{{opacity:0,duration:.20,ease:'none'}},{start+span:.3f});",
            ])
        elif effect == "assemble" and mechanism != "assembly":
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{xPercent:-80,scale:.6,opacity:0}},"
                f"{{xPercent:0,scale:1,opacity:.66,duration:{span:.3f},ease:'power3.out'}},{start:.3f});",
                f"tl.to('#dynamic-focus',{{opacity:0,duration:.20,ease:'none'}},{start+span:.3f});",
            ])
        elif effect == "focus_shift":
            x = (-42, 42, -20, 20)[index % 4]
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{xPercent:{-x},opacity:0}},"
                f"{{xPercent:{x},opacity:.66,duration:{span:.3f},ease:'power2.inOut'}},{start:.3f});",
                f"tl.to('#dynamic-focus',{{opacity:0,duration:.20,ease:'none'}},{start+span:.3f});",
            ])
    return tweens


def continuous_handoff_tweens(concept: "CreativeConcept", scenes: list["Scene"]) -> list[str]:
    """Five grammar-specific handoffs; no scene-window or narration retiming."""
    grammar = concept.transition_grammar
    strength = {"subtle": .78, "balanced": 1.0, "bold": 1.16}[concept.transition_strength]
    tweens: list[str] = []
    for index, scene in enumerate(scenes[1:], 1):
        boundary = float(scene.start)
        handoff = min(.62, max(.34, float(scene.duration) * .16))
        t = max(0.0, boundary - handoff * .55)
        if grammar == "camera_bridge":
            # A focus bracket travels with the shared camera through the next world area.
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{xPercent:{-250*strength:.1f},scale:.74,opacity:0}},"
                f"{{xPercent:{250*strength:.1f},scale:1,opacity:.64,duration:{handoff:.3f},"
                f"ease:'power2.inOut'}},{t:.3f});",
            ])
        elif grammar == "object_morph":
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{borderRadius:'8%',rotation:-25,scale:.7,opacity:0}},"
                f"{{borderRadius:'50%',rotation:45,scale:{1.12*strength:.2f},opacity:.7,"
                f"duration:{handoff:.3f},ease:'power2.inOut'}},{t:.3f});",
            ])
        elif grammar == "match_move":
            direction = -1 if index % 2 else 1
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{xPercent:{direction*-370*strength:.1f},"
                f"yPercent:{direction*20:.1f},opacity:0}},"
                f"{{xPercent:{direction*370*strength:.1f},yPercent:{direction*-20:.1f},"
                f"opacity:.76,duration:{handoff:.3f},ease:'power2.inOut'}},{t:.3f});",
            ])
        elif grammar == "occlusion":
            tweens.extend([
                f"tl.fromTo('#dynamic-occluder',{{xPercent:{-170*strength:.1f},opacity:0}},"
                f"{{xPercent:{170*strength:.1f},opacity:.72,duration:{handoff:.3f},"
                f"ease:'power2.inOut'}},{t:.3f});",
                f"tl.to('#dynamic-occluder',{{opacity:0,duration:.12,ease:'none'}},"
                f"{t+handoff:.3f});",
            ])
        else:  # spatial_handoff: an existing world signal transfers between destinations.
            tweens.extend([
                f"tl.fromTo('#dynamic-focus',{{xPercent:{-310*strength:.1f},yPercent:36,scale:.54,opacity:0}},"
                f"{{xPercent:{310*strength:.1f},yPercent:-36,scale:1,opacity:.8,"
                f"duration:{handoff:.3f},ease:'power2.inOut'}},{t:.3f});",
            ])
        if grammar != "occlusion":
            tweens.append(
                f"tl.to('#dynamic-focus',{{opacity:0,duration:.14,ease:'none'}},{t+handoff:.3f});"
            )
    return tweens
