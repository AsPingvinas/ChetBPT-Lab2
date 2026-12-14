"""Tests for the in-memory sliding-window rate limiter.

:module: web/tests/test_ratelimit.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


def _get_ratelimiter():
    """Import RateLimiter lazily to avoid module-level path issues."""
    if "web" not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from web.app.ratelimit import RateLimiter  # type: ignore

    return RateLimiter


# ---------------------------------------------------------------------------
# Helper: a deterministic clock
# ---------------------------------------------------------------------------


def _make_limiter(rate_per_min: int = 2, *, start_time: float = 0.0):
    """Create a RateLimiter whose clock snaps to *start_time + integer seconds*."""
    RateLimiter = _get_ratelimiter()

    class _Clock:
        def __init__(self, base: float):
            self._base = base
            self._tick = 0

        def __call__(self) -> float:
            return self._base + self._tick

    cls = RateLimiter(rate_per_min=rate_per_min, now=_Clock(start_time))
    return cls


# ---------------------------------------------------------------------------
# Under / over limit (same IP)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rate", [1, 2, 5, 10])
def test_under_limit_allowed(rate: int) -> None:
    """Requests below the per-minute limit are always allowed."""
    limiter = _make_limiter(rate, start_time=100.0)
    ip = "10.0.0.1"
    for _ in range(rate - 1):
        assert limiter.check(ip) is True
    assert limiter.check(ip) is True


@pytest.mark.parametrize("rate", [1, 2, 5, 10])
def test_at_limit_still_allowed(rate: int) -> None:
    """Exactly *rate* requests are allowed; the next one is blocked."""
    limiter = _make_limiter(rate, start_time=100.0)
    ip = "10.0.0.1"
    for _ in range(rate):
        assert limiter.check(ip) is True
    assert limiter.check(ip) is False


@pytest.mark.parametrize("rate", [1, 2, 5, 10])
def test_over_limit_blocked(rate: int) -> None:
    """Requests exceeding the per-minute limit are blocked.

    First fill the bucket to the limit, then verify excess requests are blocked.
    """
    limiter = _make_limiter(rate, start_time=100.0)
    ip = "10.0.0.1"

    # Fill the bucket to exactly *rate*
    for _ in range(rate):
        assert limiter.check(ip) is True

    # Now excess requests must be blocked
    for _ in range(rate + 5):
        assert limiter.check(ip) is False


# ---------------------------------------------------------------------------
# Window expiry
# ---------------------------------------------------------------------------


def test_window_expiry_allows_again(rate: int = 2) -> None:
    """After the window slides, requests are allowed again."""
    limiter = _make_limiter(rate, start_time=100.0)
    ip = "10.0.0.1"

    # Fill the bucket
    for _ in range(rate):
        limiter.check(ip)

    # Still at time 100.0 → blocked
    assert limiter.check(ip) is False

    # Advance time past the window (60 s)
    assert limiter.check(ip, now=160.0) is True


def test_window_expiry_partial(rate: int = 2) -> None:
    """Partially sliding the window reduces the count."""
    limiter = _make_limiter(rate, start_time=100.0)
    ip = "10.0.0.1"

    # Add one request at t=100
    limiter.check(ip, now=100.0)

    # At t=110 (within the same window) we still have 1 active
    assert limiter.check(ip, now=110.0) is True  # still under limit

    # At t=160 (window fully passed) the old entry is gone
    assert limiter.check(ip, now=160.0) is True


# ---------------------------------------------------------------------------
# Separate IPs
# ---------------------------------------------------------------------------


def test_separate_ips_independent(rate: int = 2) -> None:
    """Requests from different IPs are tracked independently."""
    limiter = _make_limiter(rate, start_time=100.0)

    ip_a = "10.0.0.1"
    ip_b = "10.0.0.2"

    # Fill IP A to the limit
    for _ in range(rate):
        limiter.check(ip_a)

    # IP A should be blocked
    assert limiter.check(ip_a) is False

    # IP B should still be allowed
    assert limiter.check(ip_b) is True


def test_separate_ips_different_rates(rate_a: int = 2, rate_b: int = 5):  # type: ignore[name-defined]
    """Different IPs can have different effective rates if the limiter is re-created."""
    limiter_a = _make_limiter(rate_a, start_time=100.0)
    limiter_b = _make_limiter(rate_b, start_time=100.0)

    ip_a = "10.0.0.1"
    ip_b = "10.0.0.2"

    # Fill limiter A
    for _ in range(rate_a):
        limiter_a.check(ip_a)
    assert limiter_a.check(ip_a) is False

    # limiter B with its own rate
    for _ in range(rate_b):
        limiter_b.check(ip_b)
    assert limiter_b.check(ip_b) is False


# ---------------------------------------------------------------------------
# Injectable clock — advance time between checks
# ---------------------------------------------------------------------------


def test_injectable_clock_advances_time() -> None:
    """Moving the clock forward reduces the count of old timestamps."""
    limiter = _make_limiter(2, start_time=100.0)
    ip = "10.0.0.1"

    # Add two requests at t=100
    limiter.check(ip, now=100.0)
    limiter.check(ip, now=100.0)
    # Both are at the limit

    # Advance clock to t=130 (still within the same window)
    assert limiter.check(ip, now=130.0) is False  # still 2 active

    # Advance past the window to t=161
    assert limiter.check(ip, now=161.0) is True  # old entries pruned


# ---------------------------------------------------------------------------
# retry_after
# ---------------------------------------------------------------------------


def test_retry_after_when_blocked() -> None:
    """``check_and_time`` returns a positive ``retry_after`` when blocked."""
    limiter = _make_limiter(1, start_time=100.0)
    ip = "10.0.0.1"

    # Fill the bucket
    limiter.check(ip, now=100.0)

    result = limiter.check_and_time(ip, now=100.0)
    assert result["allowed"] is False
    assert result["retry_after"] is not None
    assert result["retry_after"] > 0.0


def test_retry_after_zero_when_window_fully_passed() -> None:
    """``retry_after`` is ``0.0`` once the oldest timestamp is out of the window."""
    limiter = _make_limiter(1, start_time=100.0)
    ip = "10.0.0.1"

    # Fill the bucket at t=100
    limiter.check(ip, now=100.0)

    # Query at t=181 (window of 60 s has fully passed)
    result = limiter.check_and_time(ip, now=181.0)
    assert result["allowed"] is True
    assert result["retry_after"] == 0.0
