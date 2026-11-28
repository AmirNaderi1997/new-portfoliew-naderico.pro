#!/usr/bin/env python3
"""Render the bounded motion-style mechanisms without making provider calls.

This is a release/visual-regression utility, not a substitute for the public API.
It gives reviewers deterministic MP4s for every causal mechanism using one brief,
which makes style collapse immediately visible.
"""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
from pathlib import Path

from app.motion_compose import compose_storyboard
from app.motion_config import MotionSettings
from app.motion_models import FORMATS, MotionPlan
from app.motion_render import HyperframesRenderer, RenderJob, solid_png
from app.motion_sanitize import sanitize_composition
from app.motion_transitions import inject_transitions
from app.motion_style import TRANSITION_GRAMMARS


MECHANISMS = {
    "spatial_journey": {
        "visual_metaphor": "a signal travels through an evolving system",
        "motif": "a continuous route and four stations",
        "mode": "abstract",
        "topology": "path",
        "language": "solid_geometric",
        "camera": "follow",
        "transition": "spatial_handoff",
    },
    "object_transformation": {
        "visual_metaphor": "one object changes state as the idea matures",
        "motif": "a cut geometric core and two orbital constraints",
        "mode": "abstract",
        "topology": "orbit",
        "language": "cut_paper",
        "camera": "macro_push",
        "transition": "object_morph",
    },
    "assembly": {
        "visual_metaphor": "four coral modules become a rotating geometric emblem",
        "motif": "four matching source parts travel into one framed core and a route connects it",
        "mode": "abstract",
        "topology": "layered_depth",
        "language": "dimensional",
        "camera": "reveal",
        "transition": "match_move",
    },
    "editorial_choreography": {
        "visual_metaphor": "an editorial argument is composed in space",
        "motif": "rules, blocks and oversized ghost type",
        "mode": "editorial",
        "topology": "split_field",
        "language": "editorial",
        "camera": "lateral_track",
        "transition": "occlusion",
    },
    "data_causality": {
        "visual_metaphor": "each decision causes the next signal to rise",
        "motif": "a plotted causal curve and accumulating measures",
        "mode": "data",
        "topology": "diagonal",
        "language": "outlined_technical",
        "camera": "locked_action",
        "transition": "camera_bridge",
    },
}


def plan_for(mechanism: str, duration: int, grammar: str | None = None) -> MotionPlan:
    style = MECHANISMS[mechanism]
    windows = [(0.0, 4.0), (3.7, 4.0), (7.4, 4.0), (11.1, 3.9)]
    transitions = ["cut", "panel-wipe", "push-left", "iris"]
    archetypes = ["giant-numeral", "split-screen", "stacked-words", "colour-block"]
    actions = ["reveal", "travel", "gather", "resolve"]
    symbols = ["spark", "chart", "package", "star"]
    plan = MotionPlan.model_validate({
        "title": "Four modules assemble one emblem",
        "category": "educational",
        "category_confidence": 1,
        "category_reason": "A geometric emblem visibly assembles from four matching modules.",
        "concept": {
            "visual_metaphor": style["visual_metaphor"],
            "motif": style["motif"],
            "palette_rationale": "Warm paper, ink and orange keep the mechanism tactile and legible.",
            "visual_mode": style["mode"],
            "camera_motion": "drift",
            "mechanism": mechanism,
            "surface": "warm_light",
            "spatial_topology": style["topology"],
            "graphic_language": style["language"],
            "camera_grammar": style["camera"],
            "transition_grammar": grammar or style["transition"],
            "energy": "high", "rhythm": "syncopated", "depth": "deep",
            "accent_effect": "pulse", "transition_strength": "bold",
            "asset_strategy": "abstract",
            "beats": ["lock the first module", "bring in a second module", "draw the connecting route as a third part lands", "reveal the complete four-part emblem"],
        },
        "scenes": [
            {
                "text": text,
                "start": start,
                "duration": length,
                "transition": transition,
                "archetype": archetype,
                "visual_action": action,
                "visual_symbol": symbol,
            }
            for text, (start, length), transition, archetype, action, symbol in zip(
                ["FIRST MODULE LOCKS", "SECOND MODULE ARRIVES", "THE ROUTE CONNECTS", "THE EMBLEM COMPLETES"],
                windows,
                transitions,
                archetypes,
                actions,
                symbols,
            )
        ],
        "palette": ["#F3EBDD", "#15201D", "#E7683E", "#79A58F"],
        "fonts": ["Inter", "Space Grotesk"],
        "html": " " * 200,
    })
    html = compose_storyboard(plan, FORMATS["reel"], duration, lang="en")
    html = sanitize_composition(html, FORMATS["reel"], duration)
    return inject_transitions(plan.model_copy(update={"html": html}), float(duration))


async def render_matrix(output: Path, duration: int, selected: list[str],
                        grammar: str | None = None) -> None:
    settings = replace(
        MotionSettings.from_env(),
        output_dir=str(output),
        work_dir=str(output / "work"),
        render_timeout_s=600,
    )
    renderer = HyperframesRenderer(settings)
    for mechanism in selected:
        plan = plan_for(mechanism, duration, grammar)
        name = f"{mechanism}-{grammar}" if grammar else mechanism
        work = output / "work" / name
        result_dir = output / name
        work.mkdir(parents=True, exist_ok=True)
        job = RenderJob(
            job_id=f"style-{name}",
            html=plan.html,
            spec=FORMATS["reel"],
            duration=duration,
            background_png=solid_png("#F3EBDD"),
            workdir=work,
            out_dir=result_dir,
        )
        problems = await renderer.check(job)
        if problems:
            raise RuntimeError(f"{mechanism} failed lint: {problems}")
        result = await renderer.render(job, lambda progress: print(f"{mechanism}: {progress:.0%}", flush=True))
        print(f"{mechanism}: {result.video_path} ({result.video_size} bytes)", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(".promptible/style-matrix"))
    parser.add_argument("--duration", type=int, default=15)
    parser.add_argument("--mechanism", action="append", choices=tuple(MECHANISMS))
    parser.add_argument("--grammar", choices=TRANSITION_GRAMMARS)
    args = parser.parse_args()
    selected = args.mechanism or list(MECHANISMS)
    asyncio.run(render_matrix(args.output.resolve(), args.duration, selected, args.grammar))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
