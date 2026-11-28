"""The Media Downloader's own SQLite database (DL_DB_PATH).

Holds three tables — ``media``, ``jobs`` and ``usage`` — on a dedicated file, separate
from the art proxy's rate-limit database. The raw client IP is never stored: only a
salted SHA-256 (:func:`hash_ip`). Daily counters are checked and incremented inside one
BEGIN IMMEDIATE transaction so two concurrent requests cannot both slip past a limit.
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from pathlib import Path

DAY_SECONDS = 86_400
GLOBAL_SUBJECT = "__global__"

SCHEMA = """
CREATE TABLE IF NOT EXISTS media (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source        TEXT    NOT NULL,
    source_id     TEXT    NOT NULL,
    url           TEXT    NOT NULL,
    title         TEXT    NOT NULL DEFAULT '',
    author        TEXT    NOT NULL DEFAULT '',
    duration_s    INTEGER,
    thumbnail_url TEXT    NOT NULL DEFAULT '',
    fetched_at    INTEGER NOT NULL,
    UNIQUE (source, source_id)
);
CREATE TABLE IF NOT EXISTS jobs (
    id         TEXT    PRIMARY KEY,
    media_id   INTEGER NOT NULL,
    kind       TEXT    NOT NULL,
    quality    TEXT    NOT NULL DEFAULT '',
    status     TEXT    NOT NULL,
    progress   REAL    NOT NULL DEFAULT 0,
    file_path  TEXT,
    file_size  INTEGER,
    error      TEXT    NOT NULL DEFAULT '',
    ip_hash    TEXT    NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER,
    served_at  INTEGER
);
CREATE TABLE IF NOT EXISTS usage (
    ip_hash TEXT    NOT NULL,
    day     INTEGER NOT NULL,
    count   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (ip_hash, day)
);
"""


class UsageExceeded(Exception):
    def __init__(self, scope: str, retry_after: int) -> None:
        super().__init__(scope)
        self.scope = scope
        self.retry_after = retry_after


def hash_ip(ip: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{ip}".encode("utf-8")).hexdigest()


class DownloaderStore:
    def __init__(self, db_path: str | Path, *, clock=time.time) -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.executescript(SCHEMA)
        # Existing VPS databases predate the delivery timestamp. Keep every job row
        # and its media metadata while adding the new history field in place.
        if "served_at" not in {
            row["name"] for row in self._conn.execute("PRAGMA table_info(jobs)")
        }:
            self._conn.execute("ALTER TABLE jobs ADD COLUMN served_at INTEGER")
        self._lock = threading.Lock()
        self._clock = clock

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def now(self) -> int:
        return int(self._clock())

    # --- media -----------------------------------------------------------------

    def upsert_media(
        self,
        *,
        source: str,
        source_id: str,
        url: str,
        title: str,
        author: str,
        duration_s: int | None,
        thumbnail_url: str,
    ) -> int:
        now = int(self._clock())
        with self._lock:
            self._conn.execute(
                "INSERT INTO media (source, source_id, url, title, author, duration_s, "
                "thumbnail_url, fetched_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (source, source_id) DO UPDATE SET "
                "url=excluded.url, title=excluded.title, author=excluded.author, "
                "duration_s=excluded.duration_s, thumbnail_url=excluded.thumbnail_url, "
                "fetched_at=excluded.fetched_at",
                (source, source_id, url, title, author, duration_s, thumbnail_url, now),
            )
            # lastrowid is unreliable across the UPDATE branch of an UPSERT, so read back.
            row = self._conn.execute(
                "SELECT id FROM media WHERE source=? AND source_id=?",
                (source, source_id),
            ).fetchone()
            return int(row["id"])

    def get_media(self, media_id: int) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM media WHERE id=?", (media_id,)
            ).fetchone()

    # --- usage -----------------------------------------------------------------

    def check_and_record_usage(
        self, ip_hash: str, *, per_ip_per_day: int, global_per_day: int
    ) -> None:
        """Admit one job or raise :class:`UsageExceeded`. Counted only on success."""
        now = int(self._clock())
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
                for subject in (GLOBAL_SUBJECT, ip_hash):
                    conn.execute(
                        "INSERT INTO usage (ip_hash, day, count) VALUES (?, ?, 1) "
                        "ON CONFLICT (ip_hash, day) DO UPDATE SET count = count + 1",
                        (subject, day),
                    )
                conn.execute("DELETE FROM usage WHERE day < ?", (day - 1,))
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def _usage(self, subject: str, day: int) -> int:
        row = self._conn.execute(
            "SELECT count FROM usage WHERE ip_hash=? AND day=?", (subject, day)
        ).fetchone()
        return int(row["count"]) if row else 0

    def refund_usage(self, ip_hash: str) -> None:
        """Give back a slot when a job is rejected before any work (e.g. bad input)."""
        day = int(self._clock()) // DAY_SECONDS
        with self._lock:
            for subject in (GLOBAL_SUBJECT, ip_hash):
                self._conn.execute(
                    "UPDATE usage SET count = MAX(0, count - 1) WHERE ip_hash=? AND day=?",
                    (subject, day),
                )

    # --- jobs ------------------------------------------------------------------

    def create_job(
        self, *, job_id: str, media_id: int, kind: str, quality: str, ip_hash: str
    ) -> None:
        now = int(self._clock())
        with self._lock:
            self._conn.execute(
                "INSERT INTO jobs (id, media_id, kind, quality, status, progress, "
                "ip_hash, created_at) VALUES (?, ?, ?, ?, 'queued', 0, ?, ?)",
                (job_id, media_id, kind, quality, ip_hash, now),
            )

    def fail_interrupted_jobs(self) -> None:
        """A process restart cannot resume in-memory download workers."""
        with self._lock:
            self._conn.execute(
                "UPDATE jobs SET status='failed', error='interrupted' "
                "WHERE status IN ('queued', 'downloading')"
            )

    def update_job(self, job_id: str, **fields) -> None:
        if not fields:
            return
        assignments = ", ".join(f"{key}=?" for key in fields)
        with self._lock:
            self._conn.execute(
                f"UPDATE jobs SET {assignments} WHERE id=?",
                (*fields.values(), job_id),
            )

    def get_job(self, job_id: str) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(
                "SELECT j.*, m.title AS title, m.source AS source "
                "FROM jobs j JOIN media m ON m.id = j.media_id WHERE j.id=?",
                (job_id,),
            ).fetchone()

    def due_for_cleanup(self) -> list[sqlite3.Row]:
        """Jobs whose file has outlived its TTL and should be deleted and expired."""
        now = int(self._clock())
        with self._lock:
            return list(
                self._conn.execute(
                    "SELECT id, file_path FROM jobs "
                    "WHERE status='done' AND expires_at IS NOT NULL AND expires_at <= ?",
                    (now,),
                ).fetchall()
            )
