"""Simple in-memory sliding-window rate limiter.

Per-process only: adequate for a single API instance (MVP). For multiple
instances, replace with a shared store (e.g. Redis) behind the same interface.
"""

import math
import time
from collections import deque
from threading import Lock

from fastapi import status

from app.core.errors import AppError


class RateLimitedError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limited"
    message = "Too many requests. Please wait a moment and try again."


class RateLimiter:
    def __init__(self, enabled: bool = True, max_keys: int = 100_000) -> None:
        self.enabled = enabled
        self._max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def hit(self, key: str, limit: int, window_seconds: float) -> None:
        """Record a hit; raise RateLimitedError if the limit is exceeded."""
        if not self.enabled:
            return
        now = time.monotonic()
        with self._lock:
            if len(self._hits) >= self._max_keys:
                self._evict_idle(now, window_seconds)
            bucket = self._hits.setdefault(key, deque())
            while bucket and now - bucket[0] >= window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
                raise RateLimitedError(headers={"Retry-After": str(retry_after)})
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _evict_idle(self, now: float, window_seconds: float) -> None:
        stale = [k for k, b in self._hits.items() if not b or now - b[-1] >= window_seconds]
        for key in stale:
            del self._hits[key]
