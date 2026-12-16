"""In-process sliding-window login rate limiter."""

from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock
from time import monotonic


class LoginRateLimiter:
    """Block a normalized username or client IP after repeated failures."""

    def __init__(
        self,
        *,
        limit: int = 5,
        window_seconds: int = 600,
        block_seconds: int = 600,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.block_seconds = block_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._blocked_until: dict[str, float] = {}
        self._lock = Lock()

    @staticmethod
    def _keys(username: str, ip_address: str) -> tuple[str, str]:
        return (f"username:{username.strip().casefold()}", f"ip:{ip_address}")

    def _prune(self, key: str, now: float) -> None:
        failures = self._failures[key]
        while failures and now - failures[0] >= self.window_seconds:
            failures.popleft()
        if not failures:
            self._failures.pop(key, None)

    def is_blocked(self, username: str, ip_address: str) -> bool:
        """Return true if either identity is still inside its block period."""
        now = self._clock()
        with self._lock:
            for key in self._keys(username, ip_address):
                blocked_until = self._blocked_until.get(key, 0)
                if blocked_until > now:
                    return True
                if blocked_until:
                    self._blocked_until.pop(key, None)
                self._prune(key, now)
        return False

    def record_failure(self, username: str, ip_address: str) -> bool:
        """Record one failed attempt and report whether it starts a block."""
        now = self._clock()
        starts_block = False
        with self._lock:
            for key in self._keys(username, ip_address):
                self._prune(key, now)
                failures = self._failures[key]
                failures.append(now)
                if len(failures) >= self.limit and self._blocked_until.get(key, 0) <= now:
                    self._blocked_until[key] = now + self.block_seconds
                    starts_block = True
        return starts_block

    def reset(self, username: str, ip_address: str) -> None:
        """Clear failures and blocks after a successful authentication."""
        with self._lock:
            for key in self._keys(username, ip_address):
                self._failures.pop(key, None)
                self._blocked_until.pop(key, None)

    def clear(self) -> None:
        """Clear limiter state, primarily for isolated tests."""
        with self._lock:
            self._failures.clear()
            self._blocked_until.clear()


login_rate_limiter = LoginRateLimiter()
