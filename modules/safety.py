"""Deterministic safety screening.

This runs before any model call. When crisis language is detected we do not
ask the model to generate a reply; we return a fixed, caring response with
human support resources. This module never logs the user's raw words.
"""

from __future__ import annotations

import re

CRISIS_PATTERNS: tuple[str, ...] = (
    r"\bsuicid(?:e|al)\b",
    r"\bkill myself\b",
    r"\bend my life\b",
    r"\btake my (?:own )?life\b",
    r"\bself[-\s]?harm\b",
    r"\bhurt myself\b",
    r"\bno (?:reason|point) (?:in )?(?:living|to live)\b",
    r"\bdon'?t want to (?:live|be here|be alive)\b",
    r"\bdo not want to (?:live|be here|be alive)\b",
    r"\boverdos(?:e|ing)\b",
)

_COMPILED = tuple(re.compile(pattern, re.IGNORECASE) for pattern in CRISIS_PATTERNS)

CRISIS_RESPONSE = (
    "I'm really sorry you're going through this, and I'm glad you told me. "
    "I'm an AI wellness companion, not an emergency service, and I can't keep "
    "you safe on my own — please reach out to a real person right now.\n\n"
    "If you may be in immediate danger, call your local emergency number "
    "(911 in the US and Canada, 999 in the UK, 112 in the EU).\n\n"
    "In the US or Canada, call or text **988** for the Suicide & Crisis Lifeline. "
    "Elsewhere, please find a free, confidential helpline at "
    "**findahelpline.com**.\n\n"
    "If you can, tell someone nearby how you're feeling, or ask them to stay "
    "with you while you contact support. You deserve care from a human here."
)


def detect_crisis(text: str) -> bool:
    """Return True when text contains language that must bypass the LLM."""
    return any(pattern.search(text) for pattern in _COMPILED)


def crisis_response() -> str:
    """Return the fixed support message shown for crisis-language input."""
    return CRISIS_RESPONSE
