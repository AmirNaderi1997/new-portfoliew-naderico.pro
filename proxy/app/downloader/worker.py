"""Background download manager: a bounded worker pool, per-job SSE channels, cleanup.

At most ``max_concurrent`` downloads run at once (an asyncio semaphore). Each blocking
backend call runs in a worker thread via ``asyncio.to_thread``; its progress callback,
which fires on that thread, is marshalled back onto the event loop. Finished files live
until a complete file response is sent, or until ``file_ttl_s`` elapses. Cleanup
removes the file while keeping the job and media records in SQLite.
"""
from __future__ import annotations

import asyncio
import logging
import os
import shutil
import time
from pathlib import Path
from typing import AsyncIterator, Optional

from .backends import (
    Backend,
    BackendError,
    MediaNotFound,
    MediaTooLarge,
    MediaTooLong,
    PrivateMedia,
    RateLimitedUpstream,
)
from .config import DownloaderSettings
from .db import DownloaderStore
from .detect import Detected

log = logging.getLogger("art-proxy.downloader")

_TERMINAL = {"done", "failed", "expired"}


class _Channel:
    def __init__(self, state: dict) -> None:
        self.state = state
        self.subscribers: set[asyncio.Queue] = set()
        self.done = state.get("status") in _TERMINAL

    def publish(self, state: dict) -> None:
        self.state = state
        if state.get("status") in _TERMINAL:
            self.done = True
        for queue in list(self.subscribers):
            queue.put_nowait(state)


def _client_error(exc: BackendError) -> tuple[str, str]:
    """Map a backend error to a stable client code and a short message."""
    if isinstance(exc, PrivateMedia):
        return "private", "This content is private or requires login."
    if isinstance(exc, MediaNotFound):
        return "not_found", "This content was not found."
    if isinstance(exc, MediaTooLong):
        return "too_long", "This media is longer than the allowed maximum."
    if isinstance(exc, MediaTooLarge):
        return "too_large", "This file is larger than the allowed maximum."
    if isinstance(exc, RateLimitedUpstream):
        return "upstream_rate_limited", "The platform is throttling downloads right now."
    return "failed", "The download failed. Please try again later."


class DownloadManager:
    def __init__(
        self,
        store: DownloaderStore,
        backends: dict[str, Backend],
        settings: DownloaderSettings,
        *,
        clock=time.time,
    ) -> None:
        self._store = store
        self._backends = backends
        self._settings = settings
        self._clock = clock
        self._channels: dict[str, _Channel] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._cleanup_task: Optional[asyncio.Task] = None
        self._jobs: set[asyncio.Task] = set()

    async def start(self) -> None:
        self._store.fail_interrupted_jobs()
        self._loop = asyncio.get_running_loop()
        self._semaphore = asyncio.Semaphore(self._settings.max_concurrent)
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def stop(self) -> None:
        # Backend calls run in threads and cannot be force-cancelled safely. Let
        # admitted downloads finish before the SQLite connection is closed.
        if self._jobs:
            await asyncio.gather(*self._jobs, return_exceptions=True)
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

    def enqueue(self, job_id: str, detected: Detected, kind: str, quality: str, title: str) -> None:
        self._channels[job_id] = _Channel(
            {"status": "queued", "progress": 0.0, "kind": kind, "title": title}
        )
        task = asyncio.create_task(self._run(job_id, detected, kind, quality, title))
        self._jobs.add(task)
        task.add_done_callback(self._jobs.discard)

    async def _run(self, job_id: str, detected: Detected, kind: str, quality: str, title: str) -> None:
        assert self._semaphore is not None
        backend = self._backends[detected.source]
        async with self._semaphore:
            self._update(job_id, status="downloading", progress=0.02)
            self._store.update_job(job_id, status="downloading", progress=0.02)
            dest = Path(self._settings.download_dir) / job_id

            def progress(value: float, _text: str) -> None:
                if self._loop:
                    self._loop.call_soon_threadsafe(self._update, job_id, "downloading", value)

            try:
                result = await asyncio.to_thread(
                    backend.download,
                    detected,
                    kind=kind,
                    quality=quality,
                    dest_dir=dest,
                    progress=progress,
                )
            except BackendError as exc:
                shutil.rmtree(dest, ignore_errors=True)
                code, message = _client_error(exc)
                log.info("download %s failed: %s", job_id, code)
                self._store.update_job(job_id, status="failed", error=code)
                self._update(job_id, status="failed", progress=0.0, error=message)
                return
            except Exception:  # noqa: BLE001 - never leak internals
                shutil.rmtree(dest, ignore_errors=True)
                log.exception("unexpected download failure for %s", job_id)
                self._store.update_job(job_id, status="failed", error="failed")
                self._update(job_id, status="failed", progress=0.0, error="The download failed.")
                return

            expires_at = int(self._clock()) + self._settings.file_ttl_s
            self._store.update_job(
                job_id,
                status="done",
                progress=1.0,
                file_path=result.file_path,
                file_size=result.file_size,
                expires_at=expires_at,
            )
            self._update(
                job_id, status="done", progress=1.0, file_size=result.file_size, title=title
            )

    def _update(self, job_id: str, status: str, progress: float, **extra) -> None:
        channel = self._channels.get(job_id)
        if channel is None:
            return
        state = {**channel.state, "status": status, "progress": round(progress, 4), **extra}
        channel.publish(state)

    async def subscribe(self, job_id: str) -> AsyncIterator[dict]:
        """Yield state events for a job until it reaches a terminal state."""
        channel = self._channels.get(job_id)
        if channel is None:
            # No live channel: replay the job's current DB state once (e.g. after restart).
            row = self._store.get_job(job_id)
            if row is None:
                yield {"status": "failed", "error": "unknown job"}
            else:
                yield {
                    "status": row["status"],
                    "progress": row["progress"],
                    "title": row["title"],
                    "file_size": row["file_size"],
                }
            return

        queue: asyncio.Queue = asyncio.Queue()
        channel.subscribers.add(queue)
        try:
            yield channel.state
            if channel.done:
                return
            while True:
                state = await queue.get()
                yield state
                if state.get("status") in _TERMINAL:
                    return
        finally:
            channel.subscribers.discard(queue)

    async def _cleanup_loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(self._settings.cleanup_interval_s)
                self._cleanup_once()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("downloader cleanup pass failed")

    def _cleanup_once(self) -> None:
        for row in self._store.due_for_cleanup():
            path = row["file_path"]
            if path:
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass
                except OSError as exc:
                    log.warning("could not delete expired file: %s", type(exc).__name__)
                else:
                    parent = Path(path).parent
                    if parent != Path(self._settings.download_dir):
                        try:
                            parent.rmdir()
                        except OSError:
                            pass
            self._store.update_job(row["id"], status="expired", file_path=None)
            channel = self._channels.pop(row["id"], None)
            if channel:
                channel.publish({**channel.state, "status": "expired"})

    def complete_delivery(self, job_id: str, path: str) -> None:
        """Remove a file after its full HTTP response was sent by the API.

        This does not prove the browser saved it to the user's device. If deletion
        fails, the normal TTL pass will retry and the download remains available.
        """
        row = self._store.get_job(job_id)
        if row is None or row["status"] != "done" or row["file_path"] != path:
            return
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError as exc:
            log.warning("could not delete delivered file: %s", type(exc).__name__)
            return
        parent = Path(path).parent
        if parent != Path(self._settings.download_dir):
            try:
                parent.rmdir()
            except OSError:
                pass
        self._store.update_job(
            job_id, status="expired", file_path=None, served_at=int(self._clock())
        )
        if self._loop:
            self._loop.call_soon_threadsafe(self._expire_channel, job_id)

    def _expire_channel(self, job_id: str) -> None:
        channel = self._channels.pop(job_id, None)
        if channel:
            channel.publish({**channel.state, "status": "expired"})
