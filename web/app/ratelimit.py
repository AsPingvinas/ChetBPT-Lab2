"""In-memory sliding-window rate limiter for the web API.

Rate limit is per-client-IP, configured as ``RATE_LIMIT_PER_MIN`` (requests
per minute).  The clock is injectable via the ``now`` argument so tests can
control time without `time.time()` or `asyncio.sleep`.

The internal store prunes entries that have not been accessed in over two
windows, keeping memory bounded.
"""

from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock


class RateLimiter:
    """Slide-window rate limiter per IP.

    Parameters
    ----------
    rate_per_min:
        Maximum requests allowed per minute.
    now:
        Optional monotonic clock; injected for testability.  Defaults to
        ``time.monotonic``.
    """

    def __init__(self, rate_per_min: int = 60, now=None) -> None:
        if rate_per_min <= 0:
            raise ValueError(f"rate_per_min must be positive, got {rate_per_min}")
        self._rate_per_min = rate_per_min
        self._now = now or time.monotonic
        # IP -> list of timestamps (floats), kept in chronological order
        self._store: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def _window_seconds(self) -> int:
        """Return the window duration in seconds (always 60 for per-min)."""
        return 60

    def _prune_ip(self, ip: str, cutoff: float) -> None:
        """Remove timestamps for *ip* that are older than *cutoff*.

        Only timestamps strictly beyond *cutoff* are kept.
        """
        lst = self._store[ip]
        # keep only timestamps that are within the window
        while lst and lst[0] <= cutoff:
            lst.pop(0)

    def _prune_global(self) -> None:
        """Prune stale entries across all IPs to bound memory.

        Keep only entries from the last two windows.
        """
        now = self._now()
        two_windows_ago = now - 2 * self._window_seconds()
        for ip in list(self._store.keys()):
            lst = self._store[ip]
            while lst and lst[0] < two_windows_ago:
                lst.pop(0)
            # remove empty IP lists
            if not lst:
                del self._store[ip]

    def check(self, ip: str, *, now: float | None = None) -> bool:
        """Return ``True`` if the request from *ip* is allowed.

        Parameters
        ----------
        ip:
            Client IP address string.
        now:
            Override the clock for this single check.  Useful in tests that
            want to advance time between calls.

        Returns
        -------
        ``True`` if the request may proceed, ``False`` if the rate limit
        has been exceeded.
        """
        if now is not None:
            self._now = lambda: now  # type: ignore[assignment]

        with self._lock:
            self._prune_global()
            cutoff = self._now() - self._window_seconds()

            # prune this IP's list and count active entries
            lst = self._store[ip]
            self._prune_ip(ip, cutoff)
            active = len(lst)

            limit = self._rate_per_min  # per 60s window

            if active < limit:
                # allow and record this request timestamp
                lst.append(self._now())
                return True
            else:
                # deny: too many requests in the window
                return False

    def check_and_time(self, ip: str, *, now: float | None = None) -> dict[str, object]:
        """Return a dict with ``allowed`` and ``retry_after``.

        Parameters
        ----------
        ip:
            Client IP address string.
        now:
            Override the clock for this single check.

        Returns
        -------
        ``{"allowed": bool, "retry_after": float | None}``
        """
        if now is not None:
            self._now = lambda: now  # type: ignore[assignment]

        with self._lock:
            self._prune_global()
            cutoff = self._now() - self._window_seconds()

            # Get the current timestamps for this IP before pruning,
            # so we can compute retry_after correctly.
            lst = self._store[ip]

            # Count active (within-window) entries
            active = sum(1 for ts in lst if ts > cutoff)

            # Compute retry_after based on the oldest timestamp that is
            # still within the window, *before* we prune.
            retry_after: float | None = None
            for ts in lst:
                if ts > cutoff:
                    # Oldest within-window timestamp
                    retry = ts + self._window_seconds() - self._now()
                    retry_after = max(retry, 0.0)
                    break

            limit = self._rate_per_min

            if active < limit:
                # Allow and record this request timestamp
                # Prune then add
                self._prune_ip(ip, cutoff)
                lst = self._store[ip]
                lst.append(self._now())
                return {"allowed": True, "retry_after": 0.0}
            else:
                # Block: return retry_after (may be None if no within-window
                # timestamp exists, which should not happen when blocked)
                self._prune_ip(ip, cutoff)
                return {"allowed": False, "retry_after": retry_after}
