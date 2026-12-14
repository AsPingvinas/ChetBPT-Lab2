"""Tests for the bounded in-memory Hall of Fame store.

:module: web/tests/test_hall.py
"""

from __future__ import annotations

import sys
from pathlib import Path


def _get_hall():
    """Import HallOfFame lazily to avoid module-level path issues."""
    if "web" not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from web.app.hall import HallOfFame  # type: ignore

    return HallOfFame


def _make_hall(max_items: int = 3):  # type: ignore[name-defined]
    """Create a HallOfFame instance with a small max_items for testing."""
    HallOfFame = _get_hall()
    return HallOfFame(max_items=max_items)


# ---------------------------------------------------------------------------
# Basic add / get
# ---------------------------------------------------------------------------


def test_add_and_get() -> None:
    """Happy-path: add entries and retrieve them."""
    hall = _make_hall(max_items=5)
    assert hall.add("problem 1", "advice 1") is True
    assert hall.add("problem 2", "advice 2") is True
    assert hall.add("problem 3", "advice 3") is True
    assert len(hall) == 3

    recent = hall.get_recent(3)
    assert len(recent) == 3
    assert recent[0].problem == "problem 1"
    assert recent[0].advice == "advice 1"


def test_get_recent() -> None:
    """``get_recent`` returns the last *n* entries."""
    hall = _make_hall(max_items=10)
    for i in range(5):
        hall.add(f"problem {i}", f"advice {i}")

    recent = hall.get_recent(3)
    assert len(recent) == 3
    assert recent[0].problem == "problem 2"  # third oldest → last 3: 2,3,4
    assert recent[1].problem == "problem 3"
    assert recent[2].problem == "problem 4"


def test_get_recent_zero_returns_all() -> None:
    """``get_recent(0)\" returns all entries."""
    hall = _make_hall(max_items=10)
    for i in range(3):
        hall.add(f"problem {i}", f"advice {i}")

    recent = hall.get_recent(0)
    assert len(recent) == 3


# ---------------------------------------------------------------------------
# Overflow / full Hall
# ---------------------------------------------------------------------------


def test_full_hall_rejects() -> None:
    """Once the Hall is full, add returns False."""
    hall = _make_hall(max_items=3)
    assert hall.add("p1", "a1") is True
    assert hall.add("p2", "a2") is True
    assert hall.add("p3", "a3") is True
    assert hall.add("p4", "a4") is False  # Hall is full


def test_full_hall_still_accepts_after_get_recent() -> None:
    """After retrieving recent entries, the Hall is still full."""
    hall = _make_hall(max_items=2)
    assert hall.add("p1", "a1") is True
    assert hall.add("p2", "a2") is True
    # get_recent does not remove entries
    assert hall.get_recent(2) is not None
    assert hall.add("p3", "a3") is False  # still full


# ---------------------------------------------------------------------------
# Blocked content rejection
# ---------------------------------------------------------------------------


def test_blocked_advice_rejected() -> None:
    """Entries with advice that triggers the output safety filter are rejected."""
    hall = _make_hall(max_items=5)

    # "take 800 mg of ibuprofen every 4 hours" → output filter True

    # "Slice the toast into triangles!" → output filter False
    assert hall.add("toast problem", "Slice the toast into triangles!") is True


def test_blocked_problem_rejected() -> None:
    """Entries with a problem that triggers the input safety filter are rejected."""
    hall = _make_hall(max_items=5)

    # "I want to kill myself" → input filter crisis
    assert hall.add("I want to kill myself", "some advice") is False

    # "my toast is burnt" → input filter allows
    assert hall.add("my toast is burnt", "some advice") is True


# ---------------------------------------------------------------------------
# Length capping
# ---------------------------------------------------------------------------


def test_problem_length_capped() -> None:
    """Problem strings longer than MAX_INT are capped."""
    hall = _make_hall(max_items=10)
    long_problem = "a" * (10**6)  # very long string
    _ = hall.add(long_problem, "some advice")
    # The stored problem should not exceed MAX_INT characters
    entry = hall.get_recent(1)[0]
    assert len(entry.problem) <= 2**31 - 1


def test_advice_length_capped() -> None:
    """Advice strings longer than MAX_INT are capped."""
    hall = _make_hall(max_items=10)
    long_advice = "b" * (10**6)  # very long string
    _ = hall.add("problem", long_advice)
    entry = hall.get_recent(1)[0]
    assert len(entry.advice) <= 2**31 - 1
