"""What one video may spend at the provider.

MOTION_MAX_CREDITS_PER_VIDEO caps a single job. The gateway charges every text, speech,
transcription and music call against one credit balance and reports that balance, so the job
reads it when it starts and again before each paid call: once the difference reaches the cap
the job fails instead of spending more. A call's own cost is only known after it returns, so
the cap stops the next call rather than the one in flight — a job can overshoot by its last
call, and the limit should leave room for one. The balance also dips by a reservation while a
call is in flight and recovers when it settles, so the meter reads what the balance says at
each check rather than the lowest it ever showed.

The balance is shared with the rest of the proxy, so anything else spending at the same time
counts against this video too. That errs towards failing early, which is the safe direction
for a cap. Without a readable balance (no key, an older provider, a transport that does not
serve it) there is nothing to meter and the job runs uncapped.

The budget travels in a ContextVar rather than through every constructor: one job owns one
asyncio task tree, and the paid calls sit four layers down in clients that are shared between
jobs.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from contextvars import ContextVar

import httpx

log = logging.getLogger("art-proxy.motion")

BalanceReader = Callable[[], Awaitable[int | None]]


class CreditLimitReached(Exception):
    """This video reached MOTION_MAX_CREDITS_PER_VIDEO. The message is for logs only."""


class CreditBudget:
    """One video's provider spend, measured against the balance it started from."""

    def __init__(self, limit: int, read_balance: BalanceReader) -> None:
        self._limit = limit
        self._read_balance = read_balance
        self._opening: int | None = None
        self.spent = 0
        self.last_balance_readable = False

    @property
    def active(self) -> bool:
        return self._limit > 0 and self._opening is not None

    async def open(self) -> None:
        """Read the balance the video starts from. Without one the cap cannot be enforced."""
        if self._limit <= 0:
            return
        self._opening = await self._read_balance()
        self.last_balance_readable = self._opening is not None
        if self._opening is None:
            log.info("motion: no credit balance available; MOTION_MAX_CREDITS_PER_VIDEO is not enforced")

    async def check(self, kind: str) -> None:
        """Raise before a paid call once this video has spent its allowance."""
        if not self.active:
            return
        balance = await self._read_balance()
        self.last_balance_readable = balance is not None
        if balance is None:
            return
        assert self._opening is not None
        # What the balance says right now, not the worst it ever looked: the provider holds a
        # reservation for a call in flight (118 credits for one song) and releases it when the
        # call settles, and freezing that hold as spend would fail jobs that cost far less.
        self.spent = max(0, self._opening - balance)
        if self.spent >= self._limit:
            raise CreditLimitReached(
                f"{self.spent} credits spent, limit {self._limit}, refusing a further {kind} call")

    async def settle(self) -> int | None:
        """What this video spent in the end (one more balance read), or None when unmetered.
        For the log only: it never raises."""
        if not self.active:
            return None
        balance = await self._read_balance()
        if balance is not None:
            assert self._opening is not None
            self.spent = max(0, self._opening - balance)
        return self.spent

    @property
    def limit(self) -> int:
        return self._limit


_current: ContextVar[CreditBudget | None] = ContextVar("motion_credit_budget", default=None)


def current_budget() -> CreditBudget | None:
    """The budget shared by every provider call in this job."""
    return _current.get()


def use_budget(budget: CreditBudget | None):
    """Make this the budget every paid call in the current task tree charges. Returns a token
    for ContextVar.reset()."""
    return _current.set(budget)


def reset_budget(token) -> None:
    _current.reset(token)


async def check_budget(kind: str) -> None:
    """Called before each paid provider call; does nothing outside a metered job."""
    budget = _current.get()
    if budget is not None:
        await budget.check(kind)


def provider_balance_reader(
    api_key: str, base_url: str, transport: httpx.AsyncBaseTransport | None = None, timeout: float = 15.0,
) -> BalanceReader:
    """Read a gateway's credit balance from GET {base}/balance, or None when it cannot be read. Never raises: a missing
    balance must not fail a job that would otherwise succeed."""

    async def read() -> int | None:
        if not api_key or not base_url:
            return None
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=transport, trust_env=False) as client:
                response = await client.get(f"{base_url.rstrip('/')}/balance",
                                            headers={"Authorization": f"Bearer {api_key}"})
            if response.status_code != 200:
                return None
            return int(response.json()["balance_credits"])
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            return None

    return read
