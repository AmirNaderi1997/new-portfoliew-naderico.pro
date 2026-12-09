"""Soundtrack production for motion videos: voice, song, measurement and mastering.

Voices and transcripts use JarvisSpeechClient;
songs come from a Studio music model found at runtime in a /models catalogue. When no
music model exists, a sung TTS take is laid over a simple instrumental bed made with ffmpeg.

ffmpeg does everything local: measuring length, silences, clipping and loudness, and mastering
the final track (two-pass loudnorm to -14 LUFS, 48 kHz stereo, fade out, exact video length).
Every process gets the same minimal, secret-free environment as the renderer.
"""
from __future__ import annotations

import array
import asyncio
import base64
import json
import logging
import math
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable

import httpx

from .motion_render import RenderError, run_process
from .motion_subtitles import speech_span
from .upstream import UpstreamError
from .motion_credits import check_budget
from .studio_music import StudioMusicClient
from .speech import JarvisSpeechClient, SynthesizeRequest, TranscribeRequest, UpstreamHTTPError

log = logging.getLogger("art-proxy.motion")

SAMPLE_RATE = 48000
FADE_OUT_S = 0.8
SONG_FADE_OUT_S = 1.5
MUSIC_BED_GAIN_DB = -16.0
# Studio music models we know how to prompt, best first. Anything else the catalogue marks as
# music is used only when none of these is available.
PREFERRED_MUSIC_MODELS = ("google/lyria-3-clip-preview", "google/lyria-3-pro-preview")
# A voice-over is read in one TTS call to avoid repeated provider calls with a long pause
# asked for at every line break. Real takes leave 0.8-1.3 s there and 0.2-0.4 s inside a
# one-sentence line, so a line break is a pause of at least LINE_PAUSE_MIN_S that is also
# LINE_PAUSE_MARGIN_S longer than every other pause in the speech.
LINE_PAUSE_S = 1.5
LINE_PAUSE_MIN_S = 0.6
LINE_PAUSE_MARGIN_S = 0.15
# A split segment's share of the speech may differ this much from its share of the characters.
SPLIT_SHARE_RANGE = (0.4, 2.5)
SPLIT_SHARE_SLACK = 0.1

# Called before every TTS, STT or music request so they count against the speech limits.
QuotaHook = Callable[[str], Awaitable[None]]


class AudioError(Exception):
    """A soundtrack step failed. The message is for the server log only."""


# --- ffmpeg -----------------------------------------------------------------------------


def tool_env(workdir: Path) -> dict[str, str]:
    home = workdir / "home"
    home.mkdir(parents=True, exist_ok=True)
    return {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "HOME": str(home), "LANG": "C.UTF-8"}


async def ffmpeg(args: list[str], workdir: Path, *, timeout: float = 120) -> str:
    """Run ffmpeg (or ffprobe when args[0] says so) and return its combined output."""
    cmd = args if args[0] in {"ffmpeg", "ffprobe"} else ["ffmpeg", "-hide_banner", "-nostats", *args]
    try:
        code, out = await run_process(cmd, cwd=workdir, env=tool_env(workdir), timeout=timeout, output_limit=2_000_000)
    except RenderError as exc:
        raise AudioError(f"{cmd[0]} did not finish") from exc
    if code != 0:
        log.warning("%s failed (exit %s): %s", cmd[0], code, out[-400:])
        raise AudioError(f"{cmd[0]} failed")
    return out


async def media_duration(path: Path, workdir: Path) -> float:
    out = await ffmpeg(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], workdir)
    try:
        return round(float(out.strip().splitlines()[-1]), 3)
    except (ValueError, IndexError) as exc:
        raise AudioError("could not measure the audio") from exc


async def decode(src: Path, dst: Path, workdir: Path, *, rate: int = SAMPLE_RATE, channels: int = 1,
                 gain_db: float = 0.0) -> Path:
    """16-bit PCM at `rate`. With a gain, the level change and the resampling happen in float
    before the one conversion back to 16 bits."""
    gain = ["-af", f"aformat=sample_fmts=flt,volume={gain_db:g}dB,aresample={rate}"] if gain_db else []
    await ffmpeg(["-y", "-v", "error", "-i", str(src), *gain, "-ac", str(channels), "-ar", str(rate),
                  "-c:a", "pcm_s16le", str(dst)], workdir)
    return dst


_SILENCE_START = re.compile(r"silence_start:\s*(-?[\d.]+)")
_SILENCE_END = re.compile(r"silence_end:\s*(-?[\d.]+)")


async def silences(path: Path, workdir: Path, *, noise_db: int = -35, min_s: float = 0.15) -> list[tuple[float, float]]:
    """Silent stretches as (start, end) seconds."""
    out = await ffmpeg(["-i", str(path), "-af", f"silencedetect=n={noise_db}dB:d={min_s}", "-f", "null", "-"], workdir)
    length = await media_duration(path, workdir)
    spans: list[tuple[float, float]] = []
    start: float | None = None
    for line in out.splitlines():
        if (m := _SILENCE_START.search(line)) is not None:
            start = max(0.0, float(m.group(1)))
        elif (m := _SILENCE_END.search(line)) is not None and start is not None:
            spans.append((round(start, 3), round(float(m.group(1)), 3)))
            start = None
    if start is not None:
        spans.append((round(start, 3), length))
    return spans


CLIP_LEVEL = 32766  # |sample| at (or a hair under) 16-bit full scale
CLIP_RUN = 3  # consecutive full-scale samples: a flat top, not a peak that just touches the ceiling
CLIP_MIN_SAMPLES = 3
# A TTS take arrives normalised to about 0 dBFS. Resampled to 48 kHz it overshoots between the
# original samples, and back in 16 bits those overs became flat tops that were never in the
# take. Every take is turned down this much first; the master's loudnorm sets the final level.
TTS_HEADROOM_DB = -3.0
# Flat tops in the TTS take itself are a warning; above this share of its samples they are
# audible, and the take is voiced again once.
AUDIBLE_CLIP_RATIO = 0.0005


def clipped_samples(samples: array.array) -> int:
    """Samples inside flat-top runs. A TTS take normalised to 0 dBFS touches full scale on single
    samples; only a run of CLIP_RUN or more is a waveform that was cut off."""
    clipped = run = 0
    for value in samples:
        if value >= CLIP_LEVEL or value <= -CLIP_LEVEL:
            run += 1
            continue
        if run >= CLIP_RUN:
            clipped += run
        run = 0
    return clipped + (run if run >= CLIP_RUN else 0)


async def levels(path: Path, workdir: Path) -> dict[str, float]:
    """Peak level, and how many samples sit in flat tops at full scale (clipping)."""
    raw = path.with_name(path.stem + "-levels.s16")
    await ffmpeg(["-y", "-v", "error", "-i", str(path), "-ac", "1", "-f", "s16le", "-c:a", "pcm_s16le", str(raw)], workdir)
    samples = array.array("h", raw.read_bytes())
    if sys.byteorder == "big":
        samples.byteswap()
    peak = max((abs(v) for v in samples), default=0)
    peak_db = 20 * math.log10(peak / 32768) if peak else -99.0
    return {"peak_db": round(peak_db, 2), "clipped_samples": clipped_samples(samples), "samples": len(samples)}


def is_clipped(measured: dict[str, float]) -> bool:
    return measured["clipped_samples"] >= CLIP_MIN_SAMPLES


async def loudness(path: Path, workdir: Path) -> float:
    """Integrated loudness in LUFS (EBU R128)."""
    out = await ffmpeg(["-i", str(path), "-af", "ebur128", "-f", "null", "-"], workdir)
    found = re.findall(r"I:\s*(-?[\d.]+) LUFS", out)
    if not found:
        raise AudioError("could not measure loudness")
    return float(found[-1])


def bed_expression(bpm: int = 96) -> str:
    """A soft I-V-vi-IV chord pad with a kick on every beat and a light off-beat hat."""
    beat = 60.0 / bpm
    bar = beat * 4
    chords = ((130.81, 164.81, 196.00), (98.00, 123.47, 146.83), (110.00, 130.81, 164.81), (87.31, 110.00, 130.81))

    def pick(i: int) -> str:
        a, b, c, d = (ch[i] for ch in chords)
        return f"if(eq(mod(floor(t/{bar:.4f}),4),0),{a},if(eq(mod(floor(t/{bar:.4f}),4),1),{b},if(eq(mod(floor(t/{bar:.4f}),4),2),{c},{d})))"

    swell = f"(1-exp(-mod(t,{bar:.4f})*3))"
    pad = "+".join(f"sin(2*PI*({pick(i)})*t)" for i in range(3))
    kick = f"0.55*sin(2*PI*(45+70*exp(-mod(t,{beat:.4f})*28))*mod(t,{beat:.4f}))*exp(-mod(t,{beat:.4f})*14)"
    hat = f"0.05*(2*random(0)-1)*exp(-mod(t+{beat / 2:.4f},{beat:.4f})*55)"
    return f"0.11*{swell}*({pad})+{kick}+{hat}"


async def instrumental_bed(out: Path, duration: float, workdir: Path, *, bpm: int = 96) -> Path:
    expr = bed_expression(bpm)
    await ffmpeg([
        "-y", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s={SAMPLE_RATE}:d={duration:.3f}",
        "-af", "lowpass=f=3200,aecho=0.6:0.5:60:0.25", "-ac", "1", "-c:a", "pcm_s16le", str(out),
    ], workdir)
    return out


async def arrange(clips: list[Path], starts: list[float], tempos: list[float], out: Path, workdir: Path) -> Path:
    """Place each clip at its own start time (optionally sped up), silence in between."""
    inputs, parts = [], []
    for i, (clip, at, tempo) in enumerate(zip(clips, starts, tempos)):
        inputs += ["-i", str(clip)]
        # atempo keeps the input's timestamps; renumber them before delaying.
        speed = f"atempo={tempo:.4f},asetpts=N/SR/TB," if tempo != 1.0 else ""
        parts.append(f"[{i}:a]aresample={SAMPLE_RATE},{speed}adelay={int(round(at * 1000))}:all=1[p{i}]")
    graph = ";".join(parts) + ";" + "".join(f"[p{i}]" for i in range(len(clips))) + \
        f"amix=inputs={len(clips)}:normalize=0:duration=longest"
    await ffmpeg(["-y", "-v", "error", *inputs, "-filter_complex", graph, "-ac", "1", "-ar", str(SAMPLE_RATE),
                  "-c:a", "pcm_s16le", str(out)], workdir)
    return out


def _letters(text: str) -> int:
    return max(1, sum(1 for ch in text if ch.isalnum()))


def line_cuts(pauses: list[tuple[float, float]], length: float, texts: list[str]) -> list[float] | None:
    """Where to cut a one-call script take into its lines: the middle of each line-break pause.

    None when the take does not split cleanly: the number of pauses of at least
    LINE_PAUSE_MIN_S between the first and last sound is not one less than the number of
    lines, those pauses do not stand clear of the others by LINE_PAUSE_MARGIN_S, or a
    segment's share of the speech is far from its line's share of the letters (a missed break
    matched by a long pause inside another line).
    """
    start, end = speech_span(pauses, length)
    inner = [(a, b) for a, b in pauses if a > start and b < end]
    breaks = [(a, b) for a, b in inner if b - a >= LINE_PAUSE_MIN_S]
    if len(breaks) != len(texts) - 1:
        return None
    others = [b - a for a, b in inner if b - a < LINE_PAUSE_MIN_S]
    if breaks and others and min(b - a for a, b in breaks) < max(others) + LINE_PAUSE_MARGIN_S:
        return None
    cuts = [round((a + b) / 2, 3) for a, b in breaks]
    bounds = [start, *cuts, end]
    voiced = []
    for lo, hi in zip(bounds, bounds[1:]):
        quiet = sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in inner)
        voiced.append(max(0.0, hi - lo - quiet))
    letters = [_letters(t) for t in texts]
    low, high = SPLIT_SHARE_RANGE
    for seconds, count in zip(voiced, letters):
        share, expected = seconds / max(sum(voiced), 1e-6), count / sum(letters)
        if not low <= share / expected <= high and abs(share - expected) > SPLIT_SHARE_SLACK:
            return None
    return cuts


async def split_take(take: Path, texts: list[str], workdir: Path) -> list[Path] | None:
    """Cut a one-call script take into one clip per line, or None if it does not split cleanly."""
    length = await media_duration(take, workdir)
    cuts = line_cuts(await silences(take, workdir), length, texts)
    if cuts is None:
        return None
    clips = []
    for i, (lo, hi) in enumerate(zip([0.0, *cuts], [*cuts, length])):
        clip = take.with_name(f"{take.stem}-l{i + 1}.wav")
        await ffmpeg(["-y", "-v", "error", "-i", str(take), "-af", f"atrim={lo:.3f}:{hi:.3f},asetpts=PTS-STARTPTS",
                      "-c:a", "pcm_s16le", str(clip)], workdir)
        clips.append(clip)
    return clips


@dataclass(frozen=True)
class Placement:
    """Where and how fast the take sits in the video."""

    offset_s: float = 0.3
    tempo: float = 1.0
    fade_s: float = FADE_OUT_S


async def master(take: Path, out: Path, *, duration: float, placement: Placement, workdir: Path,
                 bed: Path | None = None, target_lufs: float = -14.0) -> Path:
    """Place, (optionally) speed up and mix the take, then normalise it to the target loudness.

    The output is 48 kHz stereo PCM exactly `duration` seconds long, faded out at the end, so
    the muxed video and audio end on the same frame.
    """
    delay_ms = int(round(placement.offset_s * 1000))
    chain = []
    if placement.tempo != 1.0:
        # atempo keeps the input's timestamps; renumber them or atrim cuts at the wrong time.
        chain += [f"atempo={placement.tempo:.4f}", "asetpts=N/SR/TB"]
    chain += [f"adelay={delay_ms}:all=1", "apad", f"atrim=0:{duration:.3f}"]
    inputs = ["-i", str(take)]
    if bed is not None:
        inputs += ["-i", str(bed)]
        graph = (f"[0:a]{','.join(chain)}[v];[1:a]volume={MUSIC_BED_GAIN_DB}dB,apad,atrim=0:{duration:.3f}[b];"
                 f"[v][b]amix=inputs=2:normalize=0:duration=first")
    else:
        graph = f"[0:a]{','.join(chain)}"
    fade_start = max(0.0, duration - placement.fade_s)
    graph += (f",afade=t=out:st={fade_start:.3f}:d={placement.fade_s:.3f}"
              ",acompressor=threshold=-18dB:ratio=4:attack=1:release=80")
    # Pass 1 measures, pass 2 applies a single linear gain so dynamics are kept.
    measured_out = await ffmpeg(["-y", *inputs, "-filter_complex", graph + f",loudnorm=I={target_lufs}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], workdir)
    start = measured_out.rfind("{")
    try:
        stats = json.loads(measured_out[start: measured_out.index("}", start) + 1])
        args = (f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:measured_LRA={stats['input_lra']}:"
                f"measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}:linear=true")
    except (ValueError, KeyError) as exc:
        raise AudioError("loudness measurement failed") from exc
    if any(str(stats.get(k, "")).strip() in {"-inf", "inf", "nan"} for k in ("input_i", "input_tp")):
        raise AudioError("the take is silent")
    await ffmpeg([
        "-y", "-v", "error", *inputs, "-filter_complex",
        graph + f",loudnorm=I={target_lufs}:TP=-1.5:LRA=11:{args},aresample={SAMPLE_RATE},asetpts=N/SR/TB,"
        f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}",
        "-ac", "2", "-ar", str(SAMPLE_RATE), "-t", f"{duration:.3f}", "-c:a", "pcm_s16le", str(out),
    ], workdir)
    return out


# --- music model discovery ----------------------------------------------------------------


class MusicCatalog:
    """Find a real music model in a gateway's /models catalogue (cached for a few hours)."""

    TTL_S = 6 * 3600

    def __init__(self, *, api_key: str, base_url: str, configured: str = "auto",
                 transport: httpx.AsyncBaseTransport | None = None, clock=time.time) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._configured = configured.strip() or "auto"
        self._transport = transport
        self._clock = clock
        self._cached: tuple[float, str | None] | None = None

    async def model(self) -> str | None:
        if self._configured == "none" or not self._api_key:
            return None
        if self._cached and self._clock() - self._cached[0] < self.TTL_S:
            return self._cached[1]
        found = await self._discover()
        self._cached = (self._clock(), found)
        return found

    async def _discover(self) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=30, transport=self._transport, trust_env=False) as client:
                response = await client.get(f"{self._base_url}/models", headers={"Authorization": f"Bearer {self._api_key}"})
            items = response.json().get("data", []) if response.status_code == 200 else []
        except (httpx.HTTPError, ValueError, AttributeError):
            log.info("music model catalogue unavailable")
            return None
        music = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict) or item.get("available") is False:
                continue
            settings = item.get("studio_settings") if isinstance(item.get("studio_settings"), dict) else {}
            is_music = settings.get("music") is True or "music" in (item.get("capabilities") or []) or item.get("audio_category") == "music"
            if is_music and "/v1/studio/audio" in (item.get("supported_endpoints") or []):
                music.append(str(item.get("id")))
        if self._configured != "auto":
            return self._configured if self._configured in music else None
        for preferred in PREFERRED_MUSIC_MODELS:
            if preferred in music:
                return preferred
        return music[0] if music else None


# --- the studio ---------------------------------------------------------------------------


_SUFFIX = {"audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3"}


async def _no_quota(kind: str) -> None:
    return None


# Waits before retrying a rate-limited (429) or failed (5xx) audio call, unless it sends Retry-After.
RETRY_DELAYS_S = (3.0, 8.0, 15.0)
MAX_RETRY_AFTER_S = 30.0


class AudioStudio:
    """Voice, song and transcription calls, each counted by the quota hook first."""

    def __init__(self, speech: JarvisSpeechClient, music: MusicCatalog | None, quota: QuotaHook | None = None,
                 *, retry_delays: tuple[float, ...] | None = None,
                 music_client: StudioMusicClient | None = None) -> None:
        self._speech = speech
        self._music_client = music_client
        self._music = music
        self._quota = quota or _no_quota
        self._retry_delays = retry_delays
        # Voiced lines of this job, so a revised script only pays for the lines that changed.
        self._lines: dict[tuple[str, ...], Path] = {}
        # Each clip's TTS take, and that take's levels as the provider sent it (its own rate,
        # before any processing of ours), so clipping in the source is told apart from ours.
        self._take_of: dict[Path, Path] = {}
        self._source_levels: dict[Path, dict[str, float]] = {}

    def with_quota(self, quota: QuotaHook) -> "AudioStudio":
        """The same studio for one job (with its own line cache), counting the job's calls
        against the caller's speech limits."""
        return AudioStudio(self._speech, self._music, quota, retry_delays=self._retry_delays,
                           music_client=self._music_client)

    async def _upstream(self, call: Callable[[], Awaitable[dict[str, str]]]) -> dict[str, str]:
        """One audio call. Per-line voice-overs send several requests in a row, which can hit
        the provider's start rate limit, and music models sometimes fail with INVALID_OUTPUT: both are
        retried with a backoff. Other errors (credits, bad request) are raised at once."""
        delays = RETRY_DELAYS_S if self._retry_delays is None else self._retry_delays
        for delay in (*delays, None):
            await check_budget("audio")
            try:
                return await call()
            except UpstreamHTTPError as exc:
                if not exc.transient or delay is None:
                    raise
                wait = min(MAX_RETRY_AFTER_S, exc.retry_after) if exc.retry_after is not None else delay
                log.info("motion audio upstream HTTP %s (%s); retrying in %.0f s", exc.status, exc.code, wait)
                await asyncio.sleep(wait)
        raise AssertionError("unreachable")

    async def music_model(self) -> str | None:
        return await self._music.model() if self._music else None

    async def _save(self, result: dict[str, str], stem: Path, workdir: Path) -> Path:
        raw = stem.with_suffix(_SUFFIX.get(result["mediaType"], ".bin"))
        raw.write_bytes(base64.b64decode(result["audioBase64"]))
        take = await decode(raw, stem.with_name(stem.name + "-take.wav"), workdir, gain_db=TTS_HEADROOM_DB)
        self._source_levels[take] = await levels(raw, workdir)
        self._take_of[take] = take
        return take

    def source_clipping(self, clips: list[Path]) -> tuple[int, int]:
        """Flat-top samples, and all samples, in the TTS takes these clips were cut from (each
        take counted once)."""
        measured = [self._source_levels[take] for take in {self._take_of[c] for c in clips if c in self._take_of}]
        return int(sum(m["clipped_samples"] for m in measured)), int(sum(m["samples"] for m in measured))

    async def speak(self, text: str, *, voice: str, language: str, tone: str, stem: Path, workdir: Path) -> Path:
        return (await self.speak_lines([text], voice=voice, language=language, tone=tone, stem=stem, workdir=workdir))[0]

    async def speak_lines(self, lines: list[str], *, voice: str, language: str, tone: str, stem: Path,
                          workdir: Path, reuse: bool = True) -> list[Path]:
        """One clip per script line, so every line can start on its own scene.

        Lines already voiced in this job (same text, voice and tone) are reused unless `reuse`
        is off (a new take of the same script). Two or more new lines are read in one TTS call
        and cut at the long pauses between them; if the pauses do not match the lines, each
        line gets its own call. The take is one voice-over to the speech limits: it is counted
        once, however many calls it needs."""
        spoken = "natural Iranian Persian" if language == "fa" else "natural English"
        delivery = (f"Read the exact text in {spoken} as {{what}} of a voice-over for a short social video. "
                    f"Tone: {tone}. Clear, well-paced delivery with short natural pauses between sentences; ")
        line_instructions = delivery.format(what="one line") + (
            "no long pauses, no added words, read numbers exactly as written.")
        script_instructions = delivery.format(what="the lines") + (
            f"each new line starts a new scene, so pause for about {LINE_PAUSE_S:g} seconds at every line break "
            "and never pause that long inside a line. No added words, read numbers exactly as written.")
        keys = [(self._speech.tts_model, voice, language, tone, text) for text in lines]
        clips: list[Path | None] = [self._lines.get(key) if reuse else None for key in keys]
        missing = [i for i, clip in enumerate(clips) if clip is None]
        if not missing:
            return clips  # type: ignore[return-value]
        await self._quota("tts")
        if len(missing) > 1:
            texts = [lines[i] for i in missing]
            result = await self._upstream(lambda: self._speech.synthesize(
                SynthesizeRequest(text="\n\n".join(texts), voice=voice), instructions=script_instructions))
            take = await self._save(result, stem.with_name(f"{stem.name}-script"), workdir)
            split = await split_take(take, texts, workdir)
            if split is None:
                log.info("motion voice: the one-call take did not split into %d lines; voicing line by line", len(texts))
            else:
                for i, clip in zip(missing, split):
                    clips[i] = clip
                    self._take_of[clip] = take
        for i in missing:
            if clips[i] is None:
                result = await self._upstream(lambda text=lines[i]: self._speech.synthesize(
                    SynthesizeRequest(text=text, voice=voice), instructions=line_instructions))
                clips[i] = await self._save(result, stem.with_name(f"{stem.name}-l{i + 1}"), workdir)
            self._lines[keys[i]] = clips[i]
        return clips  # type: ignore[return-value]

    async def sing_with_model(self, lyrics: str, *, model: str, language: str, gender: str, tone: str,
                              seconds: float, stem: Path, workdir: Path) -> Path:
        sung = "Persian (Farsi)" if language == "fa" else "English"
        prompt = (
            f"A short {tone} jingle for an Instagram ad, catchy and modern, with a clear {gender} lead vocal "
            f"singing in {sung}. The vocals start within the first second and sing every lyric line below, in "
            f"order and exactly as written, finishing by second {seconds:.0f}; after that only a short "
            "instrumental tail. No other words, no spoken parts.\n"
            f"Lyrics:\n{lyrics}"
        )
        await self._quota("music")
        if self._music_client is None:
            raise AudioError("music provider is not configured")
        result = await self._upstream(lambda: self._music_client.compose(prompt, model=model))
        return await self._save(result, stem, workdir)

    async def sing_with_voice(self, lyrics: str, *, voice: str, language: str, tone: str, bpm: int,
                              stem: Path, workdir: Path) -> Path:
        sung = "Persian" if language == "fa" else "English"
        instructions = (
            f"Sing the exact {sung} lyrics as a short, catchy {tone} jingle melody at about {bpm} beats per "
            "minute: a steady rhythm, held vowels at line ends, light and musical, not spoken. Sing every "
            "word exactly once, in order."
        )
        await self._quota("tts")
        result = await self._upstream(lambda: self._speech.synthesize(SynthesizeRequest(text=lyrics, voice=voice),
                                                                      instructions=instructions))
        return await self._save(result, stem, workdir)

    async def transcribe(self, path: Path, *, language: str, workdir: Path) -> str:
        """Jarvis transcription on a 16 kHz mono copy of the track."""
        small = await decode(path, path.with_name(path.stem + "-16k.wav"), workdir, rate=16000)
        await self._quota("stt")
        request = TranscribeRequest(
            audioBase64=base64.b64encode(small.read_bytes()).decode(), mediaType="audio/wav", language=language,
        )
        result = await self._upstream(lambda: self._speech.transcribe(request))
        return result["text"].strip()


__all__ = [
    "AudioError", "AudioStudio", "MusicCatalog", "Placement", "UpstreamError", "decode", "instrumental_bed",
    "levels", "loudness", "master", "media_duration", "silences",
]
