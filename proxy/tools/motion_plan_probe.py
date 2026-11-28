"""Bounded Jarvis-only planning check for one creative sample; no render or Sarovi calls."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.jarvis import JarvisTextClient  # noqa: E402
from app.motion_audio_plan import AudioChoice  # noqa: E402
from app.motion_creative import creative_problems  # noqa: E402
from app.motion_config import MotionSettings  # noqa: E402
from app.motion_director import MotionDirector  # noqa: E402
from app.motion_models import FORMATS  # noqa: E402
from app.motion_render import HyperframesRenderer, RenderJob, solid_png  # noqa: E402


def load_jarvis_env(path: Path) -> tuple[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        if key in {"jarvis_api_key", "jarvis_base_url"}:
            values[key] = value.strip().strip("\"'")
    return values.get("jarvis_api_key", ""), values.get("jarvis_base_url", "")


async def run(env: Path, briefs: Path) -> dict:
    key, base_url = load_jarvis_env(env)
    if not key or urlparse(base_url).hostname != "api.jarvis.you":
        return {"result": "configuration_error", "detail": "Jarvis key or official base URL unavailable"}
    brief = next(item for item in json.loads(briefs.read_text(encoding="utf-8"))
                 if item["label"] == "en-20-reel-promo")
    opus = JarvisTextClient(api_key=key, base_url=base_url, model="CLAUDE_OPUS_5_5", timeout=45)
    sonnet = JarvisTextClient(api_key=key, base_url=base_url, model="CLAUDE_SONNET_5_5", timeout=180)
    director = MotionDirector(opus, sonnet)
    started = time.monotonic()
    try:
        plan = await asyncio.wait_for(director.direct(
            prompt=brief["prompt"], lang=brief["lang"], spec=FORMATS[brief["format"]],
            duration=brief["duration"], style=brief["style"], category=brief["category"],
            audio=AudioChoice(audio_mode=brief["audio_mode"]), audio_available=False,
        ), timeout=300)
        problems = creative_problems(plan)
        with tempfile.TemporaryDirectory(prefix="motion-plan-check-") as temporary:
            workdir = Path(temporary)
            render_job = RenderJob(job_id="jarvis-plan-check", html=plan.html,
                                   spec=FORMATS[brief["format"]], duration=brief["duration"],
                                   background_png=solid_png(plan.palette[0]),
                                   workdir=workdir, out_dir=workdir)
            renderer_problems = await HyperframesRenderer(MotionSettings()).check(render_job)
        problems.extend(renderer_problems)
        result = {"result": "passed" if not problems else "validation_failed",
                  "validation": {"motion_plan": True, "sanitizer": True,
                                 "renderer_check": not renderer_problems,
                                 "problems": problems[:12], "scene_count": len(plan.scenes),
                                 "duration_s": brief["duration"]}}
    except Exception as exc:  # noqa: BLE001 - report the bounded check without any response content
        result = {"result": "failed", "error_type": type(exc).__name__,
                  "error": str(exc)[:160]}
    result.update({"elapsed_s": round(time.monotonic() - started, 2),
                   "requests": {"CLAUDE_OPUS_5_5": list(opus.observations),
                                "CLAUDE_SONNET_5_5": list(sonnet.observations)}})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", type=Path, required=True)
    parser.add_argument("--briefs", type=Path, required=True)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    print(json.dumps(asyncio.run(run(args.env, args.briefs)), ensure_ascii=False))
