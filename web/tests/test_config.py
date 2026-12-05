"""Tests for environment configuration loading and validation.

``PROJECT.md`` section 6.1 fixes the ten configuration variables and their
defaults. A deployment that mistypes a number must fail loudly rather than
quietly run with a different limit, so these tests cover the defaults,
overrides, and missing/invalid values.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

WEB_ROOT = Path(__file__).resolve().parents[1]
if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))

from app.config import (
    ConfigError,
    Settings,
    get_settings,
)

DEFAULTS = {
    "LLM_BASE_URL": "http://llm:8080",
    "MODEL_FILE": "SmolLM2-1.7B-Instruct-Q4_K_M.gguf",
    "MAX_INPUT_CHARS": 400,
    "MAX_NEW_TOKENS": 160,
    "TEMPERATURE": 0.8,
    "TOP_P": 0.9,
    "REPEAT_PENALTY": 1.1,
    "RATE_LIMIT_PER_MIN": 10,
    "HALL_MAX_ITEMS": 20,
    "LOG_REQUESTS": False,
}


def test_empty_environment_uses_documented_defaults() -> None:
    """Missing variables must fall back to the section 6.1 defaults."""
    settings = Settings.from_env({})

    assert settings.llm_base_url == DEFAULTS["LLM_BASE_URL"]
    assert settings.model_file == DEFAULTS["MODEL_FILE"]
    assert settings.max_input_chars == DEFAULTS["MAX_INPUT_CHARS"]
    assert settings.max_new_tokens == DEFAULTS["MAX_NEW_TOKENS"]
    assert settings.temperature == DEFAULTS["TEMPERATURE"]
    assert settings.top_p == DEFAULTS["TOP_P"]
    assert settings.repeat_penalty == DEFAULTS["REPEAT_PENALTY"]
    assert settings.rate_limit_per_min == DEFAULTS["RATE_LIMIT_PER_MIN"]
    assert settings.hall_max_items == DEFAULTS["HALL_MAX_ITEMS"]
    assert settings.log_requests is DEFAULTS["LOG_REQUESTS"]


def test_environment_overrides_are_parsed_and_typed() -> None:
    """Every variable must be read, parsed, and normalised."""
    settings = Settings.from_env(
        {
            "LLM_BASE_URL": "http://localhost:8081/",
            "MODEL_FILE": "tiny.gguf",
            "MAX_INPUT_CHARS": "120",
            "MAX_NEW_TOKENS": "64",
            "TEMPERATURE": "0.5",
            "TOP_P": "0.75",
            "REPEAT_PENALTY": "1.0",
            "RATE_LIMIT_PER_MIN": "3",
            "HALL_MAX_ITEMS": "7",
            "LOG_REQUESTS": "true",
        }
    )

    assert settings.llm_base_url == "http://localhost:8081"
    assert settings.model_file == "tiny.gguf"
    assert settings.max_input_chars == 120
    assert settings.max_new_tokens == 64
    assert settings.temperature == 0.5
    assert settings.top_p == 0.75
    assert settings.repeat_penalty == 1.0
    assert settings.rate_limit_per_min == 3
    assert settings.hall_max_items == 7
    assert settings.log_requests is True


@pytest.mark.parametrize("raw", ["1", "true", "TRUE", "yes", "on"])
def test_boolean_true_spellings_are_accepted(raw: str) -> None:
    """Common true spellings must enable request logging."""
    settings = Settings.from_env({"LOG_REQUESTS": raw})

    assert settings.log_requests is True


@pytest.mark.parametrize("raw", ["0", "false", "FALSE", "no", "off"])
def test_boolean_false_spellings_are_accepted(raw: str) -> None:
    """Common false spellings must disable request logging."""
    settings = Settings.from_env({"LOG_REQUESTS": raw})

    assert settings.log_requests is False


@pytest.mark.parametrize(
    "name",
    [
        "MAX_INPUT_CHARS",
        "MAX_NEW_TOKENS",
        "RATE_LIMIT_PER_MIN",
        "HALL_MAX_ITEMS",
    ],
)
def test_integer_variables_reject_non_numbers(name: str) -> None:
    """A non-numeric integer variable must raise a clear error."""
    with pytest.raises(ConfigError, match=name):
        Settings.from_env({name: "lots"})


@pytest.mark.parametrize(
    "name",
    [
        "MAX_INPUT_CHARS",
        "MAX_NEW_TOKENS",
        "RATE_LIMIT_PER_MIN",
        "HALL_MAX_ITEMS",
    ],
)
@pytest.mark.parametrize("raw", ["0", "-5"])
def test_integer_variables_reject_non_positive_values(name: str, raw: str) -> None:
    """Limits must be positive, so zero and negatives fail loudly."""
    with pytest.raises(ConfigError, match=name):
        Settings.from_env({name: raw})


@pytest.mark.parametrize(
    "name,raw",
    [
        ("TEMPERATURE", "hot"),
        ("TEMPERATURE", "-0.1"),
        ("TEMPERATURE", "2.1"),
        ("TEMPERATURE", "nan"),
        ("TEMPERATURE", "inf"),
        ("TOP_P", "1.5"),
        ("TOP_P", "0"),
        ("TOP_P", "-0.2"),
        ("REPEAT_PENALTY", "0"),
        ("REPEAT_PENALTY", "-1"),
        ("REPEAT_PENALTY", "not-a-number"),
    ],
)
def test_float_variables_reject_out_of_range_values(name: str, raw: str) -> None:
    """Sampling parameters must be finite and within their valid ranges."""
    with pytest.raises(ConfigError, match=name):
        Settings.from_env({name: raw})


def test_invalid_boolean_is_rejected() -> None:
    """Unrecognised boolean spellings must not silently default."""
    with pytest.raises(ConfigError, match="LOG_REQUESTS"):
        Settings.from_env({"LOG_REQUESTS": "maybe"})


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "ftp://llm:8080", "llm:8080", "http://"],
)
def test_invalid_base_url_is_rejected(raw: str) -> None:
    """The LLM URL must be a non-empty absolute http(s) URL."""
    with pytest.raises(ConfigError, match="LLM_BASE_URL"):
        Settings.from_env({"LLM_BASE_URL": raw})


def test_empty_model_file_is_rejected() -> None:
    """An empty model filename must fail rather than produce a broken path."""
    with pytest.raises(ConfigError, match="MODEL_FILE"):
        Settings.from_env({"MODEL_FILE": "  "})


def test_get_settings_reads_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The cached accessor must build settings from ``os.environ`` once."""
    monkeypatch.setenv("MAX_INPUT_CHARS", "123")
    get_settings.cache_clear()
    try:
        assert get_settings().max_input_chars == 123
    finally:
        get_settings.cache_clear()
