"""Render a sanitised composition to an Instagram-ready MP4 and a PNG poster.

The pipeline for one job, all inside a per-job temp directory:

1. write the project: index.html plus the vendored GSAP, fonts and background image;
2. ``hyperframes lint`` as a gate (a failure is handed back to the director once);
3. ``hyperframes render`` in headless Chrome, which can reach only local files;
4. ffmpeg re-encode to H.264 / yuv420p / 30 fps / faststart under the size cap, then a
   poster frame.

Every external process runs in its own session so a timeout kills the whole tree
(node, ffmpeg and Chrome's helpers), and gets a minimal environment: no API keys.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shlex
import shutil
import signal
import struct
import zlib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Protocol

from .motion_config import MotionSettings
from .motion_geometry import PROMOTED_WARNINGS, QUALITY_PREFIX, with_probe
from .motion_models import FPS, FormatSpec
from .motion_sanitize import DOCUMENT_HEAD

log = logging.getLogger("art-proxy.motion")

ASSETS_DIR = Path(__file__).resolve().parent / "motion_assets"

# Seeds Math.random so a render never depends on which process or run produced it.
_DETERMINISM_PRELUDE = (
    "(function(){var s=1337;Math.random=function(){s|=0;s=s+0x6D2B79F5|0;"
    "var t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;"
    "return((t^t>>>14)>>>0)/4294967296};})();"
)
_HF_PROGRESS = re.compile(r"@hf-progress (\{[^\n\r}]*\})")


class RenderError(Exception):
    """A render step failed. The message is for the server log, never for a client."""


class RenderTimeout(RenderError):
    pass


@dataclass(frozen=True)
class RenderJob:
    job_id: str
    html: str
    spec: FormatSpec
    duration: int
    background_png: bytes
    workdir: Path
    out_dir: Path
    # A mastered soundtrack exactly `duration` seconds long (48 kHz WAV). None means silence.
    audio_path: Path | None = None
    footage_path: Path | None = None


@dataclass(frozen=True)
class RenderResult:
    video_path: Path
    poster_path: Path
    video_size: int


ProgressFn = Callable[[float], None]


class Renderer(Protocol):
    async def check(self, job: RenderJob) -> list[str]:
        """Lint the composition. Returns error messages (empty list = good to render)."""

    async def render(self, job: RenderJob, progress: ProgressFn) -> RenderResult: ...

    async def snapshot(self, job: RenderJob, times: list[float]) -> list[bytes]: ...


# --- project assembly ---------------------------------------------------------------


def solid_png(color: str, size: int = 8) -> bytes:
    """A tiny single-colour PNG, used when no background image was requested or it failed."""
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    row = b"\x00" + bytes((r, g, b)) * size
    raw = row * size

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def inject_runtime(html: str, spec: FormatSpec) -> str:
    """Insert charset, viewport, the shipped @font-face rules, the seeded RNG and GSAP."""
    fonts_css = (ASSETS_DIR / "fonts.css").read_text(encoding="utf-8")
    head = (
        '<meta charset="UTF-8">'
        # The local asset server is the sole permitted origin. In particular, pages
        # cannot fetch the API, other loopback ports, or remote endpoints.
        '<meta http-equiv="Content-Security-Policy" content="'
        "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self' data:; media-src 'self'; connect-src 'none'; frame-src 'none'; "
        "object-src 'none'; base-uri 'none'; form-action 'none'; worker-src 'none'\">"

        f'<meta name="viewport" content="width={spec.width}, height={spec.height}">'
        f'<style id="mv-fonts">{fonts_css}</style>'
        f"<script>{_DETERMINISM_PRELUDE}</script>"
        '<script src="gsap.min.js"></script>'
    )
    match = DOCUMENT_HEAD.match(html)
    if match is None:
        raise RenderError("composition has content before <head>")
    return html[: match.end()] + head + html[match.end():]


def write_project(job: RenderJob) -> Path:
    project = job.workdir / "project"
    if project.exists():
        shutil.rmtree(project)
    (project / "fonts").mkdir(parents=True)
    (project / "index.html").write_text(inject_runtime(job.html, job.spec), encoding="utf-8")
    shutil.copy2(ASSETS_DIR / "gsap.min.js", project / "gsap.min.js")
    for font in (ASSETS_DIR / "fonts").glob("*.woff2"):
        shutil.copy2(font, project / "fonts" / font.name)
    (project / "background.png").write_bytes(job.background_png)
    if job.footage_path is not None:
        shutil.copy2(job.footage_path, project / "footage.mp4")
    return project


# --- processes ----------------------------------------------------------------------


def _kill_tree(proc: asyncio.subprocess.Process) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


async def run_process(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: float,
    on_text: Callable[[str], None] | None = None,
    output_limit: int = 6000,
) -> tuple[int, str]:
    """Run a command in its own session, return (exit code, last output). Kills the tree on timeout."""
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(cwd),
        env=env,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        start_new_session=True,
    )
    tail = ""

    async def pump() -> None:
        nonlocal tail
        assert proc.stdout is not None
        while True:
            chunk = await proc.stdout.read(4096)
            if not chunk:
                return
            text = chunk.decode("utf-8", errors="replace")
            tail = (tail + text)[-output_limit:]
            if on_text:
                on_text(text)

    try:
        await asyncio.wait_for(asyncio.gather(pump(), proc.wait()), timeout)
    except asyncio.TimeoutError as exc:
        _kill_tree(proc)
        await proc.wait()
        raise RenderTimeout(f"{Path(cmd[0]).name} timed out after {timeout:.0f}s") from exc
    finally:
        # Chrome helpers can outlive node; the session kill reaps them. Also covers cancellation.
        _kill_tree(proc)
    return proc.returncode if proc.returncode is not None else -1, tail


def find_chrome(configured: str = "") -> str:
    if configured:
        return configured
    cache = Path.home() / ".cache" / "hyperframes" / "chrome"
    candidates = sorted(cache.glob("chrome-headless-shell/*/*/chrome-headless-shell"))
    if candidates:
        return str(candidates[-1])
    raise RenderError("no headless Chrome found; run `npx hyperframes browser ensure` or set MOTION_CHROME_PATH")


def subprocess_env(settings: MotionSettings, workdir: Path) -> dict[str, str]:
    """A minimal environment for render tools: nothing from the server's own secrets."""
    home = workdir / "home"
    home.mkdir(parents=True, exist_ok=True)
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": str(home),
        "TMPDIR": str(workdir),
        "LANG": "C.UTF-8",
        "CI": "1",
        "HYPERFRAMES_NO_TELEMETRY": "1",
        "HYPERFRAMES_SKIP_SKILLS": "1",
        "HYPERFRAMES_FONT_CACHE_DIR": str(workdir / "fontcache"),
        "XDG_CACHE_HOME": str(workdir / "cache"),
        "NPM_CONFIG_UPDATE_NOTIFIER": "false",
        "MOTION_REAL_CHROME": find_chrome(settings.chrome_path),
        "PRODUCER_HEADLESS_SHELL_PATH": str(ASSETS_DIR / "chrome-offline.sh"),
    }
    # npx needs its own cache (read-only HOME otherwise); keep the dev cache if one exists.
    for key in ("npm_config_cache", "NPM_CONFIG_CACHE", "HYPERFRAMES_BROWSER_PATH"):
        if key in os.environ:
            env[key] = os.environ[key]
    npm_cache = Path(os.path.expanduser("~/.npm"))
    if "npm_config_cache" not in env and "NPM_CONFIG_CACHE" not in env and npm_cache.is_dir():
        env["npm_config_cache"] = str(npm_cache)
    return env


async def probe_video(path: Path, env: dict[str, str]) -> dict:
    code, out = await _capture(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)], env)
    if code != 0:
        raise RenderError("ffprobe failed")
    return json.loads(out)


def has_faststart(path: Path) -> bool:
    """moov before mdat: the file starts playing before it has fully downloaded."""
    with path.open("rb") as handle:
        head = handle.read(1 << 20)
    moov, mdat = head.find(b"moov"), head.find(b"mdat")
    return moov != -1 and (mdat == -1 or moov < mdat)


async def _capture(cmd: list[str], env: dict[str, str]) -> tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd, env=env, stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, start_new_session=True,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), 60)
    except asyncio.TimeoutError as exc:
        _kill_tree(proc)
        raise RenderTimeout("ffprobe timed out") from exc
    return proc.returncode or 0, out.decode("utf-8", errors="replace")


# --- the real renderer ----------------------------------------------------------------


def _where(finding: dict) -> str:
    """The text, the other element, the time and the box of a layout finding, when given.

    A bare positional selector such as `#s3 > div > h1` gave the HTML writer too little to go
    on: the same overlap survived three repairs. Naming the words and the moment does not.
    """
    parts = []
    if finding.get("text"):
        parts.append(f'text "{str(finding["text"]).strip()[:60]}"')
    if finding.get("containerSelector"):
        parts.append(f"against {str(finding['containerSelector'])[:80]}")
    if isinstance(finding.get("time"), (int, float)):
        parts.append(f"at {finding['time']:.2f}s")
    rect = finding.get("rect")
    if isinstance(rect, dict) and all(isinstance(rect.get(k), (int, float)) for k in ("left", "top", "right", "bottom")):
        parts.append(f"box x {rect['left']:.0f}-{rect['right']:.0f}, y {rect['top']:.0f}-{rect['bottom']:.0f}")
    if finding.get("fixHint"):
        parts.append(f"hint: {str(finding['fixHint'])[:160]}")
    return f" ({'; '.join(parts)})" if parts else ""


class HyperframesRenderer:
    def __init__(self, settings: MotionSettings) -> None:
        self._settings = settings

    def _cmd(self, *args: str) -> list[str]:
        return [*shlex.split(self._settings.hyperframes_cmd), *args]

    async def check(self, job: RenderJob) -> list[str]:
        # Only the checked copy carries the layout probe; the rendered page never does.
        project = write_project(replace(job, html=with_probe(job.html, job.spec)))
        env = subprocess_env(self._settings, job.workdir)
        try:
            code, out = await run_process(
                self._cmd("lint", str(project), "--json"), cwd=project, env=env, timeout=120, output_limit=1_000_000
            )
        except RenderError as exc:
            raise RenderError("motion lint did not run") from exc
        start = out.find("{")
        try:
            report, _ = json.JSONDecoder().raw_decode(out, start) if start != -1 else ({}, 0)
        except json.JSONDecodeError as exc:
            raise RenderError("motion lint returned invalid JSON") from exc
        if not isinstance(report, dict) or not isinstance(report.get("findings"), list):
            raise RenderError("motion lint returned no report")
        if code != 0 and not any(isinstance(f, dict) and f.get("severity") == "error" for f in report["findings"]):
            raise RenderError("motion lint failed without diagnostics")
        problems = [
            f"{f.get('code', 'lint')}: {str(f.get('message', ''))[:240]}"
            for f in report.get("findings", [])
            if isinstance(f, dict) and f.get("severity") == "error"
        ]
        if problems:
            return problems
        code, out = await run_process(
            self._cmd("check", str(project), "--json", "--no-contrast"),
            cwd=project, env=env, timeout=120, output_limit=1_000_000,
        )
        try:
            runtime, _ = json.JSONDecoder().raw_decode(out, out.index("{"))
        except (ValueError, json.JSONDecodeError) as exc:
            raise RenderError("motion browser check returned no report") from exc
        if not isinstance(runtime, dict) or runtime.get("browserSkipped") is not False:
            raise RenderError("motion browser check did not run")
        for section in ("runtime", "layout"):
            part = runtime.get(section)
            if not isinstance(part, dict) or not isinstance(part.get("findings"), list):
                raise RenderError("motion browser check is incomplete")
            for finding in part["findings"]:
                if finding.get("severity") == "error":
                    problems.append(f"{finding.get('code')}: {finding.get('selector', '')} {str(finding.get('message', ''))[:240]}"
                                    + _where(finding))
                elif finding.get("severity") == "warning" and finding.get("code") in PROMOTED_WARNINGS:
                    problems.append(f"{QUALITY_PREFIX} {finding.get('code')}: {finding.get('selector', '')} "
                                    f"{str(finding.get('message', ''))[:240]}" + _where(finding))
        if code != 0 and not problems:
            raise RenderError("motion browser check failed")
        return problems

    async def snapshot(self, job: RenderJob, times: list[float]) -> list[bytes]:
        """Seek four frames before full rendering and return low-resolution JPEGs."""
        if len(times) != 4:
            raise RenderError("critique needs four timestamps")
        project = write_project(job)
        env = subprocess_env(self._settings, job.workdir)
        folder = job.workdir / "critique-snapshots"
        code, _ = await run_process(
            self._cmd("snapshot", str(project), "--at", ",".join(f"{at:.3f}" for at in times),
                      "--output", str(folder), "--no-end", "--describe", "false"),
            cwd=project, env=env, timeout=min(120, self._settings.render_timeout_s),
        )
        frames = sorted(folder.glob("frame-*.png"))
        if code != 0 or len(frames) != 4:
            raise RenderError("motion critique snapshots failed")
        jpeg: list[bytes] = []
        for index, frame in enumerate(frames):
            out = job.workdir / f"critique-{index}.jpg"
            code, _ = await run_process(
                ["ffmpeg", "-y", "-v", "error", "-i", str(frame), "-vf", "scale=360:-2",
                 "-q:v", "5", "-frames:v", "1", str(out)],
                cwd=job.workdir, env=env, timeout=30,
            )
            if code != 0 or not out.exists():
                raise RenderError("motion critique JPEG conversion failed")
            jpeg.append(out.read_bytes())
        return jpeg

    async def render(self, job: RenderJob, progress: ProgressFn) -> RenderResult:
        project = write_project(job)
        env = subprocess_env(self._settings, job.workdir)
        raw = job.workdir / "raw.mp4"

        def on_text(text: str) -> None:
            for match in _HF_PROGRESS.finditer(text):
                try:
                    pct = float(json.loads(match.group(1)).get("pct", 0))
                except (ValueError, TypeError):
                    continue
                progress(min(0.9, max(0.0, pct / 100.0) * 0.9))

        cmd = self._cmd(
            "render", str(project), "-o", str(raw), "--fps", str(FPS), "--quality", "looks",
            "--workers", str(self._settings.render_workers),
        )
        code, tail = await run_process(
            cmd, cwd=project, env=env, timeout=self._settings.render_timeout_s, on_text=on_text
        )
        if code != 0 or not raw.exists():
            log.warning("hyperframes render failed (exit %s): %s", code, tail[-800:])
            raise RenderError("hyperframes render failed")

        job.out_dir.mkdir(parents=True, exist_ok=True)
        video = job.out_dir / "video.mp4"
        poster = job.out_dir / "poster.png"
        await self._encode(raw, video, job, env)
        progress(0.96)
        await self._verify(video, job, env)
        await self._poster(video, poster, job, env)
        progress(1.0)
        return RenderResult(video_path=video, poster_path=poster, video_size=video.stat().st_size)

    async def _encode(self, raw: Path, out: Path, job: RenderJob, env: dict[str, str]) -> None:
        """H.264 High, yuv420p, 30 fps, faststart, AAC 48 kHz stereo (the soundtrack or silence),
        under the size cap."""
        cap = self._settings.max_video_bytes
        audio_kbps = 160 if job.audio_path else 64
        # Aim well under the cap: first a quality-based encode with a bitrate ceiling.
        ceiling_kbps = max(1500, min(8000, int(cap * 0.85 * 8 / job.duration / 1000) - audio_kbps - 32))
        attempts = [("crf", 20, ceiling_kbps), ("crf", 26, int(ceiling_kbps * 0.6))]
        audio_input = ["-i", str(job.audio_path)] if job.audio_path else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        for _, crf, kbps in attempts:
            code, tail = await run_process(
                [
                    "ffmpeg", "-y", "-v", "error", "-i", str(raw), *audio_input,
                    "-t", str(job.duration), "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-crf", str(crf),
                    "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS * 2),
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-c:a", "aac", "-b:a", f"{audio_kbps}k", "-ar", "48000", "-ac", "2", "-shortest",
                    "-movflags", "+faststart", str(out),
                ],
                cwd=job.workdir, env=env, timeout=180,
            )
            if code != 0 or not out.exists():
                log.warning("ffmpeg encode failed (exit %s): %s", code, tail[-500:])
                raise RenderError("video encode failed")
            if out.stat().st_size <= cap:
                return
        raise RenderError("video exceeds the size cap")

    async def _verify(self, video: Path, job: RenderJob, env: dict[str, str]) -> None:
        info = await probe_video(video, env)
        streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        if not streams:
            raise RenderError("output has no video stream")
        stream = streams[0]
        if (stream.get("codec_name"), stream.get("pix_fmt")) != ("h264", "yuv420p"):
            raise RenderError("output is not H.264 yuv420p")
        if (stream.get("width"), stream.get("height")) != (job.spec.width, job.spec.height):
            raise RenderError("output has the wrong dimensions")
        length = float(info.get("format", {}).get("duration") or 0)
        if abs(length - job.duration) > 1.0:
            raise RenderError("output has the wrong duration")
        if not any(s.get("codec_type") == "audio" and s.get("codec_name") == "aac" for s in info.get("streams", [])):
            raise RenderError("output has no AAC audio stream")

    async def inspect(self, result: RenderResult, job: RenderJob) -> list:
        """The final-file quality gate: what ffprobe (and ebur128) say about the delivered MP4."""
        from .motion_audio import loudness, tool_env
        from .motion_quality import LUFS_TOLERANCE, MAX_AV_DRIFT_S, TARGET_LUFS, Check

        info = await probe_video(result.video_path, tool_env(job.workdir))
        streams = info.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), {})
        audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
        num, _, den = str(video.get("avg_frame_rate", "0/1")).partition("/")
        fps = round(int(num) / int(den or 1), 3) if num.isdigit() and (den or "1").isdigit() and int(den or 1) else 0.0
        v_len = float(video.get("duration") or 0)
        a_len = float(audio.get("duration") or 0)
        size = result.video_path.stat().st_size
        checks = [
            Check("video_codec", (video.get("codec_name"), video.get("pix_fmt")) == ("h264", "yuv420p"),
                  f"{video.get('codec_name')}/{video.get('pix_fmt')}", "h264/yuv420p"),
            Check("audio_codec", (audio.get("codec_name"), int(audio.get("sample_rate") or 0), audio.get("channels")) == ("aac", 48000, 2),
                  f"{audio.get('codec_name')}/{audio.get('sample_rate')}/{audio.get('channels')}ch", "aac/48000/2ch"),
            Check("dimensions", (video.get("width"), video.get("height")) == (job.spec.width, job.spec.height),
                  f"{video.get('width')}x{video.get('height')}", f"{job.spec.width}x{job.spec.height}"),
            Check("fps", abs(fps - FPS) < 0.01, fps, f"{FPS}"),
            Check("faststart", has_faststart(result.video_path), has_faststart(result.video_path), "moov before mdat"),
            Check("size_mb", size < self._settings.max_video_bytes, round(size / 1e6, 2), f"< {self._settings.max_video_bytes / 1e6:.0f}"),
            Check("av_length_diff_s", abs(v_len - a_len) <= MAX_AV_DRIFT_S, round(abs(v_len - a_len), 3), f"<= {MAX_AV_DRIFT_S}"),
            Check("duration_s", abs(v_len - job.duration) <= MAX_AV_DRIFT_S, round(v_len, 3), f"{job.duration} ± {MAX_AV_DRIFT_S}"),
        ]
        if job.audio_path is not None:
            lufs = await loudness(result.video_path, job.workdir)
            checks.append(Check("loudness_lufs", abs(lufs - TARGET_LUFS) <= LUFS_TOLERANCE, lufs, f"{TARGET_LUFS} ± {LUFS_TOLERANCE}"))
        return checks

    async def _poster(self, video: Path, out: Path, job: RenderJob, env: dict[str, str]) -> None:
        at = max(0.5, job.duration * 0.4)
        code, tail = await run_process(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", str(out)],
            cwd=job.workdir, env=env, timeout=60,
        )
        if code != 0 or not out.exists():
            log.warning("ffmpeg poster failed (exit %s): %s", code, tail[-300:])
            raise RenderError("poster extraction failed")
