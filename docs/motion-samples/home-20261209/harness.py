"""Run the portfolio's real motion pipeline (router -> MotionManager -> MotionDirector ->
compose_storyboard -> sanitizer -> transitions -> HyperFrames lint/render) end to end,
with a scripted text client standing in for the director model's storyboard answer.

usage: python harness.py <brief.json> <out_dir>
brief.json: {"request": {...MotionRequest...}, "storyboard": {...STORYBOARD_PROMPT answer...}}
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

brief = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
work = Path("/tmp/mw") / out.name
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)

os.environ.update({
    "MOTION_DB_PATH": str(work / "motion.sqlite3"),
    "MOTION_DIR": str(work / "motion"),
    "MOTION_WORK_DIR": str(work / "motion-work"),
    "MOTION_CHROME_PATH": os.environ.get("MOTION_CHROME_PATH", "/usr/bin/google-chrome"),
    "MOTION_AUDIO_ENABLED": "0",
    "MOTION_RATE_PER_DAY": "50",
    "MOTION_RENDER_TIMEOUT_S": "600",
    "ART_DB_PATH": str(work / "art.sqlite3"), "IMAGE_DB_PATH": str(work / "image.sqlite3"),
    "SPEECH_DB_PATH": str(work / "speech.sqlite3"), "CHAT_DB_PATH": str(work / "chat.sqlite3"),
    "DL_DB_PATH": str(work / "dl.sqlite3"), "DL_DOWNLOAD_DIR": str(work / "dl"),
})

from fastapi.testclient import TestClient  # noqa: E402
from app.main import create_app  # noqa: E402
from app.motion_prompt import STORYBOARD_PROMPT  # noqa: E402
from app.upstream import UpstreamError  # noqa: E402


class ScriptedDirector:
    provider = "jarvis"
    model = "scripted-storyboard"

    def __init__(self, storyboard: dict) -> None:
        self.storyboard = storyboard
        self.calls: list[str] = []

    async def generate(self, *, system: str, user: str, max_tokens: int) -> str:
        if system == STORYBOARD_PROMPT:
            self.calls.append("storyboard")
            return json.dumps(self.storyboard, ensure_ascii=False)
        self.calls.append("other")
        raise UpstreamError("scripted director only answers the storyboard call")


director = ScriptedDirector(brief["storyboard"])
app = create_app(motion_text_clients=[director])
with TestClient(app) as client:
    created = client.post("/motion", json=brief["request"])
    assert created.status_code == 202, created.text
    job = created.json()
    job_id = job.get("id") or job.get("job_id")
    started = time.time()
    while True:
        status = client.get(f"/motion/{job_id}").json()
        if status.get("status") in {"done", "failed", "error", "cancelled"}:
            break
        if time.time() - started > 900:
            raise SystemExit("timeout")
        time.sleep(2)
    (out / "status.json").write_text(json.dumps(status, indent=1, ensure_ascii=False))
    print(json.dumps({k: status.get(k) for k in ("status", "error", "stage", "title")}), director.calls)
    if status.get("status") == "done":
        (out / "video.mp4").write_bytes(client.get(f"/motion/{job_id}/video.mp4").content)
        (out / "poster.png").write_bytes(client.get(f"/motion/{job_id}/poster.png").content)
