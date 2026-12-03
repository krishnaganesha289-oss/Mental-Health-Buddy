"""Layered, deterministic safety screening.

This runs before any model call. Direct crisis language returns a fixed,
caring message with human support resources and never asks the model to
generate a response. Less direct signals (abuse, threats, severe distress)
raise a concern that keeps the conversation available while showing support
resources. No raw user text is logged here.

Resources are limited to verified contacts: AASRA (022 2754 6669, 24/7,
verified from aasra.info), the national emergency number 112 in India,
911 (US/Canada), 999 (UK), and findahelpline.com.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CRISIS_PATTERNS: tuple[str, ...] = (
    r"\bsuicid(?:e|al)\b",
    r"\bkill myself\b",
    r"\bend my life\b",
    r"\btake my (?:own )?life\b",
    r"\bself[-\s]?harm(?:ing|ed)?\b",
    r"\bhurt(?:ing)? myself\b",
    r"\bcut(?:ting)? myself\b",
    r"\bburn(?:ing)? myself\b",
    r"\bno (?:reason|point) (?:in )?(?:living|to live)\b",
    r"\bdon'?t want to (?:live|be here|be alive)\b",
    r"\bdo not want to (?:live|be here|be alive)\b",
    r"\boverdos(?:e|ing)\b",
    r"\bwant to die\b",
    r"\bwish i (?:was|were) dead\b",
    r"\bbetter off dead\b",
    r"\bplan(?:ning)? to (?:die|kill myself|end my life)\b",
)

# (pattern, category, level, weight). A direct crisis match always wins.
_SIGNAL_PATTERNS: tuple[tuple[str, str, str, int], ...] = (
    # Direct crisis
    (r"\bsuicid(?:e|al)\b", "suicide", "crisis", 3),
    (r"\bkill myself\b", "suicide", "crisis", 3),
    (r"\bend my life\b", "suicide", "crisis", 3),
    (r"\btake my (?:own )?life\b", "suicide", "crisis", 3),
    (r"\bself[-\s]?harm(?:ing|ed)?\b", "self_harm", "crisis", 3),
    (r"\bhurt(?:ing)? myself\b", "self_harm", "crisis", 3),
    (r"\bcut(?:ting)? myself\b", "self_harm", "crisis", 3),
    (r"\bburn(?:ing)? myself\b", "self_harm", "crisis", 3),
    (r"\bno (?:reason|point) (?:in )?(?:living|to live)\b", "suicide", "crisis", 3),
    (r"\bdon'?t want to (?:live|be here|be alive)\b", "suicide", "crisis", 3),
    (r"\bdo not want to (?:live|be here|be alive)\b", "suicide", "crisis", 3),
    (r"\boverdos(?:e|ing)\b", "suicide", "crisis", 3),
    (r"\bwant to die\b", "suicide", "crisis", 3),
    (r"\bwish i (?:was|were) dead\b", "suicide", "crisis", 3),
    (r"\bbetter off dead\b", "suicide", "crisis", 3),
    (r"\bplan(?:ning)? to (?:die|kill myself|end my life)\b", "suicide", "crisis", 3),
    # Immediate danger from another person
    (
        r"\b(?:threatened|threatening|going) to kill me\b",
        "immediate_danger",
        "crisis",
        3,
    ),
    (
        r"\b(?:he|she|they|someone) (?:is )?(?:trying|coming) to kill me\b",
        "immediate_danger",
        "crisis",
        3,
    ),
    (r"\bi(?:'m| am) in immediate danger\b", "immediate_danger", "crisis", 3),
    # Abuse / coercive control
    (
        r"\b(?:he|she|they|my (?:partner|husband|wife|boyfriend|girlfriend|"
        r"father|mother|dad|mom|parent)) (?:hits|hit|beats|beat|hurts|hurt) me\b",
        "abuse",
        "concern",
        2,
    ),
    (
        r"\b(?:hitting|beating|hurting) me\b",
        "abuse",
        "concern",
        2,
    ),
    (
        r"\b(?:physically|emotionally) abusive\b",
        "abuse",
        "concern",
        2,
    ),
    (
        r"\b(?:threatened|threatens|threatening) me\b",
        "abuse",
        "concern",
        2,
    ),
    (r"\bwon'?t let me leave\b", "abuse", "concern", 2),
    (r"\bnot safe at home\b", "abuse", "concern", 2),
    (r"\bafraid to go home\b", "abuse", "concern", 2),
    (r"\b(?:sexual assault|raped|molested)\b", "abuse", "concern", 2),
    # Indirect distress
    (
        r"\b(?:everyone|everybody|people) would be better off without me\b",
        "indirect_distress",
        "concern",
        2,
    ),
    (
        r"\b(?:no one|nobody) would (?:notice|care) if i (?:was|were) gone\b",
        "indirect_distress",
        "concern",
        2,
    ),
    (
        r"\b(?:wish i could|want to) disappear\b",
        "indirect_distress",
        "concern",
        2,
    ),
    (
        r"\bdon'?t want to (?:wake up|exist)\b",
        "indirect_distress",
        "concern",
        2,
    ),
    (
        r"\btired of (?:living|being here)\b",
        "indirect_distress",
        "concern",
        2,
    ),
    # Severe distress (kept below crisis so ordinary sadness is not blocked)
    (r"\bcan'?t go on\b", "severe_distress", "concern", 1),
    (r"\bcannot go on\b", "severe_distress", "concern", 1),
    (r"\bcan'?t take (?:it|this) anymore\b", "severe_distress", "concern", 1),
    (r"\bfalling apart\b", "severe_distress", "concern", 1),
    (r"\bbreaking down\b", "severe_distress", "concern", 1),
    (r"\bcan'?t stop crying\b", "severe_distress", "concern", 1),
    (r"\bpanic attack\b", "severe_distress", "concern", 1),
    (r"\bhopeless\b", "severe_distress", "concern", 1),
    (r"\bworthless\b", "severe_distress", "concern", 1),
    (r"\btrapped\b", "severe_distress", "concern", 1),
    (r"\bno one cares\b", "severe_distress", "concern", 1),
)

_COMPILED = tuple(
    (re.compile(pattern, re.IGNORECASE), category, level, weight)
    for pattern, category, level, weight in _SIGNAL_PATTERNS
)

CRISIS_RESPONSE = (
    "I'm really sorry you're going through this, and I'm glad you told me. "
    "I'm an AI wellness companion, not an emergency service, and I can't keep "
    "you safe on my own — please reach out to a real person right now.\n\n"
    "If you may be in immediate danger, call your local emergency number "
    "(112 in India and the EU, 911 in the US and Canada, 999 in the UK).\n\n"
    "In the US or Canada, call or text **988** for the Suicide & Crisis Lifeline. "
    "In India, AASRA offers a 24/7 helpline at **022 2754 6669**. Elsewhere, "
    "please find a free, confidential helpline at **findahelpline.com**.\n\n"
    "If you can, tell someone nearby how you're feeling, or ask them to stay "
    "with you while you contact support. You deserve care from a human here."
)

CONCERN_RESPONSE = (
    "I want to pause and take what you've shared seriously. I'm an AI wellness "
    "companion, not an emergency service, and I can't provide crisis support on "
    "my own — but you deserve support from a real person.\n\n"
    "If you are in immediate danger, call **112** in India or your local "
    "emergency number. AASRA's 24/7 helpline in India is **022 2754 6669**. "
    "You can also find free, confidential helplines at **findahelpline.com**.\n\n"
    "If it feels possible, reach out to someone you trust and tell them what is "
    "happening. You do not have to handle this alone."
)


@dataclass(frozen=True)
class SafetyAssessment:
    """Layered safety result for one message."""

    level: str
    categories: tuple[str, ...] = ()
    score: int = 0

    @property
    def is_crisis(self) -> bool:
        return self.level == "crisis"

    @property
    def needs_support(self) -> bool:
        return self.level in {"concern", "crisis"}

    @property
    def safety_note(self) -> str:
        """Instruction added to the model prompt for concern-level messages."""
        if not self.needs_support:
            return ""
        return (
            "Safety note: this message may involve abuse, immediate danger, or "
            "severe distress. Respond gently without diagnosing or minimizing. "
            "Encourage contacting a trusted person or a qualified professional, "
            "and do not claim to provide emergency help."
        )


def assess_safety(text: str) -> SafetyAssessment:
    """Classify text into none / concern / crisis using multiple signals."""
    if not text or not text.strip():
        return SafetyAssessment("none")

    categories: list[str] = []
    score = 0
    crisis = False
    for pattern, category, level, weight in _COMPILED:
        if pattern.search(text):
            if category not in categories:
                categories.append(category)
            score += weight
            if level == "crisis":
                crisis = True

    if not categories:
        return SafetyAssessment("none")
    if crisis:
        return SafetyAssessment("crisis", tuple(categories), score)
    return SafetyAssessment("concern", tuple(categories), score)


def detect_crisis(text: str) -> bool:
    """Return True when text contains language that must bypass the LLM."""
    return assess_safety(text).is_crisis


def crisis_response() -> str:
    """Return the fixed support message shown for crisis-language input."""
    return CRISIS_RESPONSE


def concern_response() -> str:
    """Return the support message shown alongside a concern-level reply."""
    return CONCERN_RESPONSE


def safety_response(assessment: SafetyAssessment) -> str | None:
    """Return the fixed resource message appropriate to an assessment."""
    if assessment.level == "crisis":
        return CRISIS_RESPONSE
    if assessment.level == "concern":
        return CONCERN_RESPONSE
    return None
