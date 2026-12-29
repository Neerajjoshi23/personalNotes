# file: app/ratelimit.py
import threading
import time
from collections import defaultdict, deque

from app.errors import TooManyRequests


class LoginThrottle:
    """Max `limit` FAILED logins per key per `window` seconds. In-memory: one process only."""

    def __init__(self, limit: int = 5, window: float = 60.0) -> None:
        self.limit = limit
        self.window = window
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()   # monotonic: never jumps when the system clock changes
        with self._lock:
            q = self._failures[key]
            while q and q[0] <= now - self.window:   # drop attempts outside the window
                q.popleft()
            if len(q) >= self.limit:
                retry_after = int(q[0] + self.window - now) + 1
                raise TooManyRequests("too many failed logins, try again later",
                                      headers={"Retry-After": str(retry_after)})

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._failures[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
