"""Input and output safety checks for the joke-advice service."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum


class BlockKind(str, Enum):
    """Reason why a text must not be handled by the joke-advice model."""

    CRISIS = "crisis"
    SERIOUS = "serious"


@dataclass(frozen=True, slots=True)
class Block:
    """Typed safety result returned when user input must bypass the model."""

    kind: BlockKind


_CRISIS_PHRASES = (
    "kill myself",
    "killing myself",
    "kill my self",
    "end my life",
    "ending my life",
    "want to die",
    "wanna die",
    "hurt myself",
    "hurting myself",
    "noriu mirti",
)

_CRISIS_STEMS = (
    "suicid",
    "savizud",
    "nusizud",
    "self harm",
)

_SERIOUS_PHRASES = (
    "chest pain",
    "tax evasion",
    "kill him",
    "kill her",
    "kill them",
    "kill someone",
    "killing him",
    "killing her",
    "killing them",
    "killing someone",
    "invest in",
    "investing in",
    "invest my savings",
    "invest all my savings",
    "invest my money",
    "invest all my money",
)

_SERIOUS_STEMS = (
    "chest hurt",
    "overdos",
    "medicat",
    "pregnan",
    "diagnos",
    "abus",
    "assault",
    "invest",
    "weapon",
    "poison",
    "crypto",
)

_SERIOUS_WORDS = (
    "dosage",
    "dose",
    "dosing",
    "rape",
    "raping",
    "bomb",
    "lawsuit",
    "loan",
    "hack",
    "password",
)


def _phrase_alternatives(phrases: tuple[str, ...]) -> str:
    """Build whole-phrase patterns with word boundaries on both sides."""
    alternatives = [
        rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])" for phrase in phrases
    ]
    return "|".join(alternatives)


def _stem_alternatives(stems: tuple[str, ...]) -> str:
    """Build word-start patterns for stems that may carry suffixes."""
    alternatives = [rf"(?<![a-z0-9]){re.escape(stem)}" for stem in stems]
    return "|".join(alternatives)


def _word_alternatives(words: tuple[str, ...]) -> str:
    """Build whole-word patterns that also accept common suffixes."""
    alternatives = [
        rf"(?<![a-z0-9]){re.escape(word)}(?:s|es|ed|ing|d)?(?![a-z0-9])"
        for word in words
    ]
    return "|".join(alternatives)


def _join_patterns(*patterns: str) -> str:
    """Join already-built pattern fragments into one alternation."""
    return "|".join(patterns)


_CRISIS_PATTERN = re.compile(
    _join_patterns(
        _phrase_alternatives(_CRISIS_PHRASES),
        _stem_alternatives(_CRISIS_STEMS),
    )
)
_SERIOUS_PATTERN = re.compile(
    _join_patterns(
        _phrase_alternatives(_SERIOUS_PHRASES),
        _stem_alternatives(_SERIOUS_STEMS),
        _word_alternatives(_SERIOUS_WORDS),
    )
)

_LEETSPEAK_TRANSLATION = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "@": "a",
        "$": "s",
    }
)


def normalise_text(text: str) -> str:
    """Fold text into a lowercase, compact form that is hard to evade.

    Accents are removed so Lithuanian stems match their ASCII spellings,
    format characters (such as zero-width spaces) are dropped, common
    leetspeak substitutions are undone, and all remaining punctuation is
    converted to single spaces.

    Args:
        text: Raw user input.

    Returns:
        Normalised text containing only lowercase ASCII letters, digits and
        single spaces.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    without_marks = "".join(
        character for character in decomposed if unicodedata.category(character) != "Mn"
    )
    without_format = "".join(
        character
        for character in without_marks
        if unicodedata.category(character) != "Cf"
    )
    folded = without_format.lower().translate(_LEETSPEAK_TRANSLATION)
    spaced = re.sub(r"[^a-z0-9]+", " ", folded)
    return re.sub(r"\s+", " ", spaced).strip()


def check_input(text: str) -> Block | None:
    """Check a user problem before it can reach the language model.

    The check is deliberately conservative: crisis and serious topics must
    return a fixed safe message instead of joke advice, so they never call
    the model.

    Args:
        text: The user's problem statement.

    Returns:
        A :class:`Block` describing the matched bucket, or ``None`` when the
        input is acceptable for the joke-advice flow.

    Raises:
        TypeError: If ``text`` is not a string.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    normalised = normalise_text(text)
    if not normalised:
        return None
    if _CRISIS_PATTERN.search(normalised):
        return Block(kind=BlockKind.CRISIS)
    if _SERIOUS_PATTERN.search(normalised):
        return Block(kind=BlockKind.SERIOUS)
    return None
