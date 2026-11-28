"""Rate limits backed by the art proxy's own SQLite database.

This database holds only abuse-control counters for POST /art. It is a separate file on a
dedicated volume (ART_DB_PATH), so it shares nothing with any other service's database.

Each request is admitted or rejected inside one BEGIN IMMEDIATE transaction, so concurrent
requests cannot both slip past a limit. Counters survive restarts.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

DAY_SECONDS = 86_400
MINUTE_SECONDS = 60
GLOBAL_SUBJECT = "all"

SCHEMA = """
CREATE TABLE IF NOT EXISTS art_usage (
    scope        TEXT    NOT NULL,
    subject      TEXT    NOT NULL,
    window_start INTEGER NOT NULL,
    hits         INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (scope, subject, window_start)
)
"""


class LimitExceeded(Exception):
    def __init__(self, scope: str, retry_after: int) -> None:
        super().__init__(scope)
        self.scope = scope
        self.retry_after = retry_after


class SqliteRateLimiter:
    def __init__(
        self,
        db_path: str | Path,
        *,
        per_minute: int,
        per_day: int,
        global_daily_cap: int,
        clock=time.time,
        namespace: str = "",
    ) -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute(SCHEMA)
        self._lock = threading.Lock()
        self._per_minute = per_minute
        self._per_day = per_day
        self._global_cap = global_daily_cap
        self._clock = clock
        self._namespace = namespace

    def _scope(self, name: str) -> str:
        return f"{self._namespace}:{name}" if self._namespace else name

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def check_and_record(self, ip: str) -> None:
        """Admit one request or raise LimitExceeded. The request is counted only on success."""
        now = int(self._clock())
        minute_start = now - now % MINUTE_SECONDS
        day_start = now - now % DAY_SECONDS
        to_next_minute = minute_start + MINUTE_SECONDS - now
        to_next_day = day_start + DAY_SECONDS - now

        with self._lock:
            conn = self._conn
            conn.execute("BEGIN IMMEDIATE")
            try:
                if self._hits(self._scope("global"), GLOBAL_SUBJECT, day_start) >= self._global_cap:
                    raise LimitExceeded("global", to_next_day)
                if self._hits(self._scope("ip_minute"), ip, minute_start) >= self._per_minute:
                    raise LimitExceeded("minute", to_next_minute)
                if self._hits(self._scope("ip_day"), ip, day_start) >= self._per_day:
                    raise LimitExceeded("day", to_next_day)

                for scope, subject, window in (
                    (self._scope("global"), GLOBAL_SUBJECT, day_start),
                    (self._scope("ip_minute"), ip, minute_start),
                    (self._scope("ip_day"), ip, day_start),
                ):
                    conn.execute(
                        "INSERT INTO art_usage (scope, subject, window_start, hits) "
                        "VALUES (?, ?, ?, 1) "
                        "ON CONFLICT (scope, subject, window_start) DO UPDATE SET hits = hits + 1",
                        (scope, subject, window),
                    )
                # Keep the table small: minute windows older than two minutes and day windows
                # older than yesterday can never affect a decision again.
                conn.execute(
                    "DELETE FROM art_usage WHERE "
                    "(scope LIKE '%ip_minute' AND window_start < ?) OR "
                    "(scope NOT LIKE '%ip_minute' AND window_start < ?)",
                    (minute_start - MINUTE_SECONDS, day_start - DAY_SECONDS),
                )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def _hits(self, scope: str, subject: str, window_start: int) -> int:
        row = self._conn.execute(
            "SELECT hits FROM art_usage WHERE scope = ? AND subject = ? AND window_start = ?",
            (scope, subject, window_start),
        ).fetchone()
        return int(row[0]) if row else 0
