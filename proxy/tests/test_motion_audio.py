"""Soundtrack pipeline tests through the /motion API: audio plan, script fit, voice and song,
every quality gate (pass, repair, fail), subtitles and translation, files and rate limits.

Jarvis (Opus) and Sarovi (TTS, Whisper, the music catalogue) are mocked. Takes are synthetic
WAV tones (one burst per sentence, a pause between sentences) so silencedetect, loudnorm and
the mux run on real audio with the real ffmpeg; the renderer is a fake that encodes a real MP4
so the final-file gate (ffprobe) is real too. Skipped when ffmpeg is not installed.
"""
from __future__ import annotations

import base64
import io
import json
import math
import re
import shutil
import subprocess
import time
import wave
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.motion_categories import CLASSIFIER_PROMPT
from app.motion_audio import Placement, line_cuts, loudness, master, split_take
from app.motion_config import MotionSettings
from app.motion_director import LINE_WRITER_PROMPT, NARRATION_EDITOR_PROMPT
from app.motion_prompt import EXAMPLE_HTML, SYSTEM_PROMPT
from app.motion_render import HyperframesRenderer, RenderResult, solid_png
from app.motion_subtitles import parse_srt
from app.motion_translate import REVIEWER_PROMPT, TRANSLATOR_PROMPT

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                reason="needs ffmpeg and ffprobe")

SAROVI_SECRET = "sarovi-secret-do-not-leak-0987654321"
TTS_MODEL = Settings().jarvis_tts_model
MUSIC_MODEL = "google/lyria-3-clip-preview"
SCRIPT = [
    {"text": "Stop scrolling.", "start": 0, "end": 3.4},
    {"text": "Win the first three seconds.", "start": 3.4, "end": 6.8},
    {"text": "Make every second count.", "start": 6.8, "end": 10},
]
FA_SCRIPT = [
    {"text": "اسکرول را متوقف کن.", "start": 0, "end": 3.4},
    {"text": "سه ثانیه اول را ببر.", "start": 3.4, "end": 6.8},
    {"text": "هر ثانیه ارزشمند است.", "start": 6.8, "end": 10},
]


def classification(mode="speech", language="en", subtitles=("en",), gender="female", category="educational"):
    return json.dumps({
        "category": category, "confidence": 0.9, "reason": "Tips",
        "audio": {"audio_mode": mode, "language": language, "voice_gender": gender, "tone": "upbeat",
                  "subtitle_languages": list(subtitles), "reason": "A message worth saying aloud"},
    })


def plan_with(narration=SCRIPT, background: str | None = None) -> str:
    plan = {
        "title": "Stop scrolling",
        "concept": {"visual_metaphor": "attention becoming momentum", "motif": "a moving rule",
                    "palette_rationale": "coral is legible over deep plum"},
        "scenes": [
            {"text": "Stop scrolling.", "start": 0, "duration": 3.4, "transition": "cut", "archetype": "stacked-words"},
            {"text": "3 seconds", "start": 3.4, "duration": 3.4, "transition": "push-left", "archetype": "giant-numeral"},
            {"text": "Make every second count.", "start": 6.8, "duration": 3.2, "transition": "zoom-through", "archetype": "colour-block"},
        ],
        "palette": ["#0d0b14", "#f5efe6", "#ff4d2e"],
        "fonts": ["Bebas Neue", "Inter"],
        "html": EXAMPLE_HTML,
    }
    if narration is not None:
        plan["narration"] = {"lines": narration}
    if background:
        plan["background_image_prompt"] = background
    return json.dumps(plan)


class RoutedText:
    """Fake Opus: answers by which system prompt it was called with."""

    def __init__(self, **answers):
        self.answers = {
            "classify": [classification()], "plan": [plan_with()], "revise": [None], "add_line": [None],
            "translate": [None], "review": [json.dumps({"back_translation": [], "score": 0.95, "terms_preserved": True, "issues": []})],
        }
        self.answers.update({k: v if isinstance(v, list) else [v] for k, v in answers.items()})
        self.calls: list[tuple[str, str]] = []
        self.on_revise = None  # a revised script means a new take: the fake voice starts over
        self.lines: list[str] = []  # the latest script, as the plan or a revision wrote it

    async def generate(self, *, system, user, max_tokens):
        kind = {CLASSIFIER_PROMPT: "classify", SYSTEM_PROMPT: "plan", NARRATION_EDITOR_PROMPT: "revise",
                LINE_WRITER_PROMPT: "add_line", TRANSLATOR_PROMPT: "translate", REVIEWER_PROMPT: "review"}[system]
        self.calls.append((kind, user))
        if kind == "revise" and self.on_revise:
            self.on_revise()
        queue = self.answers[kind]
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if callable(answer) or answer is None:
            answer = (answer or getattr(self, f"_default_{kind}"))(json.loads(user))
        self._track(kind, answer)
        return answer

    def _track(self, kind, answer):
        try:
            data = json.loads(answer)
            lines = data["narration"]["lines"] if kind == "plan" else data["lines"] if kind == "revise" else None
        except (ValueError, TypeError, KeyError):
            return
        if kind == "add_line":
            # The added line closes the script (the last free scene is chosen).
            self.lines = [*self.lines, data["text"]]
        if lines:
            self.lines = [line["text"] for line in lines]

    @staticmethod
    def _default_translate(payload):
        target = "فارسی" if payload["target_language"].startswith("Persian") else "EN"
        return json.dumps({"lines": [f"{target}: {line}" for line in payload["source_lines"]], "protected_terms": []},
                          ensure_ascii=False)

    @staticmethod
    def _default_add_line(payload):
        return json.dumps({"text": payload["scene_text"] or "همین حالا"}, ensure_ascii=False)

    @staticmethod
    def _default_revise(payload):
        return json.dumps({"lines": [{"text": " ".join(line["text"].split()[:2]) + "."} for line in payload["lines"]]})

    def count(self, kind):
        return sum(1 for k, _ in self.calls if k == kind)


def tone_wav(sentences: list[str], *, seconds_per_word: float, gap: float = 0.4, rate: int = 24000,
             amplitude: float = 0.4, square: bool = False, breaks: frozenset[int] = frozenset(),
             line_gap: float = 1.5, flat_tops: int = 0) -> bytes:
    """A synthetic take: a tone burst per sentence, separated by a pause (a longer `line_gap`
    after the sentences listed in `breaks`, where a one-call script starts its next line).
    `flat_tops` puts that many runs of four full-scale samples into the first burst."""
    frames = bytearray()

    def silence(seconds):
        frames.extend(b"\x00\x00" * int(seconds * rate))

    silence(0.2)
    for i, sentence in enumerate(sentences):
        n = int(max(1, len(sentence.split())) * seconds_per_word * rate)
        for k in range(n):
            value = math.sin(2 * math.pi * 220 * k / rate)
            if square:
                value = 1.0 if value >= 0 else -1.0
            level = amplitude
            if i == 0 and k // 4 in range(500, 500 + 1000 * flat_tops, 1000):
                value, level = 1.0, 1.0  # a short run clipped at full scale
            frames.extend(int(max(-1, min(1, value * level)) * 32767).to_bytes(2, "little", signed=True))
        if i < len(sentences) - 1:
            silence(line_gap if i in breaks else gap)
    silence(0.3)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(bytes(frames))
    return buffer.getvalue()


def sentences_of(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?؟])\s+|\n", text) if s.strip()]


class FakeSarovi:
    """Sarovi Studio audio, Whisper and /models, plus Jarvis images on the same transport."""

    def __init__(self, *, seconds_per_word=0.6, music=True, transcripts=None, take_options=None, gap=0.4,
                 line_gap=1.5):
        self.seconds_per_word = seconds_per_word if isinstance(seconds_per_word, list) else [seconds_per_word]
        self.music = music
        self.transcripts = list(transcripts or [])  # queue of str or callable(last_text) -> str
        self.take_options = list(take_options or [])
        self.gap = gap
        self.line_gap = line_gap  # the pause a one-call script take leaves between its lines
        self.script = None  # callable -> the job's latest script lines (wired by make_client)
        self.calls: list[tuple[str, dict]] = []
        self.last_text = ""
        self.voiced: list[str] = []  # TTS texts since the last transcription (one per script line)
        self.failures: list[tuple[int, str]] = []  # HTTP errors to return for the next studio calls
        self.failed: list[tuple[int, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/images/generations"):
            self.calls.append(("image", {}))
            return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(solid_png("#445566")).decode()}]})
        assert request.headers["authorization"] == f"Bearer {SAROVI_SECRET}"
        if path.endswith("/models"):
            self.calls.append(("models", {}))
            models = [{"id": TTS_MODEL, "available": True, "capabilities": ["audio", "speech"],
                       "supported_endpoints": ["/v1/studio/audio"], "studio_settings": {"music": False}}]
            if self.music:
                models.append({"id": MUSIC_MODEL, "available": True, "capabilities": ["audio", "music"],
                               "supported_endpoints": ["/v1/studio/audio"], "studio_settings": {"music": True}})
            return httpx.Response(200, json={"data": models})
        if path.endswith("/audio/transcriptions"):
            from email.parser import BytesParser
            from email.policy import default
            message = BytesParser(policy=default).parsebytes(
                ("Content-Type: " + request.headers["content-type"] + "\r\n\r\n").encode() + request.content)
            body = {part.get_param("name", header="content-disposition"): part.get_content()
                    for part in message.iter_parts() if part.get_param("name", header="content-disposition") != "file"}
        else:
            body = json.loads(request.content)
        if path.endswith("/audio/speech"):
            path = "/studio/audio"
            body = {**body, "text": body["input"], "model": TTS_MODEL}
        if path.endswith("/studio/audio") and self.failures:
            status, code = self.failures.pop(0)
            self.failed.append((status, code))
            return httpx.Response(status, json={"error": {"code": code, "message": "fake upstream failure"}})
        if path.endswith("/studio/audio"):
            kind = "tts" if body["model"] == TTS_MODEL else "music"
            self.calls.append((kind, body))
            if kind == "music":
                self.last_text = body["text"].split("Lyrics:\n", 1)[1]
                audio = tone_wav(["la " * 60], seconds_per_word=0.45)
            else:
                lines = body["text"].split("\n\n")
                self.voiced += lines
                self.last_text = " ".join(self.voiced)
                options = self.take_options.pop(0) if self.take_options else {}
                spw = self.seconds_per_word.pop(0) if len(self.seconds_per_word) > 1 else self.seconds_per_word[0]
                sentences, breaks = [], set()
                for line in lines:
                    sentences += sentences_of(line)
                    breaks.add(len(sentences) - 1)
                audio = tone_wav(sentences, seconds_per_word=spw, gap=self.gap, line_gap=self.line_gap,
                                 breaks=frozenset(breaks), **options)
            return httpx.Response(200, content=audio, headers={"content-type": "audio/wav"})
        if path.endswith("/audio/transcriptions"):
            # Whisper hears the whole script, including lines reused from an earlier take.
            spoken = next((k for k, _ in reversed(self.calls) if k in {"tts", "music"}), None) == "tts"
            self.calls.append(("stt", {k: v for k, v in body.items() if k != "audioBase64"}))
            answer = self.transcripts.pop(0) if self.transcripts else None
            heard = " ".join(self.script()) if spoken and self.script and self.script() else self.last_text
            text = answer(heard) if callable(answer) else (answer if answer is not None else heard)
            self.voiced = []
            return httpx.Response(200, json={"text": text})
        raise AssertionError(f"unexpected request {path}")

    def count(self, kind):
        return sum(1 for k, _ in self.calls if k == kind)

    def tts_texts(self):
        return [body["text"] for kind, body in self.calls if kind == "tts"]

    def voiced_lines(self):
        """Every script line sent to TTS, whether in a one-call script or on its own."""
        return [line for text in self.tts_texts() for line in text.split("\n\n")]


class MuxRenderer:
    """Encodes a real (black) MP4 with the job's soundtrack; the real final-file gate inspects it."""

    def __init__(self, ms: MotionSettings, *, check_problems=None):
        self.inspector = HyperframesRenderer(ms)
        self.checked: list[str] = []
        self.rendered = []
        self.check_problems = list(check_problems or [])

    async def check(self, job):
        self.checked.append(job.html)
        return self.check_problems.pop(0) if self.check_problems else []

    async def render(self, job, progress):
        self.rendered.append(job)
        job.out_dir.mkdir(parents=True, exist_ok=True)
        video, poster = job.out_dir / "video.mp4", job.out_dir / "poster.png"
        audio = ["-i", str(job.audio_path)] if job.audio_path else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s={job.spec.width}x{job.spec.height}:r=30:d={job.duration}",
            *audio, "-t", str(job.duration), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(video),
        ], check=True)
        poster.write_bytes(solid_png("#202020"))
        progress(1.0)
        return RenderResult(video, poster, video.stat().st_size)

    async def inspect(self, result, job):
        return await self.inspector.inspect(result, job)


def make_client(*, texts: RoutedText | None = None, sarovi: FakeSarovi | None = None, speech_per_day=50,
                speech_per_minute=50, audio_enabled=True, sarovi_key=SAROVI_SECRET, check_problems=None,
                background_image=""):
    ms = replace(MotionSettings.from_env(), cleanup_interval_s=3600, audio_enabled=audio_enabled,
                 background_image=background_image)
    workdir = Path(ms.output_dir).parent
    settings = Settings(
        jarvis_api_key=sarovi_key, jarvis_base_url="https://jarvis.test/v1", trust_forwarded_for=True,
        sarovi_api_key=sarovi_key, sarovi_base_url="https://sarovi.test/v1",
        art_db_path=str(workdir / "art.sqlite3"), image_db_path=str(workdir / "img.sqlite3"),
        speech_db_path=str(workdir / "speech.sqlite3"), chat_db_path=str(workdir / "chat.sqlite3"),
        speech_rate_per_day=speech_per_day, speech_rate_per_minute=speech_per_minute,
    )
    texts = texts or RoutedText()
    sarovi = sarovi or FakeSarovi()
    texts.on_revise = lambda: setattr(sarovi, "voiced", [])
    sarovi.script = lambda: texts.lines
    renderer = MuxRenderer(ms, check_problems=check_problems)
    app = create_app(settings, transport=httpx.MockTransport(sarovi.handler), motion_settings=ms,
                     motion_text_clients=[texts], motion_renderer=renderer, downloader_backends={})
    client = TestClient(app)
    client.texts, client.sarovi, client.renderer, client.ms = texts, sarovi, renderer, ms
    return client


def post(client, *, ip="203.0.113.9", **body):
    payload = {"prompt": "three quick tips to stop people scrolling", "lang": "en", "format": "reel", "duration": 10,
               "category": "educational", **body}
    return client.post("/motion", json=payload, headers={"X-Forwarded-For": ip})


def finish(client, response, timeout=60.0):
    assert response.status_code == 202, response.text
    job_id = response.json()["id"]
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = client.get(f"/motion/{job_id}").json()
        if data["status"] in {"done", "failed", "expired"}:
            return data
        time.sleep(0.05)
    raise AssertionError(f"job stuck at {data}")


def checks(data, section):
    return {c["name"]: c for c in data["quality"]["sections"][section]["checks"]}


# --- the happy path -------------------------------------------------------------------------


def test_auto_plan_speech_with_subtitles_files_and_quality_report():
    with make_client() as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        audio = data["audio"]
        assert (audio["mode"], audio["mode_used"], audio["language"], audio["voice"]) == ("speech", "speech", "en", "Achernar")
        assert audio["subtitles"] == "original" and audio["timing_method"] == "scene" and audio["user_set"] == []
        quality = data["quality"]
        assert quality["passed"] is True
        assert set(quality["sections"]) == {"voice", "translation", "subtitles", "captions", "file"}
        voice = checks(data, "voice")
        assert voice["transcript_cer"]["value"] == 0 and voice["language"]["passed"] and voice["clipping_samples"]["value"] == 0
        file_checks = checks(data, "file")
        assert file_checks["video_codec"]["value"] == "h264/yuv420p" and file_checks["audio_codec"]["value"] == "aac/48000/2ch"
        assert file_checks["faststart"]["passed"] and file_checks["av_length_diff_s"]["value"] <= 0.2
        assert abs(file_checks["loudness_lufs"]["value"] + 14) <= 1.5

        files = data["files"]
        assert files["video"].endswith("/video.mp4") and files["transcript"].endswith("/transcript.txt")
        assert set(files["subtitles"]) == {"en", "fa"} and set(files["subtitles"]["fa"]) == {"srt", "vtt"}
        srt = client.get(files["subtitles"]["en"]["srt"])
        assert srt.status_code == 200 and srt.headers["content-type"].startswith("application/x-subrip")
        cues = parse_srt(srt.text)
        assert [c.text for c in cues] == ["Stop scrolling.", "Win the first three seconds.", "Make every second count."]
        assert cues[0].start == pytest.approx(0.3, abs=0.1) and all(b.start >= a.end for a, b in zip(cues, cues[1:]))
        # Every line starts on its own scene (the composition's sections start at 0, 3.4 and
        # 6.8 s) and ends before the next one starts.
        assert cues[1].start == pytest.approx(3.55, abs=0.05) and cues[2].start == pytest.approx(6.95, abs=0.05)
        assert cues[0].end <= 3.4 + 0.3 and cues[1].end <= 6.8 + 0.3 and cues[2].end <= 10
        assert voice["mid_speech_silence_s"]["value"] <= 1.5
        assert voice["voice_sync_early_s"]["value"] <= 0.2 and voice["voice_sync_late_s"]["value"] <= 0.3
        assert voice["subtitle_sync_late_s"]["passed"] and voice["speech_coverage"]["value"] >= 0.6
        subs = checks(data, "subtitles")
        assert subs["subtitles_en_sync_late_s"]["passed"] and subs["subtitles_fa_sync_early_s"]["passed"]
        assert "scene windows from the composition" in data["quality"]["sections"]["subtitles"]["note"]
        fa = parse_srt(client.get(files["subtitles"]["fa"]["srt"]).text)
        assert len(fa) == len(cues) and [c.start for c in fa] == [c.start for c in cues]
        vtt = client.get(files["subtitles"]["fa"]["vtt"])
        assert vtt.text.startswith("WEBVTT") and vtt.headers["content-type"].startswith("text/vtt")
        assert client.get(files["transcript"]).text.strip() == "Stop scrolling. Win the first three seconds. Make every second count."

        # One TTS clip per line and one STT call, the Whisper language matches, and the burned-in
        # captions are a HyperFrames layer that went through the renderer's check.
        # The whole script is read in one TTS call and cut at its line breaks.
        assert client.sarovi.tts_texts() == ["\n\n".join(line["text"] for line in SCRIPT)]
        assert client.sarovi.voiced_lines() == [line["text"] for line in SCRIPT] and client.sarovi.count("stt") == 1
        assert client.sarovi.calls[-1][1]["language"] == "en"
        rendered = client.renderer.rendered[0]
        assert rendered.audio_path is not None and "mv-cap" in rendered.html
        assert any("mv-cap" in html for html in client.renderer.checked)
        # The secret never reaches the client.
        assert SAROVI_SECRET not in json.dumps(data)


def test_classifier_audio_plan_reaches_the_director_brief():
    texts = RoutedText(classify=classification("speech", "fa", ("fa", "en"), gender="male"), plan=plan_with(FA_SCRIPT))
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto", lang="fa"))
        assert data["status"] == "done", json.dumps(data["quality"])
        plan_brief = next(user for kind, user in texts.calls if kind == "plan")
        assert "SOUNDTRACK" in plan_brief and "Persian (fa)" in plan_brief and "male voice" in plan_brief
        assert "at most 20 words" in plan_brief and "padding-bottom:300px" in plan_brief
        assert data["audio"]["voice"] == "Charon" and data["audio"]["subtitles"] == "both"
        burned = client.renderer.rendered[0].html
        assert "lang='fa' dir='rtl'" in burned and "lang='en' dir='ltr'" in burned
        assert client.sarovi.calls[-1][1]["language"] == "fa"


def test_user_overrides_beat_the_plan_and_are_reported():
    texts = RoutedText(classify=classification("song", "fa", ("fa",)))
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto", audio_mode="speech", voice="Rasalgethi", subtitles="none"))
        assert data["status"] == "done", json.dumps(data["quality"])
        audio = data["audio"]
        assert (audio["mode"], audio["language"], audio["voice"], audio["subtitles"]) == ("speech", "en", "Rasalgethi", "none")
        assert set(audio["user_set"]) == {"audio_mode", "voice", "subtitles"}
        assert "mv-cap" not in client.renderer.rendered[0].html
        assert "captions" not in data["quality"]["sections"]
        # Subtitle files are still produced for download.
        assert set(data["files"]["subtitles"]) == {"en", "fa"}


def test_silent_choice_skips_all_audio_work():
    texts = RoutedText(classify=classification("none", "en", ()), plan=plan_with(None))
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["mode"] == "none" and data["audio"]["mode_used"] == ""
        assert data["quality"]["sections"]["audio"]["skipped"] is True and data["quality"]["passed"]
        assert "subtitles" not in data["files"] and client.sarovi.count("tts") == 0
        assert client.renderer.rendered[0].audio_path is None
        assert checks(data, "file")["audio_codec"]["passed"]
        assert "SOUNDTRACK" not in next(user for kind, user in texts.calls if kind == "plan")


def test_explicit_voiceover_prompt_cannot_be_downgraded_to_silence():
    texts = RoutedText(classify=classification("none", "en", ()), plan=plan_with())
    prompt = (
        "Create a calm video about slowing down in misty mountains. "
        "Add a warm English female voice-over and synchronized English subtitles."
    )
    with make_client(texts=texts) as client:
        data = finish(client, post(client, prompt=prompt, category="auto", language="en"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["mode"] == "speech" and data["audio"]["subtitles"] == "original"
        assert set(data["audio"]["user_set"]) == {"audio_mode", "language", "subtitles"}
        assert "SOUNDTRACK" in next(user for kind, user in texts.calls if kind == "plan")
        assert client.sarovi.count("tts") >= 1


# --- compatibility ----------------------------------------------------------------------------


def test_old_request_without_audio_fields_still_works():
    with make_client() as client:
        response = client.post("/motion", json={"prompt": "a launch video for a coffee brand", "lang": "en", "format": "reel"},
                               headers={"X-Forwarded-For": "198.51.100.1"})
        data = finish(client, response)
        assert data["status"] == "done" and data["audio"]["mode"] == "speech"
        for key in ("id", "status", "progress", "format", "duration", "category", "title", "video_size", "error"):
            assert key in data


def test_no_speech_key_means_silent_videos_and_the_old_flow():
    texts = RoutedText()
    with make_client(texts=texts, sarovi_key="") as client:
        data = finish(client, post(client))
        assert data["status"] == "done"
        assert data["audio"]["mode"] == "none" and texts.count("classify") == 0
        assert data["quality"]["sections"]["audio"]["skipped"]


def test_explicit_voice_request_fails_instead_of_publishing_silence_when_audio_is_unavailable():
    texts = RoutedText()
    with make_client(texts=texts, sarovi_key="") as client:
        data = finish(client, post(client, audio_mode="speech"))
        assert data["status"] == "failed" and data["error"] == "unavailable"
        assert client.renderer.rendered == []


def test_voice_and_language_must_agree():
    with make_client() as client:
        bad = post(client, voice="Sulafat", language="en")
        assert bad.status_code == 422 and bad.json()["code"] == "invalid"
        assert post(client, audio_mode="opera").status_code == 422
        assert post(client, voice="Nobody").status_code == 422
        assert post(client, subtitles="all").status_code == 422


# --- script fit -----------------------------------------------------------------------------


UNCHANGED = json.dumps({"lines": [{"text": line["text"]} for line in SCRIPT]})


def test_over_budget_script_is_revised_before_voicing():
    long = [{**line, "text": "word " * 10 + "end."} for line in SCRIPT]
    texts = RoutedText(plan=plan_with(long), revise=UNCHANGED)
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        revise = json.loads(next(user for kind, user in texts.calls if kind == "revise"))
        assert any("at most 23 words" in item for item in revise["instructions"])
        assert client.sarovi.voiced_lines() == [line["text"] for line in SCRIPT] and client.sarovi.count("tts") == 1


def test_line_too_long_for_its_scene_is_shortened_once_then_fits():
    # Read slowly, lines 2 and 3 overrun their scenes; after one shortening (read at the
    # normal pace) every line fits. Line 1 did not change, so its clip is reused: only the
    # two new lines are voiced, in one call.
    sarovi = FakeSarovi(seconds_per_word=[1.2, 0.6])
    shorter = [SCRIPT[0]["text"], "Win your first three seconds.", "Make each second count."]
    texts = RoutedText(revise=json.dumps({"lines": [{"text": t} for t in shorter]}))
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert texts.count("revise") == 1 and sarovi.count("tts") == 2
        assert sarovi.tts_texts()[1] == "\n\n".join(shorter[1:])
        revise = json.loads(next(user for kind, user in texts.calls if kind == "revise"))
        assert any("Use at most" in item for item in revise["instructions"])
        assert any(item.startswith("Line 2 is spoken for") for item in revise["instructions"])
        voice = checks(data, "voice")
        assert voice["fits_video"]["passed"] and voice["voice_sync_late_s"]["passed"]


def test_slightly_long_scene_is_sped_up_at_most_ten_percent():
    # Lines 2 and 3 run ~6-8% over their scenes: they are sped up, not rewritten.
    sarovi = FakeSarovi(seconds_per_word=0.654)
    texts = RoutedText()
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        fits = checks(data, "voice")["fits_video"]
        assert fits["passed"] and fits.get("detail", "").startswith("speed 1.0")
        assert texts.count("revise") == 0 and checks(data, "voice")["voice_sync_late_s"]["passed"]
        assert checks(data, "file")["av_length_diff_s"]["passed"]


def test_take_that_cannot_fit_its_scenes_fails_after_repair():
    sarovi = FakeSarovi(seconds_per_word=1.5)
    texts = RoutedText(revise=UNCHANGED)
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "quality"
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2 and not voice["passed"]
        failed = {c["name"] for c in voice["checks"] if not c["passed"]}
        assert {"voice_sync_late_s", "subtitle_sync_late_s"} <= failed <= {"voice_sync_late_s", "subtitle_sync_late_s", "fits_video"}
        # One shortening before the gate, then the gate's one repair asking for shorter lines,
        # naming the late ones.
        revisions = [json.loads(user)["instructions"] for kind, user in texts.calls if kind == "revise"]
        assert len(revisions) == 2 and any("its scene leaves" in item for item in revisions[1])
        assert data["files"] is None


# --- scene sync and coverage: pass / repair / fail ---------------------------------------------

LONGER = json.dumps({"lines": [
    {"text": "Stop scrolling right now and look at this."},
    {"text": "Win the first three seconds of every single video."},
    {"text": "Then make every second after that count."},
]})


def test_last_line_running_past_the_end_is_shortened_by_the_gate_repair():
    # Read slowly, lines 2 and 3 overrun even at 1.1x. The pre-gate shortening comes back
    # unchanged; the take then ends past the window by more than a tail nudge can absorb
    # (fits_video fails, sync still passes because the last scene runs to 10 s). The gate's
    # repair must name the overrunning lines.
    shorter = json.dumps({"lines": [{"text": "Stop scrolling."}, {"text": "Win the first seconds."},
                                    {"text": "Count every second."}]})
    sarovi = FakeSarovi(seconds_per_word=0.8)
    texts = RoutedText(revise=[UNCHANGED, shorter])
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2 and voice["passed"]
        revisions = [json.loads(user)["instructions"] for kind, user in texts.calls if kind == "revise"]
        assert len(revisions) == 2 and any(item.startswith("Line 3 ") for item in revisions[1])


def test_a_take_a_hair_past_the_window_is_nudged_and_needs_no_rewrite():
    """The same pipeline as the test above, read a touch faster: the take lands just over the
    window, the tail nudge absorbs it and the gate passes on the first attempt."""
    shorter = json.dumps({"lines": [{"text": "Stop scrolling."}, {"text": "Win the first seconds."},
                                    {"text": "Count every second."}]})
    sarovi = FakeSarovi(seconds_per_word=0.75)
    texts = RoutedText(revise=[UNCHANGED, shorter])
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 1 and voice["passed"]
        fits = checks(data, "voice")["fits_video"]
        assert fits["passed"] and 9.7 < fits["value"] <= 9.8


def test_voice_that_leaves_most_of_the_video_silent_is_lengthened_once():
    # Read fast, the script covers about a third of the video: before the gate, the director is
    # asked for longer lines, and the longer take passes on the first attempt.
    sarovi = FakeSarovi(seconds_per_word=0.3)
    texts = RoutedText(revise=LONGER)
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 1 and voice["passed"] and texts.count("revise") == 1
        assert checks(data, "voice")["speech_coverage"]["value"] >= 0.6
        revise = json.loads(next(user for kind, user in texts.calls if kind == "revise"))
        assert any("covers only" in item and "line 2 about" in item for item in revise["instructions"])
        assert sarovi.voiced_lines()[3:] == [line["text"] for line in json.loads(LONGER)["lines"]]


def test_reasonable_voice_coverage_keeps_first_take_and_avoids_extra_tts():
    # A clean take with breathing room should not spend another speech call
    # merely to reach the preferred 60% coverage.
    sarovi = FakeSarovi(seconds_per_word=0.48)
    texts = RoutedText()
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        coverage = checks(data, "voice")["speech_coverage"]
        assert 0.50 <= coverage["value"] < 0.60
        assert coverage["warning"] is True
        assert voice["attempts"] == 1
        assert texts.count("revise") == 0 and sarovi.count("tts") == 1


def test_voice_that_stays_too_short_after_one_repair_is_delivered_with_a_warning():
    # Coverage is a soft check: a script that may grow is still lengthened before the gate and
    # once more by the repair, but a voice that stays short no longer throws the paid render away.
    sarovi = FakeSarovi(seconds_per_word=0.3)
    texts = RoutedText(revise=UNCHANGED)
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2 and voice["passed"] and data["quality"]["passed"]
        assert {c["name"] for c in voice["checks"] if not c["passed"]} == {"speech_coverage"}
        assert checks(data, "voice")["speech_coverage"]["warning"] is True
        # One lengthening before the gate, then the gate's one repair; no more.
        assert texts.count("revise") == 2 and data["files"]


def _without_scene_timing(html: str) -> str:
    return re.sub(r" data-start='[\d.]+' data-duration='[\d.]+'(?=>)", "", html.replace("class='clip scene'", "class='scene'"))


def test_storyboard_scenes_are_used_and_logged_when_the_composition_has_none(caplog):
    plan = json.loads(plan_with())
    plan["html"] = _without_scene_timing(plan["html"])
    assert "data-duration='3.4'" not in plan["html"]
    texts = RoutedText(plan=json.dumps(plan))
    with caplog.at_level("INFO", logger="art-proxy.motion"), make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["timing_method"] == "scene"
        assert "storyboard" in data["quality"]["sections"]["subtitles"]["note"]
    assert any("scene windows taken from the storyboard" in r.getMessage() and data["id"] in r.getMessage()
               for r in caplog.records)


def test_continuous_fallback_reason_is_logged_per_job(caplog):
    plan = json.loads(plan_with())
    plan["html"] = _without_scene_timing(plan["html"])
    plan["scenes"] = [{"text": "Off the end", "start": 12, "duration": 3,
                       "transition": "cut", "archetype": "quote-card"}]  # nothing inside the video
    texts = RoutedText(plan=json.dumps(plan))
    with caplog.at_level("INFO", logger="art-proxy.motion"), make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["timing_method"] == "continuous"
        note = data["quality"]["sections"]["subtitles"]["note"]
        assert note.startswith("timing: continuous (fallback: ") and "timed scenes" in note
        assert "voice_sync_late_s" not in checks(data, "voice") and checks(data, "voice")["speech_coverage"]["passed"]
    fell_back = [r.getMessage() for r in caplog.records if "fell back to continuous timing" in r.getMessage()]
    assert len(fell_back) == 1 and data["id"] in fell_back[0] and "timed scenes" in fell_back[0]


def test_persian_word_split_across_spans_goes_to_the_director_repair():
    split = json.loads(plan_with(FA_SCRIPT))
    split["html"] = split["html"].replace("<h2 class='big' id='s3-a'>Make every</h2>",
                                          "<h2 class='big' id='s3-a'><span>شلوغی</span><span>‌ها</span></h2>")
    fixed = json.loads(plan_with(FA_SCRIPT))
    texts = RoutedText(classify=classification("speech", "fa", ("fa",)), plan=[json.dumps(split, ensure_ascii=False),
                                                                               json.dumps(fixed, ensure_ascii=False)])
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto", lang="fa"))
        assert data["status"] == "done", json.dumps(data["quality"])
        repair = [user for kind, user in texts.calls if kind == "plan"][1]
        assert "persian_split_word" in repair and "شلوغی‌ها" in repair
        assert "<span>‌ها</span>" not in client.renderer.rendered[0].html


# --- upstream retries -------------------------------------------------------------------------


@pytest.fixture
def no_retry_wait(monkeypatch):
    monkeypatch.setattr("app.motion_audio.RETRY_DELAYS_S", (0.0, 0.0, 0.0))


def test_rate_limited_and_failed_voice_calls_are_retried(no_retry_wait):
    # Per-line clips are several requests in a row: Sarovi's start rate limit, then a server
    # error, are waited out instead of failing the take.
    sarovi = FakeSarovi()
    sarovi.failures = [(429, "USER_START_RATE_LIMIT"), (502, "INVALID_OUTPUT")]
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert sarovi.failed == [(429, "USER_START_RATE_LIMIT"), (502, "INVALID_OUTPUT")]
        assert data["quality"]["sections"]["voice"]["attempts"] == 1 and sarovi.voiced_lines() == [l["text"] for l in SCRIPT]


def test_song_survives_one_invalid_output_from_the_music_model(no_retry_wait):
    texts = RoutedText(classify=classification("song", "en", ("en",)))
    sarovi = FakeSarovi()
    sarovi.failures = [(502, "INVALID_OUTPUT")]
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["mode_used"] == "song" and data["audio"]["note"] == ""
        assert sarovi.failed == [(502, "INVALID_OUTPUT")] and sarovi.count("tts") == 1 and sarovi.count("music") == 0


def test_out_of_credits_is_not_retried(no_retry_wait):
    sarovi = FakeSarovi()
    sarovi.failures = [(402, "INSUFFICIENT_CREDITS")]
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "unavailable"
        assert sarovi.failed == [(402, "INSUFFICIENT_CREDITS")] and sarovi.count("tts") == 0


# --- voice gates: pass / repair / fail ------------------------------------------------------------


@pytest.mark.parametrize("bad, failing", [
    ({"transcripts": ["completely different words were heard here"]}, "transcript_cer"),
    ({"transcripts": ["اسکرول را متوقف کن سه ثانیه اول هر ثانیه"]}, "language"),
    ({"take_options": [{"square": True, "amplitude": 1.0}]}, "clipping_samples"),
    ({"gap": 2.0}, "mid_speech_silence_s"),
])
def test_voice_gate_repairs_once(bad, failing):
    sarovi = FakeSarovi(**{k: v for k, v in bad.items() if k != "gap"})
    texts = RoutedText()
    if "gap" in bad:
        # A long pause inside line 1, in the first take only (pauses between scenes are fine).
        texts = RoutedText(plan=plan_with([{**SCRIPT[0], "text": "Stop. Scrolling."}, *SCRIPT[1:]]))
        original = sarovi.handler

        def handler(request, _state={"n": 0}):
            if request.url.path.endswith("/audio/speech"):
                _state["n"] += 1
                sarovi.gap = 1.6 if _state["n"] <= 3 else 0.4
            return original(request)
        sarovi.handler = handler
    with make_client(sarovi=sarovi, texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2 and voice["passed"]
        # A take that sounds wrong is voiced afresh (no reused clips): one call per take. The
        # long pause inside line 1 also stops the one-call take from splitting, so that first
        # take falls back to one call per line (1 + 3 calls) before the repair's one call.
        assert sarovi.count("tts") == (5 if "gap" in bad else 2)


def test_voice_gate_fails_after_one_repair_with_a_generic_error_and_refund():
    sarovi = FakeSarovi(transcripts=["nothing like the script"] * 2)
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "quality"
        assert data["quality"]["passed"] is False and data["quality"]["sections"]["voice"]["attempts"] == 2
        assert "nothing like" not in json.dumps(data)
        assert sarovi.count("tts") == 2 and sarovi.count("stt") == 2
        assert sarovi.tts_texts()[0] == sarovi.tts_texts()[1]  # the repair re-voiced the same script
        # The failed job gave its daily slot back: three more jobs are still allowed.
        assert all(post(client, prompt=f"next video number {i}").status_code == 202 for i in range(3))


def test_voice_gate_revoices_when_one_content_word_would_change_a_caption():
    sarovi = FakeSarovi(transcripts=[
        lambda heard: heard.replace("Win the first", "Lose the first", 1),
        "Lose the first three seconds.",
    ])
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2 and voice["passed"]
        assert checks(data, "voice")["caption_fidelity"]["passed"]
        assert checks(data, "voice")["transcript_cer"]["passed"]
        assert sarovi.count("tts") == 2


def test_voice_gate_checks_a_doubtful_line_before_revoicing():
    sarovi = FakeSarovi(transcripts=[
        lambda heard: heard.replace("Win the first", "Lose the first", 1),
        "Win the first three seconds.",
    ])
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["quality"]["sections"]["voice"]["attempts"] == 1
        assert checks(data, "voice")["caption_fidelity"]["passed"]
        assert sarovi.count("tts") == 1 and sarovi.count("stt") == 2
        assert "Win the first three seconds" in client.get(data["files"]["transcript"]).text
        captions = client.get(data["files"]["subtitles"]["en"]["srt"]).text
        assert "Win the first three seconds" in captions and "Lose the first" not in captions


def test_voice_gate_keeps_a_persistent_word_change_out_of_the_video():
    wrong_take = "Stop scrolling. Lose the first three seconds. Make every second count."
    sarovi = FakeSarovi(transcripts=[wrong_take, "Lose the first three seconds."] * 2)
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "quality"
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2
        assert not checks(data, "voice")["caption_fidelity"]["passed"]
        assert checks(data, "voice")["caption_fidelity"]["detail"] == "line 2"
        assert sarovi.count("tts") == 2 and sarovi.count("stt") == 4
        assert not data.get("files")


def test_numbers_not_on_screen_are_rewritten():
    script = [{**SCRIPT[0], "text": "Save 50% today."}, *SCRIPT[1:]]
    fixed = json.dumps({"lines": [{"text": "Save big today."}, *({"text": line["text"]} for line in SCRIPT[1:])]})
    texts = RoutedText(plan=plan_with(script), revise=fixed)
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        revise = json.loads(next(user for kind, user in texts.calls if kind == "revise"))
        assert any("50" in item and "not shown on screen" in item for item in revise["instructions"])
        assert checks(data, "voice")["script_matches_screen"]["passed"]


# --- song ---------------------------------------------------------------------------------------


def test_song_uses_jarvis_speech_over_a_local_bed_without_sarovi():
    texts = RoutedText(classify=classification("song", "en", ("en",)))
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto", prompt="a catchy jingle for our coffee shop"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["music_model"] == ""
        assert checks(data, "song")["generator"]["value"] == "tts_sung_over_ffmpeg_bed"
        assert client.sarovi.count("music") == 0 and client.sarovi.count("tts") >= 1

def body_has_no_secret(text):
    return SAROVI_SECRET not in text


def test_song_without_music_model_uses_sung_tts_over_a_bed():
    texts = RoutedText(classify=classification("song", "en", ("en",)))
    with make_client(texts=texts, sarovi=FakeSarovi(music=False)) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["mode_used"] == "song" and data["audio"]["music_model"] == ""
        assert checks(data, "song")["generator"]["value"] == "tts_sung_over_ffmpeg_bed"
        instructions = next(body for kind, body in client.sarovi.calls if kind == "tts")["instructions"]
        assert "Sing" in instructions and "beats per minute" in instructions


def test_rejected_song_falls_back_to_speech_and_says_so():
    texts = RoutedText(classify=classification("song", "en", ("en",)))
    # Both sung takes come back unintelligible; the voice-over that replaces them is fine.
    sarovi = FakeSarovi(transcripts=["la la la la la la la la la la la la", "la la la la la la la la la la la la"])
    texts.answers["revise"] = [UNCHANGED]
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        audio = data["audio"]
        assert audio["mode"] == "song" and audio["mode_used"] == "speech" and audio["note"] == "song_fell_back_to_speech"
        # The lyrics were rewritten as a spoken script sized to the scenes before being voiced.
        rewrite = json.loads(next(user for kind, user in texts.calls if kind == "revise"))
        assert rewrite["kind"] == "voice-over script" and "read aloud as a voice-over" in rewrite["instructions"][0]
        assert "line 2 about 7 words" in rewrite["instructions"][0]
        sections = data["quality"]["sections"]
        assert sections["song"]["passed"] is False and sections["song"]["gating"] is False
        assert sections["voice"]["passed"] and data["quality"]["passed"]
        assert sarovi.count("music") == 0 and sarovi.count("tts") == 3


# --- translation gates --------------------------------------------------------------------------


GOOD_REVIEW = json.dumps({"back_translation": [], "score": 0.93, "terms_preserved": True, "issues": []})


def test_translation_keeps_line_count_and_is_repaired_once():
    wrong_count = json.dumps({"lines": ["یک خط"], "protected_terms": []}, ensure_ascii=False)
    # The translator retries a wrong count itself once; the gate then repairs once more.
    texts = RoutedText(translate=[wrong_count, wrong_count, None], review=GOOD_REVIEW)
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        translation = data["quality"]["sections"]["translation"]
        assert translation["attempts"] == 2 and translation["passed"]
        fa = parse_srt(client.get(data["files"]["subtitles"]["fa"]["srt"]).text)
        en = parse_srt(client.get(data["files"]["subtitles"]["en"]["srt"]).text)
        assert len(fa) == len(en) and all(c.text.startswith("فارسی") for c in fa)
        assert [(c.start, c.end) for c in fa] == [(c.start, c.end) for c in en]


def test_low_meaning_score_is_repaired_with_the_reviewers_issues():
    low = json.dumps({"back_translation": [], "score": 0.6, "terms_preserved": True, "issues": ["tone lost"]})
    texts = RoutedText(review=[low, GOOD_REVIEW])
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        translation = data["quality"]["sections"]["translation"]
        assert translation["attempts"] == 2
        assert {c["name"]: c["value"] for c in translation["checks"]}["translation_meaning"] == 0.93
        retry = json.loads([user for kind, user in texts.calls if kind == "translate"][-1])
        assert "tone lost" in retry["fix_these_problems_from_the_previous_attempt"]


def test_translation_that_changes_a_number_fails_after_repair():
    script = [{**SCRIPT[0], "text": "Stop scrolling for 3 seconds."}, *SCRIPT[1:]]

    def changes_number(payload):
        return json.dumps({"lines": [line.replace("3", "5") for line in payload["source_lines"]], "protected_terms": []})
    texts = RoutedText(plan=plan_with(script), translate=changes_number)
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "quality"
        translation = data["quality"]["sections"]["translation"]
        assert translation["attempts"] == 2
        assert {c["name"] for c in translation["checks"] if not c["passed"]} == {"translation_numbers"}


# --- captions -----------------------------------------------------------------------------------


def test_caption_layout_problem_is_repaired_with_reserved_space_then_fails():
    # Check 1 is the director's composition; 2 and 3 are the captioned versions.
    with make_client(check_problems=[[], ["layout_overflow: .mv-cap clipped"], []]) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["quality"]["sections"]["captions"]["attempts"] == 2
        from app.motion_subtitles import CAPTION_FONT_PX
        caption_sizes = re.findall(r"\.mv-cap-t\d+ p\{font-size:(\d+)px", client.renderer.rendered[0].html)
        assert caption_sizes and max(map(int, caption_sizes)) == CAPTION_FONT_PX
        assert 'id="mv-scene-stage"' in client.renderer.rendered[0].html
    with make_client(check_problems=[[], ["layout_overflow"], ["layout_overflow"]]) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "quality"


# --- rate limits --------------------------------------------------------------------------------


def test_motion_and_transcription_keep_independent_speech_quotas():
    with make_client(speech_per_day=3) as client:
        data = finish(client, post(client, category="auto", ip="192.0.2.50"))
        assert data["status"] == "done"
        # The existing production namespaces intentionally give transcription and
        # motion separate counters. All calls still use the configured daily cap.
        for _ in range(3):
            response = client.post("/speech/transcribe", json={
                "audioBase64": base64.b64encode(b"x").decode(), "mediaType": "audio/wav"},
                headers={"X-Forwarded-For": "192.0.2.50"})
            assert response.status_code != 429
        limited = client.post("/speech/transcribe", json={
            "audioBase64": base64.b64encode(b"x").decode(), "mediaType": "audio/wav"},
            headers={"X-Forwarded-For": "192.0.2.50"})
        assert limited.status_code == 429

def test_speech_limit_makes_auto_audio_silent_but_fails_an_explicit_choice():
    with make_client(speech_per_day=1) as client:
        data = finish(client, post(client, category="auto", ip="192.0.2.60"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert data["audio"]["mode"] == "none" and data["audio"]["note"] == "speech_limit"
        assert client.renderer.rendered[-1].audio_path is None
        explicit = finish(client, post(client, category="auto", ip="192.0.2.60", audio_mode="speech"))
        assert explicit["status"] == "failed" and explicit["error"] == "rate_limited"


def test_motion_concurrency_stays_at_one():
    assert MotionSettings().max_concurrent == 1 and MotionSettings.from_env().max_concurrent == 1


def test_quote_verbatim_normalization():
    from app.motion_models import MotionPlan
    from app.motion_quality import quote_check
    plan = MotionPlan.model_validate(json.loads(plan_with()))
    plan = plan.model_copy(update={"category": "quote", "protected_quotes": ["آرامش، میان شلوغی‌ها"]})
    plan.scenes[0].text = "آرامش، میان شلوغی‌ها"
    plan.narration.lines[0].text = "آرامش میان شلوغی ها!"
    assert quote_check(plan).passed
    plan.narration.lines[0].text = "نفس عمیق بکش"
    assert not quote_check(plan).passed


def test_one_exact_quote_rejects_extra_spoken_words():
    from app.motion_models import MotionPlan
    from app.motion_quality import quote_check
    plan = MotionPlan.model_validate(json.loads(plan_with()))
    plan = plan.model_copy(update={"protected_quotes": [QUOTE_FA], "quote_only": True})
    plan.scenes[0].text = QUOTE_FA
    plan.narration.lines[0].text = QUOTE_FA
    plan.narration.lines[1].text = "نادری کو تهران"
    assert not quote_check(plan).passed
    plan.narration.lines = [plan.narration.lines[0]]
    assert quote_check(plan).passed


def test_quote_only_lines_keep_one_complete_occurrence_and_preserve_split_quote():
    from app.motion_director import quote_only_lines
    from app.motion_models import MotionPlan

    plan = MotionPlan.model_validate(json.loads(plan_with()))
    quote = "Soften your pace"
    plan.narration.lines[0].text = quote
    plan.narration.lines[1].text = quote
    plan.narration.lines[2].text = "See the quiet ridges rise"
    assert quote_only_lines(plan, quote) == [plan.narration.lines[0]]

    pieces = ["Keep these", "exact words", "unchanged"]
    for line, text in zip(plan.narration.lines, pieces):
        line.text = text
    assert quote_only_lines(plan, " ".join(pieces)) == plan.narration.lines
    assert quote_only_lines(plan, "A different quote") == []


@pytest.mark.anyio
async def test_user_selected_quote_repeated_by_planner_is_spoken_once_without_repair():
    from app.motion_audio_plan import AudioChoice
    from app.motion_director import MotionDirector
    from app.motion_models import FORMATS

    quote = "Soften your pace"
    texts = RoutedText(
        classify=classification("speech", "en", ("en",), category="quote"),
        plan=plan_texts([quote, quote, "Quiet ridges"], [quote, quote, "See quiet ridges"]),
    )
    plan = await MotionDirector(texts).direct(
        prompt="A calm quote about slowing down",
        lang="en",
        spec=FORMATS["reel"],
        duration=10,
        style="minimal",
        category="quote",
        audio=AudioChoice(audio_mode="speech"),
        audio_available=True,
    )

    assert plan.protected_quotes == [quote] and plan.quote_only
    assert [line.text for line in plan.narration.lines] == [quote]
    assert texts.count("revise") == 0


@pytest.mark.anyio
@pytest.mark.parametrize("repair_works", [True, False])
async def test_quote_verbatim_repairs_once_then_fails(repair_works, tmp_path):
    from app.motion_models import MotionPlan
    from app.motion_audio_plan import ResolvedAudio
    from app.motion_quality import QualityReport, QualityError
    from app.motion_soundtrack import SoundtrackBuilder, Take
    plan = MotionPlan.model_validate(json.loads(plan_with()))
    plan = plan.model_copy(update={"category": "quote", "protected_quotes": ["Keep the exact quote"],
                                  "audio": ResolvedAudio(mode="speech", language="en")})
    plan.scenes[0].text = "Keep the exact quote"
    class Repair:
        calls = 0
        async def revise_narration(self, plan, problems, duration):
            self.calls += 1
            assert any("quote" in p for p in problems)
            if repair_works:
                plan.narration.lines[0].text = "Keep the exact quote"
            return plan
    director = Repair()
    builder = SoundtrackBuilder(None, director, None)
    attempts = []
    async def produce(p, n, fresh=False):
        attempts.append(n)
        return Take("speech", tmp_path / "audio.wav", p.narration.text, [], [], "scene", []), p
    report = QualityReport()
    if repair_works:
        await builder._gated("voice", produce, plan, report, 10)
    else:
        with pytest.raises(QualityError, match="voice failed after repair"):
            await builder._gated("voice", produce, plan, report, 10)
    assert attempts == [1, 2] and director.calls == 1
    check = report.sections["voice"]["checks"][0]
    assert check["name"] == "quote_verbatim" and check["passed"] == repair_works


@pytest.mark.anyio
async def test_long_quote_retimed_and_non_quote_narration_removed():
    from app.motion_director import MotionDirector
    from app.motion_audio_plan import AudioChoice
    from app.motion_models import FORMATS
    quote = "Keep these exact words even when the scene is too short"
    original = json.loads(plan_with())
    original["scenes"][0]["text"] = quote
    original["narration"]["lines"][0]["text"] = quote
    retimed = json.loads(json.dumps(original))
    retimed["scenes"][0]["duration"] = 7
    retimed["narration"]["lines"][0]["end"] = 7
    for i in (1, 2):
        retimed["scenes"][i].update(start=7 + (i-1)*1.5, duration=1.5)
        retimed["narration"]["lines"][i].update(start=7 + (i-1)*1.5, end=7+i*1.5, text="More words " * 15)
    texts = RoutedText(plan=[json.dumps(original), json.dumps(retimed)])
    plan = await MotionDirector(texts).direct(prompt=f'A video of «{quote}»', lang="en", spec=FORMATS["reel"], duration=10,
        style="minimal", category="quote", audio=AudioChoice(audio_mode="speech"), audio_available=True)
    assert texts.count("plan") == 2
    assert plan.scenes[0].duration == 7 and plan.narration.lines[0].text == quote
    assert len(plan.narration.lines) == 1 and plan.quote_only
    assert texts.count("revise") == 0



def plan_texts(scene_texts: list[str], spoken: list[str] | None = None) -> str:
    """plan_with(), with the given text on its three scenes and one narration line per scene."""
    plan = json.loads(plan_with())
    for scene, text in zip(plan["scenes"], scene_texts):
        scene["text"] = text
    for line, text in zip(plan["narration"]["lines"], spoken or scene_texts):
        line["text"] = text
    return json.dumps(plan, ensure_ascii=False)


def brief_of(texts: RoutedText) -> str:
    return next(user for kind, user in texts.calls if kind == "plan")


async def directed(texts: RoutedText, prompt: str, *, category: str, lang: str = "en"):
    from app.motion_director import MotionDirector
    from app.motion_audio_plan import AudioChoice
    from app.motion_models import FORMATS
    return await MotionDirector(texts).direct(
        prompt=prompt, lang=lang, spec=FORMATS["reel"], duration=10, style="minimal", category=category,
        audio=AudioChoice(audio_mode="speech"), audio_available=True)


def test_apostrophes_never_open_a_quote():
    from app.motion_director import extract_quotes
    assert extract_quotes("Naderico's roast, don't miss it") == []
    assert extract_quotes("Naderico’s roast, don’t miss it") == []
    assert extract_quotes("Roast 'n' brew at Naderico's — don't wait") == []
    assert extract_quotes("Don't wait: Naderico's 'Sunrise blend' ships today") == ["Sunrise blend"]
    assert extract_quotes('A video of «آرامش» and "Dawn Roast"') == ["آرامش", "Dawn Roast"]


@pytest.mark.anyio
async def test_quote_in_another_script_is_rendered_in_the_voice_language():
    """An English hook with a Persian voice-over: the voice cannot say it, so it is not gated."""
    from app.motion_director import TRANSLATED_QUOTE_DIRECTION
    from app.motion_quality import quote_check
    texts = RoutedText(classify=classification("speech", "fa", ("fa",)),
                       plan=plan_texts(["برشته در سپیده‌دم", "۲۰٪ تخفیف", "امروز سفارش بده"]))
    plan = await directed(texts, "Launch promo, hook 'Roasted at dawn', Persian voice-over", category="product_promo")
    assert plan.protected_quotes == []
    assert quote_check(plan).passed
    brief = brief_of(texts)
    assert TRANSLATED_QUOTE_DIRECTION.format(spoken="Persian") in brief and "Roasted at dawn" in brief


@pytest.mark.anyio
async def test_quote_in_the_voice_language_stays_enforced():
    """«…» with a Persian voice is still immutable; the English product name beside it is not."""
    from app.motion_director import QUOTE_DIRECTION
    from app.motion_quality import quote_check
    quote = "آرامش یعنی پیدا کردن خودت"
    texts = RoutedText(classify=classification("speech", "fa", ("fa",)),
                       plan=plan_texts([quote, "دم نوشیدنی", "Naderico Dawn"]))
    prompt = f'یک پرومو با «{quote}» برای "Naderico Dawn" بساز و این جمله را عیناً بگو'
    plan = await directed(texts, prompt, category="product_promo", lang="fa")
    assert plan.protected_quotes == [quote]
    assert quote_check(plan).passed
    assert QUOTE_DIRECTION in brief_of(texts)


@pytest.mark.anyio
async def test_quoted_product_name_in_a_promo_is_a_hint_not_a_gate():
    from app.motion_director import HINTED_QUOTE_DIRECTION
    from app.motion_quality import quote_check
    texts = RoutedText()
    plan = await directed(texts, 'Promo for Naderico, our "Dawn Roast" blend, 20% off this week',
                          category="product_promo")
    assert plan.protected_quotes == []
    # The script never says "Dawn Roast"; outside an exact-wording brief that is not a failure.
    assert "Dawn Roast" not in plan.narration.text and quote_check(plan).passed
    brief = brief_of(texts)
    assert HINTED_QUOTE_DIRECTION in brief and "Dawn Roast" in brief


@pytest.mark.anyio
async def test_quote_category_protects_only_the_main_quote_scene():
    """No quote marks in the brief: the quotation is protected, the kicker label is not."""
    from app.motion_quality import quote_check
    quote = "آرامش یعنی پیدا کردن خودت در میان شلوغی‌ها"
    label = "یک جمله برای امروز"
    texts = RoutedText(classify=classification("speech", "fa", ("fa",)),
                       plan=plan_texts([label, quote, "نادریکو"]))
    plan = await directed(texts, "یک ویدیوی انگیزشی فارسی بساز", category="quote", lang="fa")
    assert plan.protected_quotes == [quote]
    assert quote_check(plan).passed


@pytest.mark.anyio
async def test_auto_quote_category_does_not_invent_an_immutable_quote():
    """An inferred communication category is not an exact-copy instruction from the user."""
    from app.motion_director import QUOTE_DIRECTION
    from app.motion_quality import quote_check
    texts = RoutedText(
        classify=classification("speech", "en", ("en",), category="quote"),
        plan=plan_texts(
            ["Slow down", "Breathe in the mist", "One step at a time"],
            ["Let things soften", "Breathe in the mist", "Stay in stillness"],
        ),
    )
    plan = await directed(texts, "A calm video about slowing down in misty mountains", category="auto")
    assert plan.category == "quote"
    assert plan.protected_quotes == [] and not plan.quote_only
    assert quote_check(plan).passed
    assert QUOTE_DIRECTION not in brief_of(texts)


@pytest.mark.anyio
async def test_labelled_quote_without_quote_marks_is_still_protected():
    from app.motion_quality import quote_check
    quote = "Keep going"
    texts = RoutedText(
        classify=classification("speech", "en", ("en",), category="quote"),
        plan=plan_texts([quote, "End", "Hold"], [quote, "End", "Hold"]),
    )
    plan = await directed(texts, f"Quote: {quote}", category="auto")
    assert plan.protected_quotes == [quote] and plan.quote_only
    assert quote_check(plan).passed


# --- the voice that lands a hair too long --------------------------------------------------


def layout_ending_at(end: float, *, spoken: float = 3.0, tempo: float = 1.0):
    """A three-line layout whose last line ends at `end` in a 10 s video (its window is 9.7)."""
    from app.motion_soundtrack import Layout
    return Layout(lengths=[3.0, 3.0, spoken], spans=[(0.3, 3.3), (3.4, 6.6), (round(end - spoken, 4), end)],
                  tempos=[1.0, 1.0, tempo], rooms=[3.0, 3.0, 3.0], line_windows=[], overflow={})


def test_a_voice_a_few_hundredths_long_is_nudged_to_fit_instead_of_rewritten():
    """Sample 1 failed on a take that ended at 9.74 s with the window at 9.7 s."""
    from app.motion_soundtrack import FIT_TEMPO, MAX_TEMPO
    layout = layout_ending_at(9.74, spoken=3.04)
    layout.fit_tail(10)
    assert layout.spans[-1][1] == 9.7
    assert 1.0 < layout.tempos[-1] <= FIT_TEMPO <= MAX_TEMPO
    # Only the overrunning line is touched.
    assert layout.tempos[:-1] == [1.0, 1.0] and layout.spans[0] == (0.3, 3.3)


def test_a_voice_inside_its_window_is_left_exactly_as_it_was():
    layout = layout_ending_at(9.2)
    layout.fit_tail(10)
    assert layout.tempos == [1.0, 1.0, 1.0] and layout.spans[-1][1] == 9.2


def test_an_overrun_past_the_tolerance_is_a_script_problem_not_a_nudge():
    from app.motion_soundtrack import FITS_OVERRUN_S
    layout = layout_ending_at(9.7 + FITS_OVERRUN_S + 0.05, spoken=3.0)
    layout.fit_tail(10)
    assert layout.tempos[-1] == 1.0  # untouched: the gate and the rewrite deal with it
    assert layout.script_problems(["one", "two", "three"], 10)


def test_a_nudge_that_would_need_more_than_the_fit_tempo_is_refused():
    from app.motion_soundtrack import FIT_TEMPO
    # A 0.1 s overrun on a 1.2 s line needs ~1.09x, far past the inaudible nudge.
    layout = layout_ending_at(9.8, spoken=1.2)
    layout.fit_tail(10)
    assert layout.tempos[-1] == 1.0 and layout.spans[-1][1] == 9.8
    assert 1.2 / (1.2 - 0.1) > FIT_TEMPO


def test_a_line_already_sped_up_is_never_nudged_past_the_hard_tempo_limit():
    from app.motion_soundtrack import MAX_TEMPO
    layout = layout_ending_at(9.74, spoken=3.04, tempo=MAX_TEMPO)
    layout.fit_tail(10)
    assert layout.tempos[-1] == MAX_TEMPO and layout.spans[-1][1] == 9.74


def test_after_the_nudge_a_near_miss_is_inside_the_gate_and_a_long_take_is_not():
    """What the gate asks of the finished layout: end within the window, plus the tolerance."""
    from app.motion_soundtrack import FITS_OVERRUN_S, FITS_TAIL_S
    allowed = 10 - FITS_TAIL_S + FITS_OVERRUN_S
    near = layout_ending_at(9.74, spoken=3.04)
    near.fit_tail(10)
    assert near.spans[-1][1] <= allowed
    long_take = layout_ending_at(9.95, spoken=3.0)
    long_take.fit_tail(10)
    assert long_take.spans[-1][1] > allowed


@pytest.mark.parametrize("configured,expected", [(None, True), ("0.30", False)])
def test_song_cer_035_configurable(monkeypatch, configured, expected):
    import app.motion_soundtrack as soundtrack
    monkeypatch.setattr(soundtrack, "cer", lambda *args, **kwargs: 0.35)
    if configured is None:
        monkeypatch.delenv("MOTION_SONG_MAX_CER", raising=False)
    else:
        monkeypatch.setenv("MOTION_SONG_MAX_CER", configured)
    texts = RoutedText(classify=classification("song", "en", ("en",)))
    texts.answers["revise"] = [UNCHANGED]
    with make_client(texts=texts) as client:
        data = finish(client, post(client, category="auto"))
        assert client.ms.song_max_cer == (0.4 if configured is None else 0.3)
        song = checks(data, "song")
        assert song["transcript_cer"]["value"] == 0.35
        assert song["transcript_cer"]["passed"] == expected
        assert song["transcript_cer"]["limit"] == ("< 0.4" if expected else "< 0.3")
        assert data["quality"]["sections"]["song"]["attempts"] == (1 if expected else 2)


def test_quote_verbatim_pass_recorded_without_repair():
    texts = RoutedText()
    with make_client(texts=texts, sarovi=FakeSarovi(transcripts=["Stop scrolling."])) as client:
        data = finish(client, post(client, prompt='Read "Stop scrolling." word for word'))
        assert data["status"] == "done"
        assert checks(data, "voice")["quote_verbatim"]["passed"]
        assert data["quality"]["sections"]["voice"]["attempts"] == 1
        assert texts.count("revise") == 0


# --- one TTS call per script, line cache, background image ------------------------------------

LINES = [line["text"] for line in SCRIPT]


def test_one_call_take_that_does_not_split_falls_back_to_one_call_per_line():
    # The voice ignores the long pause asked for at line breaks: the take cannot be cut into
    # its three lines, so each line is voiced on its own and the scene sync still passes.
    sarovi = FakeSarovi(line_gap=0.4)
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert sarovi.tts_texts() == ["\n\n".join(LINES), *LINES]
        voice = checks(data, "voice")
        assert data["quality"]["sections"]["voice"]["attempts"] == 1
        assert voice["voice_sync_late_s"]["passed"] and voice["subtitle_sync_late_s"]["passed"]
        assert voice["speech_coverage"]["passed"] and voice["transcript_cer"]["value"] == 0


def test_one_call_script_instructions_ask_for_line_break_pauses():
    with make_client() as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        body = next(body for kind, body in client.sarovi.calls if kind == "tts")
        assert "pause for about 1.5 seconds at every line break" in body["instructions"]
        assert body["model"] == TTS_MODEL


# A 10 s take of LINES: lead-in, a 1.5 s break after lines 1 and 2, a short pause in line 2.
TAKE = [(0.0, 0.2), (1.4, 2.9), (3.5, 3.9), (5.9, 7.4), (9.7, 10.0)]


def test_line_cuts_split_at_the_middle_of_each_line_break():
    assert line_cuts(TAKE, 10.0, LINES) == [2.15, 6.65]


def test_line_cuts_accept_the_shorter_breaks_of_a_real_english_take():
    # Pauses measured on a real five-line English take from gemini-3.8-flash-lite-tts: the
    # line breaks were 0.77-0.91 s, the pauses after a comma 0.31-0.38 s.
    pauses = [(0.014, 0.262), (1.872, 2.639), (3.43, 4.199), (4.616, 4.996), (5.812, 6.719), (7.023, 7.334),
              (8.247, 9.117), (9.635, 9.96)]
    texts = ["Three tips for better sleep.", "Dim the lights.", "Next, put the phone away.", "Then, keep the room cool.",
             "Good night."]
    assert line_cuts(pauses, 9.96, texts) == [2.256, 3.814, 6.266, 8.682]


@pytest.mark.parametrize("pauses, texts", [
    # A long pause inside line 2: three breaks for three lines.
    ([(0.0, 0.2), (1.4, 2.9), (3.3, 4.5), (5.9, 7.4), (9.7, 10.0)], LINES),
    # The second break is too short to tell from a pause between sentences.
    ([(0.0, 0.2), (1.4, 2.9), (3.5, 3.9), (5.9, 6.4), (9.7, 10.0)], LINES),
    # Two pauses over 0.6 s, but the second barely stands out from the pause inside line 2.
    ([(0.0, 0.2), (1.4, 2.9), (3.5, 4.05), (5.9, 6.55), (9.7, 10.0)], LINES),
    # One break, but the long line comes out shorter than the one-word line.
    ([(0.0, 0.2), (1.0, 2.5), (9.7, 10.0)], ["Make every second count and win the first three seconds.", "Go."]),
])
def test_line_cuts_refuse_a_take_that_does_not_match_its_lines(pauses, texts):
    assert line_cuts(pauses, 10.0, texts) is None


@pytest.mark.anyio
async def test_split_take_cuts_real_audio_into_one_clip_per_line(tmp_path):
    from app.motion_audio import media_duration
    take = tmp_path / "take.wav"
    take.write_bytes(tone_wav(LINES, seconds_per_word=0.5, gap=0.4, breaks=frozenset({0, 1}), line_gap=1.5))
    clips = await split_take(take, LINES, tmp_path)
    assert clips is not None and len(clips) == 3
    lengths = [await media_duration(clip, tmp_path) for clip in clips]
    # Each clip holds its line's tone (0.5 s per word) plus half of each neighbouring break.
    assert lengths[0] == pytest.approx(0.2 + 1.0 + 0.75, abs=0.05)
    assert lengths[1] == pytest.approx(0.75 + 2.5 + 0.75, abs=0.05)
    assert sum(lengths) == pytest.approx(await media_duration(take, tmp_path), abs=0.05)
    flat = tmp_path / "flat.wav"
    flat.write_bytes(tone_wav(LINES, seconds_per_word=0.5, gap=0.4))
    assert await split_take(flat, LINES, tmp_path) is None


@pytest.mark.anyio
async def test_master_reaches_target_with_a_short_peak_in_sparse_speech(tmp_path):
    take = tmp_path / "spiky.wav"
    frames = bytearray()
    rate = 24000
    for sample_index in range(rate * 5):
        seconds = sample_index / rate
        amplitude = (0.99 if 2 <= seconds < 2.04 else
                     0.025 if 0.4 <= seconds < 1.6 or 2.2 <= seconds < 3.6 else 0)
        value = int(amplitude * 32767 * math.sin(2 * math.pi * 440 * seconds))
        frames.extend(value.to_bytes(2, "little", signed=True))
    with wave.open(str(take), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(frames)
    mixed = tmp_path / "mixed.wav"
    await master(take, mixed, duration=5, placement=Placement(offset_s=0, fade_s=0.2), workdir=tmp_path)
    assert abs(await loudness(mixed, tmp_path) + 14) <= 1.5


@pytest.mark.parametrize("setting, mode, painted", [
    ("", "speech", False), ("auto", "speech", True), ("off", "speech", False),
    ("", "none", True), ("off", "none", False),
])
def test_background_image_follows_motion_background_image(setting, mode, painted):
    narration = SCRIPT if mode == "speech" else None
    texts = RoutedText(classify=classification(mode, "en", ("en",) if mode == "speech" else ()),
                       plan=plan_with(narration, background="a misty mountain lake at dawn"))
    with make_client(texts=texts, background_image=setting) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert client.sarovi.count("image") == (1 if painted else 0)


@pytest.mark.parametrize("setting, mode, wanted", [
    ("", "speech", False), ("", "song", True), ("", "none", True),
    ("auto", "speech", True), ("off", "song", False),
])
def test_background_image_policy(setting, mode, wanted):
    assert replace(MotionSettings(), background_image=setting).wants_background_image(mode) is wanted


def test_background_image_setting_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("MOTION_BACKGROUND_IMAGE", " Auto ")
    assert MotionSettings.from_env().background_image == "auto"
    monkeypatch.delenv("MOTION_BACKGROUND_IMAGE")
    assert MotionSettings.from_env().background_image == ""


# --- a locked Persian quote, and clipping measured where the viewer hears it ------------------

QUOTE_FA = "ما ایده شما را به وب‌سایت و هوش مصنوعی تبدیل می‌کنیم"
# The brief of the job that failed on 2026-10-21: a 10 s brand reel saying one exact sentence.
QUOTE_BRIEF = ("یک ریلز ۱۰ ثانیه‌ای برای نادری کو، استودیوی طراحی وب و هوش مصنوعی در تهران. "
               f"با صدای فارسی بگو: «{QUOTE_FA}»")


def test_quote_protection_uses_incoming_scene_during_overlap():
    from app.motion_director import protected_lines, script_locked
    from app.motion_models import MotionPlan

    data = json.loads(plan_with())
    data["protected_quotes"] = [QUOTE_FA]
    data["scenes"] = [
        {"text": QUOTE_FA, "start": 0, "duration": 7, "transition": "cut", "archetype": "quote-card"},
        {"text": "نادری کو در تهران", "start": 6.6, "duration": 3.4,
         "transition": "panel-wipe", "archetype": "colour-block"},
    ]
    data["narration"] = {"lines": [
        {"text": QUOTE_FA, "start": 0, "end": 6.6},
        {"text": "نادری کو در تهران", "start": 6.6, "end": 9.7},
    ]}
    plan = MotionPlan.model_validate(data)
    assert protected_lines(plan) == {0: QUOTE_FA}
    assert not script_locked(plan)


def quote_plan(scenes: list[tuple[str, float, float]], lines: list[tuple[str, float, float]]) -> str:
    """A Persian plan whose composition and storyboard share the given (text, start, end) scenes."""
    plan = json.loads(plan_with())
    html = plan["html"]
    for (old_start, old_duration), (_, start, end) in zip((("0", "3.4"), ("3.4", "3.4"), ("6.8", "3.2")), scenes):
        html = html.replace(f"data-start='{old_start}' data-duration='{old_duration}'",
                            f"data-start='{start:g}' data-duration='{round(end - start, 2):g}'", 1)
    plan["html"] = html
    plan["scenes"] = [{"text": text, "start": start, "duration": round(end - start, 2),
                       "transition": "cut", "archetype": archetype}
                      for (text, start, end), archetype in zip(scenes, ("quote-card", "giant-numeral", "colour-block"))]
    plan["narration"] = {"lines": [{"text": text, "start": start, "end": end} for text, start, end in lines]}
    return json.dumps(plan, ensure_ascii=False)


def post_quote_brief(client):
    return post(client, prompt=QUOTE_BRIEF, lang="fa", category="brand")


def test_pure_quote_script_is_delivered_with_a_coverage_warning_and_never_lengthened():
    """The failed job's shape: the whole script is the quote, spread over every scene, and it
    covers ~57% of the video. No rewrite can lengthen it, so none is asked for and the video
    is delivered with coverage as a warning."""
    pieces = ["ما ایده شما را", "به وب‌سایت و هوش مصنوعی", "تبدیل می‌کنیم"]
    scenes = [(pieces[0], 0, 3.4), (pieces[1], 3.4, 6.8), (pieces[2], 6.8, 10)]
    texts = RoutedText(classify=classification("speech", "fa", ("fa",), gender="male"), plan=quote_plan(scenes, scenes))
    sarovi = FakeSarovi(seconds_per_word=0.483)
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post_quote_brief(client))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = data["quality"]["sections"]["voice"]
        assert voice["passed"] and voice["attempts"] == 1 and data["quality"]["passed"]
        coverage = checks(data, "voice")["speech_coverage"]
        assert 0.55 <= coverage["value"] < 0.6 and not coverage["passed"] and coverage["warning"] is True
        assert checks(data, "voice")["quote_verbatim"]["passed"]
        # No lengthening rewrite, no added line (the quote has every scene), one take.
        assert texts.count("revise") == 0 and texts.count("add_line") == 0 and sarovi.count("tts") == 1
        assert sarovi.voiced_lines() == pieces


def test_single_exact_quote_drops_a_brand_line_and_leaves_that_scene_silent():
    """A brief asking to say one exact quote removes an extra brand line before TTS."""
    scenes = [(QUOTE_FA, 0, 6.8), ("نادری کو", 6.8, 8.6), ("naderico.pro", 8.6, 10)]
    texts = RoutedText(classify=classification("speech", "fa", ("fa",), gender="male"),
                       plan=quote_plan(scenes, [(QUOTE_FA, 0, 6.8), ("نادری کو", 6.8, 8.6)]))
    sarovi = FakeSarovi(seconds_per_word=0.5, transcripts=[QUOTE_FA])
    with make_client(texts=texts, sarovi=sarovi) as client:
        data = finish(client, post_quote_brief(client))
        assert data["status"] == "done", json.dumps(data["quality"])
        assert texts.count("add_line") == 0 and texts.count("revise") == 0
        assert sarovi.voiced_lines() == [QUOTE_FA] and sarovi.count("tts") == 1
        voice = checks(data, "voice")
        assert not voice["speech_coverage"]["passed"] and voice["speech_coverage"]["warning"]
        assert voice["quote_verbatim"]["passed"]
        assert voice["voice_sync_late_s"]["passed"] and data["quality"]["sections"]["voice"]["attempts"] == 1
        # The storyboard brief asked for the lone quote to sit in a scene sized to it.
        assert "There is one immutable quote" in brief_of(texts)


def test_a_few_flat_tops_in_the_tts_take_are_a_warning_when_the_master_is_clean():
    sarovi = FakeSarovi(take_options=[{"flat_tops": 3}])
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = checks(data, "voice")
        assert voice["tts_clipping"]["value"] == 12 and voice["tts_clipping"]["warning"] is True
        assert "(audible)" not in voice["tts_clipping"]["detail"]
        assert voice["clipping_samples"]["passed"] and voice["clipping_samples"]["value"] == 0
        assert voice["clipping_samples"]["detail"] == "mastered mix"
        # Not audible: no new take.
        assert data["quality"]["sections"]["voice"]["attempts"] == 1 and sarovi.count("tts") == 1


def test_an_audibly_clipped_tts_take_is_voiced_again_once_and_then_delivered():
    sarovi = FakeSarovi(take_options=[{"square": True, "amplitude": 1.0}] * 2)
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "done", json.dumps(data["quality"])
        voice = checks(data, "voice")
        assert data["quality"]["sections"]["voice"]["attempts"] == 2 and sarovi.count("tts") == 2
        assert voice["tts_clipping"]["warning"] is True and "(audible)" in voice["tts_clipping"]["detail"]
        assert voice["clipping_samples"]["passed"]


def test_a_master_that_clips_still_fails_after_one_repair(monkeypatch):
    import app.motion_soundtrack as soundtrack
    from app.motion_audio import ffmpeg
    real_master = soundtrack.master

    async def hot_master(take, out, **kwargs):
        await real_master(take, out, **kwargs)
        hot = out.with_name(out.stem + "-hot.wav")
        await ffmpeg(["-y", "-v", "error", "-i", str(out), "-af", "volume=20dB", "-c:a", "pcm_s16le", str(hot)],
                     kwargs["workdir"])
        hot.replace(out)
        return out

    monkeypatch.setattr(soundtrack, "master", hot_master)
    sarovi = FakeSarovi()
    with make_client(sarovi=sarovi) as client:
        data = finish(client, post(client, category="auto"))
        assert data["status"] == "failed" and data["error"] == "quality"
        voice = data["quality"]["sections"]["voice"]
        assert voice["attempts"] == 2 and not voice["passed"]
        failed = [c for c in voice["checks"] if not c["passed"]]
        assert [c["name"] for c in failed] == ["clipping_samples"] and "warning" not in failed[0]
        assert sarovi.count("tts") == 2  # the repair voiced a fresh take


def overshooting_take(path: Path, rate: int = 24000, seconds: float = 1.0) -> None:
    """A 1 kHz tone 0.26 dB over full scale, clamped: at 24 kHz each peak is two clamped samples
    (not a flat top by the gate's three-sample rule), but between them the waveform goes over."""
    peak_at = rate / 1000 / 4 - 0.5  # each peak falls between two samples
    values = [max(-1.0, min(1.0, 1.03 * math.sin(2 * math.pi * 1000 * (n - peak_at) / rate)))
              for n in range(int(rate * seconds))]
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"".join(int(round(v * 32767)).to_bytes(2, "little", signed=True) for v in values))


@pytest.mark.anyio
async def test_placing_clips_adds_no_clipping(tmp_path):
    """The clipping of 2026-10-21 was ours: resampling a full-scale TTS take to 48 kHz in 16 bits
    turns its single overs into flat tops. With the headroom every clip gets on the way in,
    neither the resampling nor placing the clips (back to back, or sped up) adds any."""
    from app.motion_audio import TTS_HEADROOM_DB, arrange, decode, levels
    raws = []
    for i in range(2):
        raws.append(tmp_path / f"tts-{i}.wav")
        overshooting_take(raws[-1])
    assert (await levels(raws[0], tmp_path))["clipped_samples"] == 0  # the take itself has no flat tops
    plain = await decode(raws[0], tmp_path / "plain.wav", tmp_path)
    assert (await levels(plain, tmp_path))["clipped_samples"] > 100  # what decoding without headroom made of it
    clips = [await decode(raw, tmp_path / f"clip-{i}.wav", tmp_path, gain_db=TTS_HEADROOM_DB) for i, raw in enumerate(raws)]
    for clip in clips:
        assert (await levels(clip, tmp_path))["clipped_samples"] == 0
    joined = await arrange(clips, [0.0, 1.0], [1.0, 1.0], tmp_path / "joined.wav", tmp_path)
    placed = await arrange(clips, [0.4, 2.0], [1.0, 1.1], tmp_path / "placed.wav", tmp_path)
    for track in (joined, placed):
        measured = await levels(track, tmp_path)
        assert measured["clipped_samples"] == 0 and measured["peak_db"] < -1.0


def test_persian_caption_repair_uses_word_evidence_and_keeps_good_lines():
    wrong = 'اسکرول را متوقف کن. سه ثانیه آخر را ببر. هر ثانیه ارزشمند است.'
    fixed = 'سه ثانیهٔ آغازین را ببر.'
    texts = RoutedText(
        classify=classification('speech', 'fa', ('fa',)), plan=plan_with(FA_SCRIPT),
        revise=json.dumps({'lines': [{'text': 'نباید تغییر کند'}, {'text': fixed}, {'text': 'نباید تغییر کند'}]}),
    )
    sarovi = FakeSarovi(transcripts=[wrong, 'سه ثانیه آخر را ببر.',
        f"{FA_SCRIPT[0]['text']} {fixed} {FA_SCRIPT[2]['text']}"])
    with make_client(sarovi=sarovi, texts=texts) as client:
        data = finish(client, post(client, category='auto'))
        assert data['status'] == 'done', json.dumps(data['quality'])
        request = json.loads(next(user for kind, user in texts.calls if kind == 'revise'))
        assert any('اول→اخر' in item and 'Never replace' in item for item in request['instructions'])
        assert texts.count('revise') == 1
        caption = client.get(data['files']['subtitles']['fa']['srt']).text
        assert FA_SCRIPT[0]['text'] in caption and FA_SCRIPT[2]['text'] in caption
        assert fixed in caption and 'نباید' not in caption
        assert checks(data, 'voice')['caption_fidelity']['passed']


def test_three_small_persian_asr_errors_are_verified_before_revoicing():
    lines = ['این سبد تازه برای خانه است.',
             'این سبد زیبا برای دوستت است.',
             'این سبد سبز برای خانواده است.']
    narration = [{**line, 'text': text} for line, text in zip(FA_SCRIPT, lines)]
    texts = RoutedText(classify=classification('speech', 'fa', ('fa',)), plan=plan_with(narration))
    sarovi = FakeSarovi(seconds_per_word=0.4,
                        transcripts=[' '.join(lines).replace('سبد', 'ثبت'), *lines])
    with make_client(sarovi=sarovi, texts=texts) as client:
        data = finish(client, post(client, category='auto'))
        assert data['status'] == 'done', json.dumps(data['quality'])
        assert data['quality']['sections']['voice']['attempts'] == 1
        assert checks(data, 'voice')['caption_fidelity']['passed']
        assert sarovi.count('stt') == 4 and sarovi.count('tts') == 1
