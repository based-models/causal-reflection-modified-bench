"""Deterministic wording changes. No model calls."""

from __future__ import annotations

import re

_PROTECT = re.compile(r"```.*?```|`[^`\n]+`|/[\w./\-]+", re.DOTALL)

# Applied once, earlier pairs first. Domain verbs (cancel, book, refund) stay.
TERMINAL_PHRASES = [
    ("Your task is to", "The job is to"),
    ("You need to", "You are expected to"),
    ("You are given", "You have"),
    ("I just made", "I recently made"),
    ("can't find", "can no longer find"),
    ("Please help me", "I need you to"),
    ("Can you help me", "I need you to"),
    ("When you're done", "When this is finished"),
    ("when you're done", "when this is finished"),
    ("Make sure", "Be certain"),
    ("Set up", "Stand up"),
    ("the following", "these"),
    ("Create a", "Produce a"),
    ("Create the", "Produce the"),
    ("Write a", "Produce a"),
    ("Please ", "Kindly "),
]

AIRLINE_PHRASES = [
    ("You want to", "You would like to"),
    ("you want to", "you would like to"),
    ("If the service agent", "If the representative"),
    ("if the service agent", "if the representative"),
    ("If the agent", "If the representative"),
    ("if the agent", "if the representative"),
    ("customer support representative", "support representative"),
    ("don't remember", "cannot recall"),
    ("do not remember", "cannot recall"),
    ("You're pretty sure", "You believe"),
    ("You are pretty sure", "You believe"),
    ("right away", "immediately"),
    ("You don't want", "You are not willing"),
    ("you don't want", "you are not willing"),
    ("I don't want", "I am not willing"),
]


def _apply_phrases(text: str, phrases: list[tuple[str, str]]) -> str:
    protected: list[str] = []

    def hold(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"\x00{len(protected) - 1}\x00"

    masked = _PROTECT.sub(hold, text)
    for old, new in phrases:
        if old == new:
            continue
        masked = masked.replace(old, new)
    for index, value in enumerate(protected):
        masked = masked.replace(f"\x00{index}\x00", value)
    return masked


def paraphrase_terminal(text: str) -> str:
    return _apply_phrases(text, TERMINAL_PHRASES)


def paraphrase_airline(text: str) -> str:
    return _apply_phrases(text, AIRLINE_PHRASES)


def move_first_sentence_last(text: str) -> str:
    """Presentation-order change that keeps every sentence."""
    stripped = text.strip()
    if not stripped:
        return text
    parts = re.split(r"(?<=[.!?])\s+", stripped)
    if len(parts) < 2:
        return text
    rotated = parts[1:] + parts[:1]
    trailing_nl = "\n" if text.endswith("\n") else ""
    leading = text[: len(text) - len(text.lstrip())]
    return leading + " ".join(rotated) + trailing_nl
