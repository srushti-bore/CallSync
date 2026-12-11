"""Thread-safe sliding-window rate limiter for authentication & sensitive endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from backend.platform.errors import RateLimitError


class SlidingWindowRateLimiter:
    """In-process thread-safe sliding-window rate limiter."""

    def __init__(self, *, max_attempts: int, window_seconds: int) -> None:
        self._max_attempts = max(1, max_attempts)
        self._window_seconds = max(1, window_seconds)
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, *, max_attempts: int | None = None, window_seconds: int | None = None) -> None:
        """Record an attempt for `key` and raise RateLimitError if the window budget is exceeded."""
        limit = max(1, max_attempts) if max_attempts is not None else self._max_attempts
        window = max(1, window_seconds) if window_seconds is not None else self._window_seconds
        now = time.monotonic()
        cutoff = now - window
        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise RateLimitError("Too many requests. Please try again later.")
            bucket.append(now)
