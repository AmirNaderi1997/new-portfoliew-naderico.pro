"""Local creative-sample diagnostics; no provider or renderer calls."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from app.motion_quality import Check
from app.motion_soundtrack import SoundtrackBuilder, Take
from tools.motion_e2e import keep_voice_diagnostics


def test_creative_sample_keeps_voice_evidence_after_a_failed_gate(tmp_path, monkeypatch):
    audio = tmp_path / "scratch" / "take.wav"
    audio.parent.mkdir()
    audio.write_bytes(b"sample audio")
    take = Take("speech", audio, "درست", ["درست"], [(0.0, 1.0)], "scene",
                [Check("caption_fidelity", False, 1, "0 divergent lines", "line 1: درست→غلط")],
                caption_lines=["غلط"], joined_transcript="غلط")

    async def produce(self, studio, plan, duration, work, attempt, job_id="", *, fresh=False):
        return take, plan

    monkeypatch.setattr(SoundtrackBuilder, "_speech", produce)
    keep_voice_diagnostics(tmp_path)
    builder = SoundtrackBuilder.__new__(SoundtrackBuilder)
    plan = SimpleNamespace(audio=SimpleNamespace(language="fa"))
    result, _ = asyncio.run(builder._speech(None, plan, 10, audio.parent, 2, "job123"))
    assert result is take
    audio.unlink()  # the motion manager removes this scratch directory on failure

    saved = tmp_path / "_voice-diagnostics" / "job123"
    assert (saved / "voice-attempt-2.wav").read_bytes() == b"sample audio"
    details = json.loads((saved / "voice-attempt-2.json").read_text(encoding="utf-8"))
    assert details["joined_transcript"] == "غلط"
    assert details["caption_lines"] == ["غلط"]
    assert details["word_differences"] == ["line 1: درست→غلط"]
    assert details["checks"][0]["detail"] == "line 1: درست→غلط"
