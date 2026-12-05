"""Bounded in-memory storage for Hall of Fame entries.

The Hall of Fame is an in-memory deque holding at most ``HALL_MAX_ITEMS`` entries.
Each entry consists of a ``problem`` and an ``advice`` string.  Entries that
would be blocked by the safety filters are rejected.  Field lengths are capped
to prevent unbounded growth.
"""

from __future__ import annotations

from collections import deque

MAX_INT = 2**31 - 1


class HallEntry:
    """One entry in the Hall of Fame."""

    __slots__ = ("advice", "problem")

    def __init__(self, problem: str, advice: str) -> None:
        self.problem = problem
        self.advice = advice


class HallOfFame:
    """Bounded in-memory Hall of Fame store.

    Parameters
    ----------
    max_items:
        Maximum number of entries (defaults to ``HALL_MAX_ITEMS`` from config).
    """

    def __init__(self, max_items: int = 20) -> None:
        if max_items <= 0:
            raise ValueError(f"max_items must be positive, got {max_items}")
        self._max_items = max_items
        self._entries: deque[HallEntry] = deque()

    def add(self, problem: str, advice: str) -> bool:
        """Add an entry to the Hall of Fame.

        The entry is rejected if *advice* triggers the output safety filter,
        or if *problem* triggers the input safety filter, or if the Hall is
        full.

        Returns
        -------
        ``True`` if the entry was added, ``False`` if it was rejected.
            """
        from web.app.safety import check_output
        if check_output(advice):
            return False

        from web.app.safety import check_input as _check_input
        result = _check_input(problem)
        if result is not None:
            return False

        # Reject if Hall is full
        if len(self._entries) >= self._max_items:
            return False

        # Cap problem/advice lengths
        problem_capped = problem[:MAX_INT]
        advice_capped = advice[:MAX_INT]

        self._entries.append(HallEntry(problem_capped, advice_capped))
        return True

    def get_recent(self, n: int = 0) -> list[HallEntry]:
        """Return the last *n* entries (or all if *n* is 0)."""
        if n <= 0:
            return list(self._entries)
        return list(self._entries)[-n:]

    def __len__(self) -> int:
        return len(self._entries)

    def __bool__(self) -> bool:
        return bool(self._entries)