"""Validated environment configuration for the Problem Solver application.

Reads the ten settings documented in ``PROJECT.md`` section 6.1 (the same names
as ``.env.example``) once per process. Missing variables fall back to the
documented defaults; present but malformed values raise :class:`ConfigError`
immediately so a bad deployment fails loudly instead of silently running with
the wrong limits.
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlparse

DEFAULT_LLM_BASE_URL = "http://llm:8080"
DEFAULT_MODEL_FILE = "SmolLM2-1.7B-Instruct-Q4_K_M.gguf"
DEFAULT_MAX_INPUT_CHARS = 400
DEFAULT_MAX_NEW_TOKENS = 160
DEFAULT_TEMPERATURE = 0.8
DEFAULT_TOP_P = 0.9
DEFAULT_REPEAT_PENALTY = 1.1
DEFAULT_RATE_LIMIT_PER_MIN = 10
DEFAULT_HALL_MAX_ITEMS = 20
DEFAULT_LOG_REQUESTS = False

_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES = frozenset({"0", "false", "no", "off"})


class ConfigError(ValueError):
    """Raised when a configuration variable is empty or malformed."""


def _read_string(environ: Mapping[str, str], name: str, default: str) -> str:
    """Return a non-empty, stripped string value or ``default`` when absent."""
    raw = environ.get(name)
    if raw is None:
        return default
    value = raw.strip()
    if not value:
        raise ConfigError(f"{name} must not be empty")
    return value


def _read_int(
    environ: Mapping[str, str], name: str, default: int, *, minimum: int = 1
) -> int:
    """Return an integer value greater than or equal to ``minimum``."""
    raw = environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got {value}")
    return value


def _read_float(
    environ: Mapping[str, str],
    name: str,
    default: float,
    *,
    low: float,
    high: float | None = None,
    low_inclusive: bool = True,
) -> float:
    """Return a finite float within the given bounds."""
    raw = environ.get(name)
    if raw is None:
        return default
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from exc
    if not math.isfinite(value):
        raise ConfigError(f"{name} must be a finite number, got {raw!r}")
    low_ok = value >= low if low_inclusive else value > low
    high_ok = high is None or value <= high
    if not (low_ok and high_ok):
        lower = f">= {low}" if low_inclusive else f"> {low}"
        bounds = lower if high is None else f"{lower} and <= {high}"
        raise ConfigError(f"{name} must be {bounds}, got {value}")
    return value


def _read_bool(environ: Mapping[str, str], name: str, default: bool) -> bool:
    """Return a boolean parsed from common true/false spellings."""
    raw = environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ConfigError(f"{name} must be a boolean (true/false), got {raw!r}")


def _read_url(environ: Mapping[str, str], name: str, default: str) -> str:
    """Return a normalised http(s) URL without a trailing slash."""
    value = _read_string(environ, name, default).rstrip("/")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError(f"{name} must be an http(s) URL, got {value!r}")
    return value


@dataclass(frozen=True)
class Settings:
    """Immutable, validated application configuration."""

    llm_base_url: str = DEFAULT_LLM_BASE_URL
    model_file: str = DEFAULT_MODEL_FILE
    max_input_chars: int = DEFAULT_MAX_INPUT_CHARS
    max_new_tokens: int = DEFAULT_MAX_NEW_TOKENS
    temperature: float = DEFAULT_TEMPERATURE
    top_p: float = DEFAULT_TOP_P
    repeat_penalty: float = DEFAULT_REPEAT_PENALTY
    rate_limit_per_min: int = DEFAULT_RATE_LIMIT_PER_MIN
    hall_max_items: int = DEFAULT_HALL_MAX_ITEMS
    log_requests: bool = DEFAULT_LOG_REQUESTS

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """Build settings from environment variables.

        Args:
            environ: Mapping to read. Defaults to :data:`os.environ`.

        Returns:
            A validated, frozen :class:`Settings` instance.

        Raises:
            ConfigError: If a supplied value is empty or malformed.
        """
        source = os.environ if environ is None else environ
        return cls(
            llm_base_url=_read_url(source, "LLM_BASE_URL", DEFAULT_LLM_BASE_URL),
            model_file=_read_string(source, "MODEL_FILE", DEFAULT_MODEL_FILE),
            max_input_chars=_read_int(
                source, "MAX_INPUT_CHARS", DEFAULT_MAX_INPUT_CHARS
            ),
            max_new_tokens=_read_int(source, "MAX_NEW_TOKENS", DEFAULT_MAX_NEW_TOKENS),
            temperature=_read_float(
                source,
                "TEMPERATURE",
                DEFAULT_TEMPERATURE,
                low=0.0,
                high=2.0,
            ),
            top_p=_read_float(
                source,
                "TOP_P",
                DEFAULT_TOP_P,
                low=0.0,
                high=1.0,
                low_inclusive=False,
            ),
            repeat_penalty=_read_float(
                source,
                "REPEAT_PENALTY",
                DEFAULT_REPEAT_PENALTY,
                low=0.0,
                low_inclusive=False,
            ),
            rate_limit_per_min=_read_int(
                source, "RATE_LIMIT_PER_MIN", DEFAULT_RATE_LIMIT_PER_MIN
            ),
            hall_max_items=_read_int(source, "HALL_MAX_ITEMS", DEFAULT_HALL_MAX_ITEMS),
            log_requests=_read_bool(source, "LOG_REQUESTS", DEFAULT_LOG_REQUESTS),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, built from ``os.environ`` once."""
    return Settings.from_env()
