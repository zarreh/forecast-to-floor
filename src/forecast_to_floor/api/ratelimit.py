"""In-memory rate limits for the public demo (per client IP plus a global daily budget)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from forecast_to_floor.settings import get_settings


class RateLimiter:
    """Sliding windows per key: ``per_minute`` and ``per_day``, plus a global ``daily_total``."""

    def __init__(self, per_minute: int, per_day: int, daily_total: int | None = None) -> None:
        self.per_minute = per_minute
        self.per_day = per_day
        self.daily_total = daily_total
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._all: deque[float] = deque()
        self._lock = threading.Lock()

    def check(self, key: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - 86_400:
                hits.popleft()
            while self._all and self._all[0] <= now - 86_400:
                self._all.popleft()
            if self.daily_total is not None and len(self._all) >= self.daily_total:
                raise HTTPException(429, "The demo's daily budget is used up. Please try tomorrow.")
            if len(hits) >= self.per_day:
                raise HTTPException(429, "Daily limit reached for your address.")
            if sum(1 for t in hits if t > now - 60) >= self.per_minute:
                raise HTTPException(429, "Too many requests; please wait a minute.")
            hits.append(now)
            self._all.append(now)


def client_ip(request: Request) -> str:
    """Client address; trusts ``X-Forwarded-For`` only behind a configured proxy."""
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
