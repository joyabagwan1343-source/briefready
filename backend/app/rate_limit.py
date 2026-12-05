"""Lightweight in-memory sliding-window rate limiter for API protection."""

from collections import defaultdict, deque
import time


class InMemoryRateLimiter:
    """Limits requests per client IP within a rolling time window."""

    def __init__(self, max_requests: int = 15, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def is_allowed(self, client_key: str) -> bool:
        """Return True if client_key is within quota, False if rate-limited."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        timestamps = self._hits[client_key]

        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= self.max_requests:
            return False

        timestamps.append(now)
        return True

    def reset(self) -> None:
        """Clear recorded request history (useful for isolated tests)."""
        self._hits.clear()
