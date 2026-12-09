"""Motion video jobs: SQLite job store, background worker and the /motion router.

POST /motion queues a job and returns 202 immediately. One background task per job asks the
director (Opus 5.5 on Jarvis) for a composition, optionally paints a background image, then
renders it with HyperFrames. Rendering is gated by a semaphore (MOTION_MAX_CONCURRENT, one by
default). Clients poll GET /motion/{id}; finished files live for MOTION_FILE_TTL_S (24 h).

This mirrors the Media Downloader (its own SQLite file, a bounded worker, TTL cleanup). The raw
client IP is never stored, only a salted hash. Errors returned to clients stay generic.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import sqlite3
import tempfile
import threading
import time
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Awaitable, Callable, Optional

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .downloader.db import DAY_SECONDS, GLOBAL_SUBJECT, UsageExceeded, hash_ip
from .jarvis import ImageClient
from .motion_audio import AudioError
from .motion_audio_plan import AudioChoice, ResolvedAudio, apply_prompt_audio_intent, voice_matches
from .motion_config import MotionSettings
from .motion_compose import compose_storyboard
from .motion_footage import FootageClient, FootageTrace, footage_trace, join_shots
from .motion_geometry import is_quality_problem
from .motion_creative import creative_problems
from .motion_transitions import inject_transitions
from .motion_credits import (
    BalanceReader, CreditBudget, CreditLimitReached, reset_budget, provider_balance_reader, use_budget,
)
from .motion_director import DirectorError, MotionDirector
from .motion_models import FORMATS, FormatSpec, MotionPlan, MotionRequest, resolve_duration
from .motion_quality import Check, QualityError, QualityReport
from .motion_render import RenderError, RenderJob, Renderer, RenderTimeout, solid_png
from .motion_sanitize import UnsafeComposition, persian_split_problems, sanitize_composition
from .motion_soundtrack import Soundtrack, SoundtrackBuilder, SpeechLimitReached
from .motion_subtitles import CAPTION_FONT_PX, Cue, caption_layer, inject_captions, reserve_caption_space
from .motion_style import fingerprint_json
from .upstream import UpstreamError
from .speech import NoSpeechError

log = logging.getLogger("art-proxy.motion")
# Uvicorn configures only its own loggers, so without a handler of its own this logger's INFO
# lines (stages, scripts, which model answered, gate results, credits) never reach the
# container log; only warnings did, through Python's last-resort handler.
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s %(message)s"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)


async def _log_spend(job_id: str, budget: CreditBudget) -> None:
    spent = await budget.settle()
    if spent is not None:
        log.info("motion %s spent %d credits (limit %d)", job_id, spent, budget.limit)

TERMINAL = {"done", "failed", "expired"}
ACTIVE = ("queued", "directing", "rendering")
_JOB_ID = re.compile(r"^[0-9a-f]{32}$")
_IMAGE_SUFFIX = ". No text, no letters, no logos, no watermark. Cinematic backdrop, rich depth, dark enough to sit behind white type."

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id          TEXT    PRIMARY KEY,
    status      TEXT    NOT NULL,
    progress    REAL    NOT NULL DEFAULT 0,
    format      TEXT    NOT NULL,
    lang        TEXT    NOT NULL,
    style       TEXT    NOT NULL,
    duration    INTEGER NOT NULL,
    title       TEXT    NOT NULL DEFAULT '',
    error       TEXT    NOT NULL DEFAULT '',
    video_path  TEXT,
    poster_path TEXT,
    video_size  INTEGER,
    ip_hash     TEXT    NOT NULL,
    created_at  INTEGER NOT NULL,
    expires_at  INTEGER
);
CREATE TABLE IF NOT EXISTS usage (
    subject TEXT    NOT NULL,
    day     INTEGER NOT NULL,
    count   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (subject, day)
);
"""


class MotionStore:
    """The motion feature's own SQLite database (MOTION_DB_PATH)."""

    def __init__(self, db_path: str | Path, *, clock=time.time) -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.executescript(SCHEMA)
        # Additive migration preserves existing jobs and usage counters.
        columns = {row[1] for row in self._conn.execute("PRAGMA table_info(jobs)")}
        for name, definition in {
            "category": "TEXT NOT NULL DEFAULT 'general'", "category_confidence": "REAL NOT NULL DEFAULT 0",
            "category_reason": "TEXT NOT NULL DEFAULT ''",
            # Soundtrack: the resolved audio plan, the quality report and the extra files, as JSON.
            "stage": "TEXT NOT NULL DEFAULT ''", "fail_detail": "TEXT NOT NULL DEFAULT ''",
            "audio": "TEXT NOT NULL DEFAULT ''",
            "quality": "TEXT NOT NULL DEFAULT ''", "files": "TEXT NOT NULL DEFAULT ''",
            "style_fingerprint": "TEXT NOT NULL DEFAULT ''",
            "visual": "TEXT NOT NULL DEFAULT 'motion'",
        }.items():
            if name not in columns:
                self._conn.execute(f"ALTER TABLE jobs ADD COLUMN {name} {definition}")
        self._lock = threading.Lock()
        self._clock = clock

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def now(self) -> int:
        return int(self._clock())

    # --- usage -------------------------------------------------------------------

    def check_and_record_usage(self, ip_hash: str, *, per_ip_per_day: int, global_per_day: int,
                               footage: bool = False, footage_per_day: int = 1,
                               footage_global_per_day: int = 3) -> None:
        """Admit one job or raise UsageExceeded. Counted only on success, inside one transaction."""
        now = self.now()
        day = now // DAY_SECONDS
        retry_after = (day + 1) * DAY_SECONDS - now
        with self._lock:
            conn = self._conn
            conn.execute("BEGIN IMMEDIATE")
            try:
                if self._usage(GLOBAL_SUBJECT, day) >= global_per_day:
                    raise UsageExceeded("global", retry_after)
                if self._usage(ip_hash, day) >= per_ip_per_day:
                    raise UsageExceeded("ip", retry_after)
                subjects = [GLOBAL_SUBJECT, ip_hash]
                if footage:
                    for subject, limit, scope in ((f"footage:{ip_hash}", footage_per_day, "ip"),
                                                   ("footage:global", footage_global_per_day, "global")):
                        if self._usage(subject, day) >= limit:
                            raise UsageExceeded(scope, retry_after)
                        subjects.append(subject)
                for subject in subjects:
                    conn.execute(
                        "INSERT INTO usage (subject, day, count) VALUES (?, ?, 1) "
                        "ON CONFLICT (subject, day) DO UPDATE SET count = count + 1",
                        (subject, day),
                    )
                conn.execute("DELETE FROM usage WHERE day < ?", (day - 1,))
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def _usage(self, subject: str, day: int) -> int:
        row = self._conn.execute(
            "SELECT count FROM usage WHERE subject=? AND day=?", (subject, day)
        ).fetchone()
        return int(row["count"]) if row else 0

    def refund_usage(self, ip_hash: str, *, footage: bool = False, day: int | None = None) -> None:
        """Give a slot back when the service, not the user's request, was the problem."""
        day = self.now() // DAY_SECONDS if day is None else day
        subjects = [GLOBAL_SUBJECT, ip_hash]
        if footage:
            subjects += [f"footage:{ip_hash}", "footage:global"]
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                for subject in subjects:
                    self._conn.execute(
                        "UPDATE usage SET count = MAX(0, count - 1) WHERE subject=? AND day=?",
                        (subject, day),
                    )
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    # --- jobs --------------------------------------------------------------------

    def create_job(self, *, job_id: str, request: MotionRequest, duration: int, ip_hash: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO jobs (id, status, progress, format, lang, style, duration, ip_hash, created_at, visual) "
                "VALUES (?, 'queued', 0, ?, ?, ?, ?, ?, ?, ?)",
                (job_id, request.format, request.lang, request.style, duration, ip_hash, self.now(), request.visual),
            )

    def update_job(self, job_id: str, **fields) -> None:
        if not fields:
            return
        assignments = ", ".join(f"{key}=?" for key in fields)
        with self._lock:
            self._conn.execute(f"UPDATE jobs SET {assignments} WHERE id=?", (*fields.values(), job_id))

    def get_job(self, job_id: str) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()

    def count_active(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM jobs WHERE status IN ('queued','directing','rendering')"
            ).fetchone()
            return int(row["n"])

    def recent_style_fingerprints(self, limit: int = 12) -> list[dict[str, str]]:
        """Private style history from successful films; prompts and user identity are absent."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT style_fingerprint FROM jobs WHERE status='done' AND style_fingerprint != '' "
                "ORDER BY created_at DESC LIMIT ?", (limit,),
            ).fetchall()
        result = []
        for row in rows:
            try:
                value = json.loads(row["style_fingerprint"])
            except (TypeError, ValueError):
                continue
            if isinstance(value, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
                result.append(value)
        return result

    def fail_interrupted_jobs(self) -> None:
        """A restart cannot resume in-memory workers."""
        with self._lock:
            self._conn.execute(
                "UPDATE jobs SET status='failed', error='interrupted' "
                "WHERE status IN ('queued','directing','rendering')"
            )

    def due_for_cleanup(self) -> list[sqlite3.Row]:
        with self._lock:
            return list(
                self._conn.execute(
                    "SELECT id, video_path, poster_path FROM jobs "
                    "WHERE status='done' AND expires_at IS NOT NULL AND expires_at <= ?",
                    (self.now(),),
                ).fetchall()
            )


def fail_code(exc: BaseException) -> str:
    """Stable, generic code for clients. Details stay in the job database and server log."""
    if isinstance(exc, CreditLimitReached):
        return "credit_limit"
    if isinstance(exc, (UpstreamError, DirectorError, UnsafeComposition, NoSpeechError)):
        return "unavailable"
    if isinstance(exc, RenderTimeout):
        return "timeout"
    if isinstance(exc, QualityError):
        return "quality"
    if isinstance(exc, SpeechLimitReached):
        return "rate_limited"
    return "failed"


SpeechQuota = Callable[[str, str], Awaitable[None]]


class MotionManager:
    def __init__(
        self,
        store: MotionStore,
        settings: MotionSettings,
        director: MotionDirector | None,
        image_client: ImageClient | None,
        renderer: Renderer,
        *,
        soundtrack: SoundtrackBuilder | None = None,
        footage_client: FootageClient | None = None,
        speech_quota: SpeechQuota | None = None,
        balance: BalanceReader | None = None,
        clock=time.time,
    ) -> None:
        self._store = store
        self._settings = settings
        self._director = director
        self._image = image_client
        self._film = footage_client
        self._renderer = renderer
        self._soundtrack = soundtrack
        self._speech_quota = speech_quota
        # Reads the provider's credit balance so one video cannot outspend its cap.
        self._balance = balance or provider_balance_reader("", "")
        self._clock = clock
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._cleanup_task: Optional[asyncio.Task] = None
        self._jobs: set[asyncio.Task] = set()
        self._last_progress: dict[str, float] = {}

    @property
    def configured(self) -> bool:
        return self._director is not None

    async def start(self) -> None:
        self._store.fail_interrupted_jobs()
        if self._settings.work_dir:
            work_dir = Path(self._settings.work_dir)
            if work_dir.is_dir():
                for child in work_dir.iterdir():
                    if child.name.startswith("motion-") and child.is_dir() and not child.is_symlink():
                        shutil.rmtree(child, ignore_errors=True)
        self._semaphore = asyncio.Semaphore(self._settings.max_concurrent)
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def stop(self) -> None:
        for task in list(self._jobs):
            task.cancel()
        if self._jobs:
            await asyncio.gather(*self._jobs, return_exceptions=True)
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

    @property
    def audio_available(self) -> bool:
        return self._soundtrack is not None

    @property
    def footage_available(self) -> bool:
        return self.configured and self._settings.footage == "on" and self._film is not None

    def enqueue(self, job_id: str, request: MotionRequest, spec: FormatSpec, duration: int, ip_hash: str,
                client_ip: str = "") -> None:
        # The raw address lives only in this task's memory: it keys the shared speech limits.
        task = asyncio.create_task(self._run(job_id, request, spec, duration, ip_hash, client_ip))
        self._jobs.add(task)
        task.add_done_callback(self._jobs.discard)

    # --- progress ------------------------------------------------------------------

    def _set(self, job_id: str, *, status: str | None = None, progress: float | None = None, **fields) -> None:
        if progress is not None:
            # Persist at most every 1% so a render's progress lines do not hammer SQLite.
            if status is None and progress - self._last_progress.get(job_id, -1) < 0.01 and progress < 1:
                return
            self._last_progress[job_id] = progress
            fields["progress"] = round(progress, 3)
        if status is not None:
            fields["status"] = status
        self._store.update_job(job_id, **fields)

    # --- the job -------------------------------------------------------------------

    async def _run(self, job_id: str, request: MotionRequest, spec: FormatSpec, duration: int, ip_hash: str,
                   client_ip: str = "") -> None:
        assert self._semaphore is not None and self._director is not None
        base = Path(self._settings.work_dir) if self._settings.work_dir else None
        if base:
            base.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix=f"motion-{job_id[:8]}-", dir=base))
        out_dir = Path(self._settings.output_dir) / job_id
        report = QualityReport()
        limit = (self._settings.footage_max_credits_per_video if request.visual == "footage"
                 else self._settings.max_credits_per_video)
        budget = CreditBudget(limit, self._balance)
        token = use_budget(budget)
        trace = FootageTrace(job_id)
        trace_token = footage_trace.set(trace)
        row = self._store.get_job(job_id)
        usage_day = (row["created_at"] if row is not None else self._store.now()) // DAY_SECONDS
        problems: list[str] = []
        try:
            await budget.open()
            self._set(job_id, status="directing", progress=0.04, stage="planning")
            choice = AudioChoice(audio_mode=request.audio_mode, voice=request.voice, language=request.language,
                                 subtitles=request.subtitles)
            choice = apply_prompt_audio_intent(choice, request.prompt)
            plan = await self._director.direct(
                prompt=request.prompt.strip(), lang=request.lang, spec=spec, duration=duration, style=request.style,
                category=request.category, audio=choice, audio_available=self.audio_available,
                **({"visual": "footage"} if request.visual == "footage" else {}),
                recent_styles=self._store.recent_style_fingerprints() if request.style == "auto" else [],
            )
            if plan.concept:
                log.info("motion %s concept: %s", job_id, plan.concept.model_dump_json())
            audio = plan.audio or ResolvedAudio()
            self._set(job_id, progress=0.3, title=plan.title, category=plan.category, category_confidence=plan.category_confidence,
                      category_reason=plan.category_reason, audio=audio.model_dump_json(),
                      style_fingerprint=fingerprint_json(plan.concept))

            footage_path = None
            if request.visual == "footage" and self._settings.footage == "on":
                self._set(job_id, status="directing", progress=0.30, stage="filming")
                footage_path = await self._footage(plan, spec, duration, workdir, report)
                self._set(job_id, progress=0.50, stage="filming")
                if footage_path is None:
                    # No media reference remains when filming fails. Keep the same validated
                    # scene copy, timings and narration in the existing painted/flat world.
                    document = compose_storyboard(plan, spec, duration, lang=request.lang)
                    plan = plan.model_copy(update={"html": sanitize_composition(document, spec, duration),
                                                   "composed_html": None, "shots": []})
            # The director only ever sees and repairs its own composition; the code adds the
            # transitions on top each time, so they are never stacked or "repaired" by the model.
            directed = plan
            plan = inject_transitions(directed, float(duration))

            background = solid_png(plan.palette[0]) if footage_path else await self._background(plan)
            if request.visual == "footage":
                section = report.sections.get("footage")
                if section is not None and footage_path is None:
                    section["rung"] = "flat" if background == solid_png(plan.palette[0]) else "painted"
                    section["checks"][0]["value"] = section["rung"]
                log.info("motion %s footage %s", job_id, json.dumps(section, ensure_ascii=False))
            else:
                self._set(job_id, progress=0.34)

            render_job = RenderJob(
                job_id=job_id, html=plan.html, spec=spec, duration=duration,
                background_png=background, workdir=workdir, out_dir=out_dir, footage_path=footage_path,
            )
            fallback_problem = None
            for attempt in range(4):
                problems = await self._lint(render_job, directed)
                if not problems:
                    break
                if attempt == 3:
                    if all(is_quality_problem(problem) for problem in problems):
                        # Layout polish asked for repairs, but it never fails a video on its own.
                        log.warning("motion %s ships with layout quality problems: %s", job_id, problems[:3])
                        break
                    log.warning("motion %s still failing lint after repair: %s", job_id, problems[:3])
                    if footage_path:
                        fallback_problem = problems[0]
                        break
                    raise RenderError("composition failed lint after repair")
                log.info("motion %s lint problems, asking the director to repair (attempt %s): %s",
                         job_id, attempt + 1, problems[:3])
                try:
                    directed = await self._director.repair(previous=directed, problems=problems, spec=spec, duration=duration)
                except Exception as exc:
                    if not footage_path and not isinstance(exc, (UpstreamError, DirectorError)):
                        raise
                    # Jarvis being down for a repair should not cost the visitor the video.
                    if all(is_quality_problem(problem) for problem in problems):
                        log.warning("motion %s repair unavailable (%s); ships with layout quality problems: %s",
                                    job_id, exc, problems[:3])
                        break
                    if not directed.composed_html or directed.html == directed.composed_html:
                        if footage_path:
                            fallback_problem = problems[0]
                            break
                        raise
                    log.warning("motion %s repair unavailable (%s); falling back to the composed page", job_id, exc)
                    directed = directed.model_copy(update={"html": directed.composed_html})
                plan = inject_transitions(directed, float(duration))
                render_job = replace(render_job, html=plan.html)

            if fallback_problem is not None:
                document = sanitize_composition(
                    compose_storyboard(directed, spec, duration, lang=request.lang, footage=True), spec, duration,
                )
                directed = directed.model_copy(update={"html": document})
                plan = inject_transitions(directed, float(duration))
                render_job = replace(render_job, html=plan.html)
                problems = await self._lint(render_job, directed)
                if any(not is_quality_problem(problem) for problem in problems):
                    raise RenderError("composition failed lint after repair")
                log.warning("motion %s footage falls back to the composer page: %s", job_id, fallback_problem)

            try:
                plan, render_job = await self._critique_stage(job_id, request.prompt, plan, render_job, directed)
            except Exception as exc:
                # Optional visual polish must never discard an otherwise renderable video.
                # CancelledError is a BaseException and still propagates to job cancellation.
                log.warning("motion %s visual critique skipped: %s", job_id, type(exc).__name__)

            soundtrack, audio = await self._soundtrack_stage(job_id, plan, audio, duration, workdir, out_dir, report, client_ip or ip_hash)
            if soundtrack is not None:
                render_job = replace(render_job, audio_path=soundtrack.mixed)
                tracks = [(code, soundtrack.cues[code]) for code in audio.burn_languages]
                if tracks:
                    self._set(job_id, stage="captions", progress=0.58)
                    render_job = replace(render_job, html=await self._with_captions(render_job, tracks, report))
            render_start = 0.6 if soundtrack is not None else (0.52 if request.visual == "footage" else 0.36)

            async with self._semaphore:
                self._set(job_id, status="rendering", progress=render_start, stage="rendering")
                result = await self._render_checked(job_id, render_job, report, render_start)

            files = {key: str(path) for key, path in (soundtrack.files if soundtrack else {}).items()}
            await _log_spend(job_id, budget)
            self._set(
                job_id, status="done", progress=1.0, stage="done",
                video_path=str(result.video_path), poster_path=str(result.poster_path),
                video_size=result.video_size, expires_at=int(self._clock()) + self._settings.file_ttl_s,
                audio=audio.model_dump_json(), quality=json.dumps(report.as_dict(), ensure_ascii=False),
                files=json.dumps(files),
            )
        except asyncio.CancelledError:
            self._set(job_id, status="failed", error="interrupted")
            shutil.rmtree(out_dir, ignore_errors=True)
            raise
        except Exception as exc:  # noqa: BLE001 - never leak internals; details stay server-side
            code = fail_code(exc)
            fail_detail = f"{type(exc).__name__}: {str(exc)[:300]}"
            if isinstance(exc, RenderError) and str(exc) == "composition failed lint after repair":
                fail_detail += "; " + "; ".join(problem[:150] for problem in problems[-3:])
            fail_detail = fail_detail[:899]
            if code in {"unavailable", "quality", "credit_limit"}:
                # The user did nothing wrong: give the daily slot back.
                self._store.refund_usage(ip_hash, footage=request.visual == "footage", day=usage_day)
            failed_row = self._store.get_job(job_id)
            stage = failed_row["stage"] if failed_row is not None else ""
            log.warning("motion %s failed at %s: %s", job_id, stage, type(exc).__name__)
            if code == "failed":
                log.exception("unexpected motion failure for %s", job_id)
            await _log_spend(job_id, budget)
            shutil.rmtree(out_dir, ignore_errors=True)
            self._set(job_id, status="failed", progress=0.0, error=code, fail_detail=fail_detail,
                      quality=json.dumps(report.as_dict(), ensure_ascii=False) if report.sections else "")
        finally:
            footage_trace.reset(trace_token)
            reset_budget(token)
            self._last_progress.pop(job_id, None)
            shutil.rmtree(workdir, ignore_errors=True)

    async def _lint(self, render_job: RenderJob, plan: MotionPlan) -> list[str]:
        """The director's composition: our own Persian text rule, then HyperFrames lint and layout."""
        return (persian_split_problems(render_job.html) + creative_problems(plan)
                + await self._renderer.check(render_job))

    async def _critique_stage(self, job_id: str, brief: str, plan: MotionPlan, render_job: RenderJob,
                              directed: MotionPlan | None = None) -> tuple[MotionPlan, RenderJob]:
        if (self._settings.critique == "off" or not self._director or not self._director.can_critique
                or len(plan.scenes) < 3 or not callable(getattr(self._renderer, "snapshot", None))):
            return plan, render_job
        scenes = plan.scenes
        mids = [scenes[i].start + scenes[i].duration / 2 for i in (0, len(scenes) // 2, len(scenes) - 1)]
        right = scenes[len(scenes) // 2]
        left = scenes[len(scenes) // 2 - 1]
        overlap = max(0.0, left.start + left.duration - right.start)
        times = [*mids, right.start + min(overlap / 2, 0.25)]
        try:
            frames = await self._renderer.snapshot(render_job, times)
        except RenderError as exc:
            log.info("motion %s visual critique skipped: %s", job_id, type(exc).__name__)
            return plan, render_job
        critique = await self._director.critique(brief=brief, plan=plan, frames=frames)
        if critique is None:
            return plan, render_job
        log.info("motion %s visual critique: %s", job_id, critique.model_dump_json())
        original = plan.model_copy(update={"critique": critique})
        if not critique.fixes:
            return original, render_job
        try:
            source = (directed or plan).model_copy(update={"critique": critique})
            revised_directed = await self._director.repair(previous=source, problems=critique.fixes[:5],
                                                           spec=render_job.spec, duration=render_job.duration,
                                                           visual_critique=True)
            revised = inject_transitions(revised_directed, float(render_job.duration))
            revised = revised.model_copy(update={"critique": critique})
            candidate = replace(render_job, html=revised.html)
            problems = await self._lint(candidate, revised_directed)
            if not problems:
                return revised, candidate
            log.info("motion %s visual critique revision failed lint: %s", job_id, problems[:3])
        except DirectorError as exc:
            log.info("motion %s visual critique revision unavailable: %s", job_id, type(exc).__name__)
        return original, render_job

    async def _soundtrack_stage(
        self, job_id: str, plan: MotionPlan, audio: ResolvedAudio, duration: int, workdir: Path, out_dir: Path,
        report: QualityReport, quota_key: str,
    ) -> tuple[Soundtrack | None, ResolvedAudio]:
        """Voice or song, transcript, subtitles and translation; (None, plan) for a silent video."""
        if audio.mode == "none" or self._soundtrack is None or plan.narration is None:
            report.skip("audio", audio.note or "silent video")
            return None, audio

        async def quota(kind: str) -> None:
            if self._speech_quota is not None:
                await self._speech_quota(quota_key, kind)

        def progress(stage: str, value: float) -> None:
            if "footage" in report.sections:
                # Filming already reached 50%; keep later audio labels visible without
                # moving backwards or losing a same-progress stage to write throttling.
                value = 0.50 + max(0.0, min(1.0, (value - 0.36) / 0.22)) * 0.08
                self._set(job_id, status="directing", stage=stage, progress=value)
            else:
                self._set(job_id, stage=stage, progress=value)

        try:
            soundtrack, plan = await self._soundtrack.build(
                plan, duration=duration, workdir=workdir, out_dir=out_dir, report=report, quota=quota, progress=progress,
                job_id=job_id,
            )
        except SpeechLimitReached:
            if "audio_mode" in audio.user_set:
                raise
            # The AI suggested audio but today's speech budget is gone: deliver a silent video.
            audio = audio.model_copy(update={"mode": "none", "subtitles": "none", "voice": "", "note": "speech_limit"})
            report.skip("audio", "daily speech limit reached")
            self._set(job_id, audio=audio.model_dump_json())
            return None, audio
        except AudioError as exc:
            raise QualityError("soundtrack production failed") from exc
        self._set(job_id, audio=soundtrack.audio.model_dump_json())
        return soundtrack, soundtrack.audio

    async def _with_captions(self, render_job: RenderJob, tracks: list[tuple[str, list[Cue]]], report: QualityReport) -> str:
        """Burn the subtitles in as a timed HyperFrames layer, re-checked like any composition."""
        problems: list[str] = []
        for attempt, font in ((1, CAPTION_FONT_PX), (2, CAPTION_FONT_PX)):
            css, clips = caption_layer(tracks, render_job.spec, font_px=font)
            source = render_job.html
            if attempt == 2:
                source = reserve_caption_space(source, render_job.spec, [code for code, _ in tracks])
            html = sanitize_composition(inject_captions(source, css, clips), render_job.spec, render_job.duration)
            # The composition's own layout polish was settled before the captions went in.
            problems = [problem for problem in await self._renderer.check(replace(render_job, html=html))
                        if not is_quality_problem(problem)]
            checks = [
                Check("caption_tracks", True, [code for code, _ in tracks], ""),
                Check("caption_layout", not problems, len(problems), "0 lint/layout errors", "; ".join(problems[:2])),
            ]
            if report.record("captions", checks, attempt=attempt):
                return html
            log.info("motion captions failed the layout check (attempt %s): %s", attempt, problems[:3])
        raise QualityError("burned-in subtitles failed the layout check")

    async def _render_checked(self, job_id: str, render_job: RenderJob, report: QualityReport, start: float):
        """Render, then gate the delivered file; one re-render if the file check fails."""
        inspect = getattr(self._renderer, "inspect", None)
        for attempt in (1, 2):
            result = await self._renderer.render(
                render_job, lambda frac: self._set(job_id, progress=start + (0.98 - start) * frac)
            )
            if inspect is None:
                report.skip("file", "this renderer cannot inspect its output")
                return result
            if report.record("file", await inspect(result, render_job), attempt=attempt):
                return result
            log.warning("motion %s final file failed its checks (attempt %s)", job_id, attempt)
        raise QualityError("final file failed its checks")

    async def _footage(self, plan: MotionPlan, spec: FormatSpec, duration: int,
                       workdir: Path, report: QualityReport) -> Path | None:
        """Optional filming never fails a video; the caller paints when no shot survives."""
        settings = self._settings
        if settings.footage != "on":
            report.skip("footage", "disabled")
            return None
        shots = plan.shots[:settings.footage_max_shots]
        # v1 one-shot duration is authoritative; a model cannot buy longer footage.
        if len(shots) == 1:
            shots = [shots[0].model_copy(update={"seconds": duration})]
        estimated = sum(shot.seconds for shot in shots) * settings.footage_credits_per_second
        semaphore = asyncio.Semaphore(settings.footage_max_parallel)
        image = None
        if (settings.footage_keyframe == "on" and self._film is not None
                and getattr(self._film, "supports_image", False) and self._image and plan.keyframe_prompt):
            try:
                image = await self._image.generate(plan.keyframe_prompt, size="1024x1536")
            except Exception as exc:
                log.info("motion footage keyframe unavailable (%s)", type(exc).__name__)

        async def film(index, shot):
            if self._film is None:
                return None
            try:
                async with semaphore:
                    content = await self._film.film(shot, spec=spec, image=image)
                path = workdir / f"shot-{index}.mp4"
                path.write_bytes(content)
                return path
            except Exception as exc:  # Optional upstream/media failures never escape this stage.
                log.info("motion footage shot %d unavailable (%s)", index, type(exc).__name__)
                return None

        paths = await asyncio.gather(*(film(i, shot) for i, shot in enumerate(shots)))
        good = sum(path is not None for path in paths)
        output = None
        if good:
            try:
                # Failed slots after a good shot hold its final frame, rather than replaying it.
                from .motion_footage import hold_shot
                previous = next(path for path in paths if path is not None)
                assembled = []
                for index, (path, shot) in enumerate(zip(paths, shots)):
                    if path is None:
                        path = await hold_shot(previous, shot.seconds, workdir, index,
                                               first=not assembled)
                    else:
                        previous = path
                    assembled.append(path)
                output = await join_shots(assembled, spec, duration, workdir)
            except Exception as exc:
                log.info("motion footage assembly unavailable (%s)", type(exc).__name__)
        trace = footage_trace.get()
        executions = trace.executions if trace else []
        rung = ("held" if good < len(shots) else "footage") if output else "painted"
        report.record("footage", [Check("rung", True, rung, "footage / held / painted / flat")])
        report.sections["footage"].update(
            model=next((item["model"] for item in reversed(executions) if item["status"] == "completed"),
                       settings.footage_model),
            shots_ok=good, shots_failed=len(shots) - good, estimated_credits=estimated,
            rung=rung, executions=executions,
            costUsd=(sum(item["costUsd"] for item in executions if item.get("costUsd") is not None)
                     if any(item.get("costUsd") is not None for item in executions) else None),
        )
        return output

    async def _background(self, plan: MotionPlan) -> bytes:
        """Paint the optional background with the existing image client; fall back to a flat colour.
        MOTION_BACKGROUND_IMAGE decides whether a painted background is wanted at all."""
        flat = solid_png(plan.palette[0])
        if not plan.background_image_prompt or self._image is None:
            return flat
        mode = plan.audio.mode if plan.audio else "none"
        if not self._settings.wants_background_image(mode):
            log.info("motion background image off for %s videos; using a flat colour", mode)
            return flat
        try:
            return await self._image.generate(plan.background_image_prompt.strip() + _IMAGE_SUFFIX)
        except UpstreamError:
            log.info("motion background image unavailable; using a flat colour")
        except Exception:  # noqa: BLE001
            log.exception("unexpected motion background failure")
        return flat

    # --- cleanup ---------------------------------------------------------------------

    async def _cleanup_loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(self._settings.cleanup_interval_s)
                self.cleanup_once()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("motion cleanup pass failed")

    def cleanup_once(self) -> None:
        for row in self._store.due_for_cleanup():
            shutil.rmtree(Path(self._settings.output_dir) / row["id"], ignore_errors=True)
            self._store.update_job(row["id"], status="expired", video_path=None, poster_path=None, files="")


class MotionJobOut(BaseModel):
    id: str
    status: str
    progress: float
    format: str
    duration: int
    category: str = "general"
    category_confidence: float = 0
    category_reason: str = ""
    title: str = ""
    video_size: int | None = None
    error: str | None = None
    # Added with the soundtrack; older clients simply ignore them.
    stage: str = ""
    audio: dict | None = None
    quality: dict | None = None
    files: dict | None = None


# Public names of the extra files, and how they are served.
SUBTITLE_TYPES = {"srt": "application/x-subrip; charset=utf-8", "vtt": "text/vtt; charset=utf-8"}


def _json(value: str) -> dict | None:
    try:
        parsed = json.loads(value) if value else None
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _public_audio(row: sqlite3.Row) -> dict | None:
    audio = _json(row["audio"])
    if audio is None:
        return None
    keys = ("mode", "language", "voice", "voice_gender", "tone", "subtitles", "reason", "user_set", "mode_used",
            "music_model", "timing_method", "note")
    return {key: audio.get(key) for key in keys}


def _public_files(row: sqlite3.Row) -> dict | None:
    """Relative download URLs for a finished job (the client prefixes its API base URL)."""
    if row["status"] != "done":
        return None
    base = f"/motion/{row['id']}"
    files: dict = {"video": f"{base}/video.mp4", "poster": f"{base}/poster.png"}
    extra = _json(row["files"]) or {}
    if "transcript" in extra:
        files["transcript"] = f"{base}/transcript.txt"
    subtitles: dict = {}
    for key in extra:
        ext, _, code = key.partition("_")
        if ext in SUBTITLE_TYPES and code in {"fa", "en"}:
            subtitles.setdefault(code, {})[ext] = f"{base}/subtitles.{code}.{ext}"
    if subtitles:
        files["subtitles"] = subtitles
    return files


def _client_ip(request: Request, trust_forwarded_for: bool) -> str:
    if trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return request.client.host if request.client else "unknown"


def _error(status: int, code: str, detail: str, **headers) -> JSONResponse:
    return JSONResponse(status_code=status, headers=headers or None, content={"detail": detail, "code": code})


def create_motion_router(
    settings: MotionSettings,
    store: MotionStore,
    manager: MotionManager,
    *,
    trust_forwarded_for: bool = False,
) -> APIRouter:
    router = APIRouter(prefix="/motion")
    output_root = Path(settings.output_dir)

    @router.get("/config")
    async def motion_config():
        return JSONResponse(headers={"Cache-Control": "no-store"}, content={
            "audio_available": manager.audio_available,
            "footage_available": manager.footage_available,
            "footage_limits": {
                "min_seconds": 4, "max_seconds": settings.footage_max_seconds,
                "max_shots": settings.footage_max_shots, "resolution": settings.footage_resolution,
                "rate_per_day": settings.footage_rate_per_day,
                "global_daily_cap": settings.footage_global_daily_cap,
                "max_credits_per_video": settings.footage_max_credits_per_video,
            },
        })

    @router.post("", status_code=202)
    async def create_motion(body: MotionRequest, request: Request):
        prompt = body.prompt.strip()
        if len(prompt) < 3 or len(prompt) > settings.max_prompt_chars:
            return _error(422, "invalid", "Prompt length is invalid.")
        spec = FORMATS[body.format]
        if body.visual == "footage":
            if not manager.footage_available:
                return _error(422, "invalid", "AI footage is not available right now.")
            duration = settings.footage_max_seconds if body.duration is None else body.duration
            if not 4 <= duration <= settings.footage_max_seconds:
                return _error(422, "invalid", f"AI footage duration must be 4 to {settings.footage_max_seconds} seconds.")
        else:
            duration = resolve_duration(spec, body.duration)
        if duration > spec.max_s:
            return _error(422, "invalid", f"Duration for {spec.label} is at most {spec.max_s} seconds.")
        if not voice_matches(body.voice, body.language):
            return _error(422, "invalid", "The chosen voice does not speak the chosen language.")
        if not manager.configured:
            return _error(503, "unconfigured", "Motion video is not configured.")

        if store.count_active() >= settings.max_queued:
            return _error(503, "unavailable", "Motion video is busy right now. Try again soon.")

        client_ip = _client_ip(request, trust_forwarded_for)
        ip_digest = hash_ip(client_ip, settings.ip_salt)
        try:
            store.check_and_record_usage(
                ip_digest, per_ip_per_day=settings.rate_per_day, global_per_day=settings.global_daily_cap,
                footage=body.visual == "footage", footage_per_day=settings.footage_rate_per_day,
                footage_global_per_day=settings.footage_global_daily_cap
            )
        except UsageExceeded as exc:
            return _error(
                429, "rate_limited", "Daily motion video limit reached. Try again tomorrow.",
                **{"Retry-After": str(exc.retry_after)},
            )

        job_id = uuid.uuid4().hex
        store.create_job(job_id=job_id, request=body, duration=duration, ip_hash=ip_digest)
        manager.enqueue(job_id, body, spec, duration, ip_digest, client_ip)
        return JSONResponse(status_code=202, content={"id": job_id, "status": "queued", "progress": 0.0})

    @router.get("/{job_id}")
    async def job_status(job_id: str):
        row = store.get_job(job_id) if _JOB_ID.match(job_id) else None
        if row is None:
            return _error(404, "not_found", "Unknown job.")
        return MotionJobOut(
            id=row["id"], status=row["status"], progress=row["progress"], format=row["format"],
            duration=row["duration"], title=row["title"], video_size=row["video_size"],
            error=row["error"] or None, category=row["category"],
            category_confidence=row["category_confidence"], category_reason=row["category_reason"],
            stage=row["stage"], audio=_public_audio(row), quality=_json(row["quality"]), files=_public_files(row),
        )

    def _file(job_id: str, column: str, media_type: str, name: str, *, key: str | None = None):
        row = store.get_job(job_id) if _JOB_ID.match(job_id) else None
        if row is None:
            return _error(404, "not_found", "Unknown job.")
        if row["status"] == "expired" or (row["expires_at"] and row["expires_at"] <= store.now()):
            return _error(410, "expired", "This video has expired.")
        stored = (_json(row["files"]) or {}).get(key) if key else row[column]
        if row["status"] != "done":
            return _error(409, "not_ready", "This video is not ready.")
        if not stored:
            return _error(404, "not_found", "This file does not exist for this video.")
        path = Path(stored)
        if not path.resolve().is_relative_to(output_root.resolve()) or not path.exists():
            return _error(410, "expired", "This video is no longer available.")
        return FileResponse(
            path, media_type=media_type, filename=f"{name}-{job_id[:8]}{''.join(path.suffixes)}",
            content_disposition_type="inline",
            headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
        )

    @router.get("/{job_id}/video.mp4")
    async def job_video(job_id: str):
        return _file(job_id, "video_path", "video/mp4", "motion")

    @router.get("/{job_id}/poster.png")
    async def job_poster(job_id: str):
        return _file(job_id, "poster_path", "image/png", "poster")

    @router.get("/{job_id}/transcript.txt")
    async def job_transcript(job_id: str):
        return _file(job_id, "", "text/plain; charset=utf-8", "transcript", key="transcript")

    @router.get("/{job_id}/subtitles.{code}.{ext}")
    async def job_subtitles(job_id: str, code: str, ext: str):
        if code not in {"fa", "en"} or ext not in SUBTITLE_TYPES:
            return _error(404, "not_found", "Unknown file.")
        return _file(job_id, "", SUBTITLE_TYPES[ext], "subtitles", key=f"{ext}_{code}")

    return router
