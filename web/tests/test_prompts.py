"""Tests for prompt construction and validation.

The prompt builder in ``app.prompts`` is an original feature (``PROJECT.md``
section 6.5): a strict output format, two harmless few-shot exchanges and a
selectable persona/chaos combination keep a small model on the rails. These
tests pin the shape of the messages and the fail-loud behaviour for unknown
options.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

WEB_ROOT = Path(__file__).resolve().parents[1]
if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))

from app.prompts import (
    CHAOS_LEVELS,
    DEFAULT_PERSONA,
    FEW_SHOT,
    PERSONAS,
    RULES,
    build_messages,
)

EXPECTED_ROLES = ["system", "user", "assistant", "user", "assistant", "user"]


def test_build_messages_returns_system_few_shot_then_user() -> None:
    """The message list is ``[system, (few-shot pairs...), user]``."""
    messages = build_messages("my toast is burnt")

    assert [message["role"] for message in messages] == EXPECTED_ROLES
    assert messages[0]["role"] == "system"
    assert messages[-1] == {"role": "user", "content": "my toast is burnt"}


def test_few_shot_exchanges_are_included_in_order() -> None:
    """Every few-shot example appears as a user/assistant pair before the problem."""
    messages = build_messages("a brand new problem")
    pairs = list(zip(messages[1:-1:2], messages[2:-1:2], strict=True))

    assert len(pairs) == len(FEW_SHOT)
    for (example_problem, example_answer), (user, assistant) in zip(
        FEW_SHOT, pairs, strict=True
    ):
        assert user == {"role": "user", "content": example_problem}
        assert assistant == {"role": "assistant", "content": example_answer}


@pytest.mark.parametrize("persona", PERSONAS)
def test_system_prompt_contains_the_selected_persona(persona: str) -> None:
    """The chosen persona name and description are in the system message."""
    system = build_messages("my toast is burnt", persona=persona)[0]["content"]

    assert persona in system
    assert PERSONAS[persona] in system


@pytest.mark.parametrize("chaos", CHAOS_LEVELS)
def test_system_prompt_contains_the_selected_chaos_level(chaos: int) -> None:
    """The chosen chaos number and description are in the system message."""
    system = build_messages("my toast is burnt", chaos=chaos)[0]["content"]

    assert f"Chaos level {chaos}" in system
    assert CHAOS_LEVELS[chaos] in system


def test_system_prompt_contains_the_rules_and_output_format() -> None:
    """The always-on rules block, including the exact output format, is present."""
    system = build_messages("my toast is burnt")[0]["content"]

    assert RULES in system
    for required in (
        "funny and obviously silly",
        "Never suggest anything dangerous",
        "under about 110 words",
        "<one sentence>",
        "Step-by-step plan:",
    ):
        assert required in system


def test_system_prompt_does_not_include_confidence() -> None:
    """The response format does not ask the model for a confidence line."""
    system = build_messages("my toast is burnt")[0]["content"]

    assert "Confidence: 100%" not in system


def test_default_persona_and_chaos_are_applied_when_omitted() -> None:
    """Calling without options uses the documented defaults."""
    system = build_messages("my toast is burnt")[0]["content"]

    assert f"Persona: {DEFAULT_PERSONA}" in system
    assert "Chaos level 2" in system


def test_few_shot_answers_do_not_include_terrible_advice_prefix() -> None:
    """Few-shot answers establish the prefix-free response format."""
    assert all("Terrible advice:" not in answer for _, answer in FEW_SHOT)


def test_few_shot_answers_do_not_include_confidence() -> None:
    """Few-shot answers establish the confidence-free response format."""
    assert all("Confidence: 100%" not in answer for _, answer in FEW_SHOT)


def test_prompt_stays_well_under_the_token_budget() -> None:
    """The full prompt stays well under the ~1,000 token limit from the spec."""
    total_chars = sum(len(message["content"]) for message in build_messages("hello"))

    assert total_chars / 4 < 1000


def test_unknown_persona_raises_a_clear_error() -> None:
    """An unknown persona fails loudly and lists the supported options."""
    with pytest.raises(ValueError) as error:
        build_messages("my toast is burnt", persona="Nope")

    message = str(error.value)
    assert "Nope" in message
    for persona in PERSONAS:
        assert persona in message


@pytest.mark.parametrize("chaos", [0, 4, "2"])
def test_unknown_chaos_raises_a_clear_error(chaos: object) -> None:
    """An unknown or mistyped chaos level fails loudly instead of defaulting."""
    with pytest.raises(ValueError) as error:
        build_messages("my toast is burnt", chaos=chaos)  # type: ignore[arg-type]

    message = str(error.value)
    assert repr(chaos) in message
    for level in CHAOS_LEVELS:
        assert str(level) in message
