"""Real end-to-end run of the motion pipeline: Jarvis (Opus 5.5) -> Sarovi voice/song/Whisper ->
HyperFrames -> MP4 with a soundtrack and subtitles.

    python3 tools/motion_e2e.py --env /path/to/.env --out /tmp/motion-out --samples
    python3 tools/motion_e2e.py --env /path/to/.env --out /tmp/motion-out \
        reel.fa@10="prompt" '{"label": "x", "format": "post", "audio_mode": "speech", "prompt": "..."}'
    python3 tools/motion_e2e.py --env /path/to/.env --list-audio-models

A job is FORMAT[.LANG][@SECONDS]=PROMPT, or a JSON object with the POST /motion fields plus a
"label". --samples runs the four reference videos. The .env must hold Jarvis_API_KEY,
Jarvis_base_url and Sarovi_API_KEY (any capitalisation). Keys are read into this process only
and never printed. Needs Node 22+, ffmpeg and a HyperFrames Chrome
(`npx hyperframes browser ensure`). Costs real Jarvis and Sarovi credits: not part of the tests.

For every job the output folder gets the MP4, poster, ffprobe summary, the quality report,
frames at the start, middle and end, the SRT/VTT files and the transcript. With --samples-dir,
a copy of each MP4 small enough for the repository (about 3 MB) is written there as well.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

KEYS = {"jarvis_api_key", "jarvis_base_url", "sarovi_api_key", "sarovi_base_url"}

SAMPLES = [
    {
        "label": "1-reel-fa-speech-en-subs", "format": "reel", "lang": "fa", "duration": 10,
        "subtitles": "translation",
        "prompt": "یک ریلز آرام با صدای گوینده برای این جمله: «آرامش یعنی پیدا کردن خودت در میان شلوغی‌ها.» با تایپوگرافی گرم و سریف",
    },
    {
        "label": "2-story-en-song-fa-subs", "format": "story", "lang": "en", "duration": 10,
        "subtitles": "translation",
        "prompt": "A catchy jingle with music for Brew Lab coffee: fresh beans roasted every morning, 20% off your first bag",
    },
    {
        "label": "3-post-en-speech-both-subs", "format": "post", "lang": "en", "duration": 10,
        "subtitles": "both",
        "prompt": "Three quick tips for better sleep, read aloud by a calm voice: dim the lights, put the phone away, keep the room cool",
    },
    {
        "label": "4-square-en-ai-silent", "format": "square", "lang": "en", "duration": 6,
        "prompt": "A silent, minimal type-only loop: the single word FOCUS assembling from thin lines. No voice, no music.",
    },
]


def load_env(path: Path) -> None:
    for line in path.read_text().splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        if key.strip().lower() in KEYS:
            os.environ[key.strip().upper()] = value.strip().strip("\"'")


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def probe(path: Path) -> dict:
    info = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)]))
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    num, den = video["avg_frame_rate"].split("/")
    return {
        "size_mb": round(path.stat().st_size / 1e6, 2),
        "duration_s": round(float(info["format"]["duration"]), 3),
        "video": f'{video["codec_name"]} {video.get("profile")} {video["pix_fmt"]} {video["width"]}x{video["height"]} '
                 f'{round(int(num) / int(den), 3)} fps, {round(float(video.get("duration", 0)), 3)} s',
        "audio": f'{audio.get("codec_name")} {audio.get("sample_rate")} Hz {audio.get("channels")} ch, '
                 f'{round(float(audio.get("duration", 0)), 3)} s' if audio else "none",
        "faststart": faststart(path),
        "loudness_lufs": loudness(path) if audio else None,
    }


def loudness(path: Path) -> float | None:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    values = [line.split("I:")[1].split("LUFS")[0].strip() for line in out.splitlines() if " I: " in line and "LUFS" in line]
    return float(values[-1]) if values else None


def faststart(path: Path) -> bool:
    head = path.read_bytes()[:1 << 20]
    return 0 <= head.find(b"moov") < (head.find(b"mdat") if b"mdat" in head else 10**9)


def frames(video: Path, duration: float, out: Path, label: str) -> list[str]:
    names = []
    for name, at in (("start", min(1.2, duration * 0.2)), ("middle", duration / 2), ("end", max(0, duration - 0.7))):
        target = out / f"{label}-{name}.png"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", str(target)])
        names.append(target.name)
    return names


def contact_sheet(video: Path, duration: float, out: Path) -> None:
    """One frame every 0.5 s, tiled without changing the delivered MP4."""
    import math

    rows = math.ceil(math.ceil(duration * 2) / 8)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video),
         "-vf", f"fps=2,scale=180:-2,tile=8x{rows}:padding=4:margin=4:color=white",
         "-frames:v", "1", str(out)])


def _small_text_model(request) -> bool:
    """Whether a chat request asks for a small Haiku model rather than a full-size director."""
    try:
        model = str(json.loads(request.content or b"{}").get("model", ""))
    except (ValueError, AttributeError):
        return False
    return "haiku" in model.lower()


def sarovi_balance() -> int | None:
    """Read only the numeric credit balance; never print credentials or response bodies."""
    import httpx

    key = os.environ.get("SAROVI_API_KEY", "")
    if not key:
        return None
    base = os.environ.get("SAROVI_BASE_URL", "https://api.sarovi.ir/v1").rstrip("/")
    try:
        response = httpx.get(base + "/balance", headers={"Authorization": "Bearer " + key},
                             timeout=20, trust_env=False)
        return int(response.json()["balance_credits"]) if response.status_code == 200 else None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None


def sync_table(video: Path, composition: str, duration: float, srt_paths: dict[str, Path], out: Path, label: str) -> list[dict]:
    """A frame at every scene start (+0.1 s) and mid-scene, next to the subtitle cue showing then."""
    from app.motion_subtitles import composition_scenes, parse_srt

    tracks = {code: parse_srt(path.read_text(encoding="utf-8")) for code, path in srt_paths.items()}
    rows = []
    for index, (start, end) in enumerate(composition_scenes(composition, duration), 1):
        for name, at in (("start", start + 0.1), ("mid", (start + end) / 2)):
            frame = out / f"{label}-scene{index}-{name}.jpg"
            run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(frame)])
            row = {"scene": index, "window": [start, end], "at": round(at, 2), "frame": frame.name}
            for code, cues in tracks.items():
                row[code] = next((c.text for c in cues if c.start <= at < c.end), "")
            rows.append(row)
    return rows


def keep_compositions() -> None:
    """Save the composition each job renders next to its output (the API does not expose it)."""
    from app.motion_render import HyperframesRenderer

    original = HyperframesRenderer.render

    async def render(self, job, progress):
        job.out_dir.mkdir(parents=True, exist_ok=True)
        (job.out_dir / "composition.html").write_text(job.html, encoding="utf-8")
        return await original(self, job, progress)

    HyperframesRenderer.render = render


def keep_voice_diagnostics(root: Path) -> None:
    """Keep each creative sample's voice attempts outside the job's deleted scratch dir."""
    from app.motion_soundtrack import SoundtrackBuilder
    from app.motion_subtitles import caption_difference_details

    original = SoundtrackBuilder._speech

    async def speech(self, studio, plan, duration, work, attempt, job_id="", *, fresh=False):
        take, updated_plan = await original(self, studio, plan, duration, work, attempt, job_id, fresh=fresh)
        folder = root / "_voice-diagnostics" / (job_id or "unknown")
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"voice-attempt-{attempt}"
        shutil.copyfile(take.mixed, folder / f"{stem}.wav")
        (folder / f"{stem}.json").write_text(json.dumps({
            "script": take.script,
            "joined_transcript": take.joined_transcript,
            "delivered_transcript": take.transcript,
            "caption_lines": take.caption_lines,
            "word_differences": caption_difference_details(take.script, take.caption_lines,
                                                            updated_plan.audio.language),
            "checks": [check.as_dict() for check in take.checks],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return take, updated_plan

    SoundtrackBuilder._speech = speech


def small_copy(video: Path, target: Path, limit: int = 2_900_000) -> float:
    """Re-encode a copy for the repository when the original is over the limit."""
    if video.stat().st_size <= limit:
        shutil.copyfile(video, target)
    else:
        seconds = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)]))
        kbps = int(limit * 8 / seconds / 1000 * 0.9) - 128
        run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-c:v", "libx264", "-preset", "slow", "-b:v", f"{kbps}k",
             "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p", "-c:a", "copy",
             "-movflags", "+faststart", str(target)])
    return round(target.stat().st_size / 1e6, 2)


def parse_job(spec: str) -> dict:
    if spec.lstrip().startswith("{"):
        body = json.loads(spec)
        body.setdefault("label", body.get("format", "job"))
        return body
    head, _, prompt = spec.partition("=")
    fmt_lang, _, duration = head.partition("@")
    fmt, _, lang = fmt_lang.partition(".")
    body = {"label": f"{fmt}{'-' + lang if lang else ''}", "prompt": prompt, "format": fmt, "lang": lang or "en"}
    if duration:
        body["duration"] = int(duration)
    return body


def list_audio_models() -> None:
    import httpx

    pattern = ("music", "song", "sing", "lyria", "suno", "udio", "tts", "speech", "whisper", "stt", "voice", "audio")
    for name, base, key in (
        ("Jarvis", os.environ.get("JARVIS_BASE_URL", "https://api.jarvis.you/v1"), os.environ.get("JARVIS_API_KEY", "")),
        ("Sarovi", os.environ.get("SAROVI_BASE_URL", "https://api.sarovi.ir/v1"), os.environ.get("SAROVI_API_KEY", "")),
    ):
        response = httpx.get(f"{base.rstrip('/')}/models", headers={"Authorization": f"Bearer {key}"}, timeout=30, trust_env=False)
        items = response.json().get("data", []) if response.status_code == 200 else []
        audio = [m for m in items if any(p in json.dumps(m).lower() for p in pattern) and (
            m.get("capability") in {"audio", "transcription"} or str(m.get("id", "")).upper().startswith(("TTS_", "STT_")))]
        music = [m["id"] for m in audio if (m.get("studio_settings") or {}).get("music") or "music" in (m.get("capabilities") or [])]
        print(f"{name} GET /models: HTTP {response.status_code}, {len(items)} models; audio: {[m.get('id') for m in audio]}")
        print(f"{name} music/singing models: {music or 'none'}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=Path("/tmp/motion-e2e"))
    parser.add_argument("--style", default="auto")
    parser.add_argument("--samples", action="store_true", help="run the four reference videos")
    parser.add_argument("--only", default="", help="comma-separated sample labels (prefixes) to run")
    parser.add_argument("--samples-dir", type=Path, help="also copy small MP4s and SRTs here")
    parser.add_argument("--creative-samples", action="store_true", help="save exact MP4s and 0.5 s contact sheets")
    parser.add_argument("--list-audio-models", action="store_true")
    parser.add_argument("jobs", nargs="*")
    args = parser.parse_args()

    load_env(args.env)
    if args.list_audio_models:
        list_audio_models()
        return 0
    jobs = [dict(j) for j in SAMPLES] if args.samples else []
    if args.only:
        wanted = tuple(args.only.split(","))
        jobs = [j for j in jobs if j["label"].startswith(wanted)]
    jobs += [parse_job(spec) for spec in args.jobs]
    if not jobs:
        parser.error("no jobs: pass --samples or job specs")

    args.out.mkdir(parents=True, exist_ok=True)
    work = args.out / "_state"
    shutil.rmtree(work, ignore_errors=True)
    os.environ.update({
        "MOTION_DB_PATH": str(work / "motion.sqlite3"),
        "MOTION_DIR": str(work / "files"),
        "MOTION_WORK_DIR": str(work / "tmp"),
        "MOTION_RATE_PER_DAY": "50",
        "MOTION_GLOBAL_DAILY_CAP": "50",
        "SPEECH_RATE_PER_MINUTE": "30",
        "SPEECH_RATE_PER_DAY": "200",
        "SPEECH_GLOBAL_DAILY_CAP": "200",
        "ART_DB_PATH": str(work / "art.sqlite3"),
        "IMAGE_DB_PATH": str(work / "image.sqlite3"),
        "SPEECH_DB_PATH": str(work / "speech.sqlite3"),
        "CHAT_DB_PATH": str(work / "chat.sqlite3"),
        "DL_DB_PATH": str(work / "dl.sqlite3"),
        "DL_DOWNLOAD_DIR": str(work / "dl"),
    })

    from fastapi.testclient import TestClient

    from app.main import create_app

    keep_compositions()
    if args.creative_samples:
        keep_voice_diagnostics(args.out)
    # The pipeline's own decisions (repairs, timing fallbacks) are logged at INFO.
    logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("art-proxy.motion").setLevel(logging.INFO)
    # Stop this paid experiment at the first exhausted-credit response, including before
    # any automatic song-to-speech fallback can issue another provider request.
    import httpx
    from app.sarovi import UpstreamError

    exhausted = False
    exhausted_provider = ""
    original_send = httpx.AsyncClient.send

    async def guarded_send(client, request, **kwargs):
        nonlocal exhausted, exhausted_provider
        # A balance read is still safe after a 402 and is needed to settle the
        # current job's usage. Never let the director's text fallback spend the
        # Sarovi key when this experiment is configured for Jarvis text. The small Haiku
        # classifier and subtitle reviewer always ask Sarovi first and cost a few credits, so
        # they pass; a full-size Sarovi director (~200 credits a plan) does not.
        balance_read = request.method == "GET" and request.url.path.rstrip("/").endswith("/balance")
        if exhausted and not balance_read:
            raise UpstreamError("real run stopped: insufficient credits")
        if (args.creative_samples and "sarovi" in request.url.host
                and request.url.path.rstrip("/").endswith("/chat/completions")
                and not _small_text_model(request)):
            raise UpstreamError("Jarvis-only sample: Sarovi director fallback blocked")
        response = await original_send(client, request, **kwargs)
        if response.status_code == 402 and any(provider in request.url.host for provider in ("jarvis", "sarovi")):
            exhausted = True
            exhausted_provider = "Jarvis" if "jarvis" in request.url.host else "Sarovi"
            print(f"STOP: {exhausted_provider} HTTP 402", flush=True)
        return response

    httpx.AsyncClient.send = guarded_send
    summary = {}
    failures = 0
    with TestClient(create_app()) as client:
        for job in jobs:
            label = job.pop("label")
            body = {"style": args.style, "lang": "en", **job}
            opening_balance = sarovi_balance()
            started = time.time()
            response = client.post("/motion", json=body)
            if response.status_code != 202:
                print(f"{label}: POST failed {response.status_code} {response.text[:200]}")
                failures += 1
                continue
            job_id = response.json()["id"]
            last = ""
            while True:
                data = client.get(f"/motion/{job_id}").json()
                line = f'{data["status"]}/{data.get("stage", "")} {data["progress"]:.0%}'
                if line != last:
                    print(f"[{time.time() - started:6.1f}s] {label} {line}", flush=True)
                    last = line
                if exhausted or data["status"] in {"done", "failed", "expired"}:
                    break
                time.sleep(2)
            folder = args.out / label
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "status.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
            if exhausted:
                summary[label] = {"status": "stopped", "error": f"{exhausted_provider} HTTP 402"}
                failures += 1
                break
            if data["status"] != "done":
                print(f"{label}: FAILED error={data.get('error')} quality={json.dumps(data.get('quality'), ensure_ascii=False)[:1500]}")
                summary[label] = {"status": data["status"], "error": data.get("error"), "audio": data.get("audio"), "quality": data.get("quality")}
                failures += 1
                continue
            files = data["files"]
            video = folder / f"{label}.mp4"
            video.write_bytes(client.get(files["video"]).content)
            (folder / f"{label}-poster.png").write_bytes(client.get(files["poster"]).content)
            saved = []
            for code, kinds in (files.get("subtitles") or {}).items():
                for ext, url in kinds.items():
                    target = folder / f"{label}.{code}.{ext}"
                    target.write_text(client.get(url).text, encoding="utf-8")
                    saved.append(target.name)
            if files.get("transcript"):
                (folder / f"{label}.transcript.txt").write_text(client.get(files["transcript"]).text, encoding="utf-8")
                saved.append(f"{label}.transcript.txt")
            info = probe(video)
            info["frames"] = frames(video, info["duration_s"], folder, label)
            kept = work / "files" / job_id / "composition.html"
            if kept.exists():
                composition = kept.read_text(encoding="utf-8")
                (folder / f"{label}.composition.html").write_text(composition, encoding="utf-8")
                srts = {code: folder / f"{label}.{code}.srt" for code in (files.get("subtitles") or {})}
                info["scene_sync"] = sync_table(video, composition, info["duration_s"], srts, folder, label)
                (folder / "sync.json").write_text(json.dumps(info["scene_sync"], ensure_ascii=False, indent=2))
            info["files"] = saved
            info["title"] = data["title"]
            info["category"] = data["category"]
            info["audio"] = data["audio"]
            info["quality_passed"] = data["quality"]["passed"]
            info["seconds_to_generate"] = round(time.time() - started)
            closing_balance = sarovi_balance()
            info["sarovi_credits"] = (opening_balance - closing_balance
                                      if opening_balance is not None and closing_balance is not None else None)
            info["render_timeout_s"] = float(os.environ.get("MOTION_RENDER_TIMEOUT_S", "180"))
            (folder / "quality.json").write_text(json.dumps(data["quality"], ensure_ascii=False, indent=2))
            (folder / "ffprobe.json").write_text(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(video)]))
            if args.samples_dir:
                args.samples_dir.mkdir(parents=True, exist_ok=True)
                if args.creative_samples:
                    shutil.copyfile(video, args.samples_dir / f"{label}.mp4")
                    contact_sheet(video, info["duration_s"], args.samples_dir / f"{label}-contact.png")
                    info["contact_sheet"] = str(args.samples_dir / f"{label}-contact.png")
                    info["sample_mb"] = round(video.stat().st_size / 1e6, 2)
                else:
                    info["sample_mb"] = small_copy(video, args.samples_dir / f"{label}.mp4")
                for name in saved:
                    if name.endswith(".srt") or name.endswith(".transcript.txt"):
                        shutil.copyfile(folder / name, args.samples_dir / name)
                (args.samples_dir / f"{label}.quality.json").write_text(json.dumps(data["quality"], ensure_ascii=False, indent=2))
            summary[label] = info
            print(f"{label}: {json.dumps(info, ensure_ascii=False)}", flush=True)
    httpx.AsyncClient.send = original_send
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
