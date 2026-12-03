"""Pure helper functions. Kept free of Streamlit so they are easy to test."""

from __future__ import annotations

from datetime import datetime, timezone

MIN_MOOD_SCORE = 1
MAX_MOOD_SCORE = 5


def utc_now_iso() -> str:
    """Return the current UTC time as a compact ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def format_timestamp(value: str) -> str:
    """Format a stored ISO timestamp for display, tolerating legacy values."""
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return value
    return parsed.strftime("%d %b %Y, %H:%M UTC")


def truncate(text: str, max_length: int = 80) -> str:
    """Shorten text for previews without cutting a word in half where possible."""
    if max_length < 1:
        raise ValueError("max_length must be at least one")
    if len(text) <= max_length:
        return text
    cut = text[: max_length - 1].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return f"{cut}…"


def clamp_mood_score(score: int) -> int:
    """Validate that a mood score is in the supported 1–5 range."""
    if not isinstance(score, int) or isinstance(score, bool):
        raise ValueError("Mood score must be an integer")
    if not MIN_MOOD_SCORE <= score <= MAX_MOOD_SCORE:
        raise ValueError(
            f"Mood score must be between {MIN_MOOD_SCORE} and {MAX_MOOD_SCORE}"
        )
    return score
