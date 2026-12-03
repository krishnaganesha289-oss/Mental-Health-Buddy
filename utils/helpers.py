"""Pure helper functions. Kept free of Streamlit so they are easy to test."""

from __future__ import annotations

from datetime import date, datetime, timezone

MIN_MOOD_SCORE = 1
MAX_MOOD_SCORE = 10
MIN_STRESS_LEVEL = 1
MAX_STRESS_LEVEL = 10
MIN_SLEEP_QUALITY = 1
MAX_SLEEP_QUALITY = 5
MIN_SLEEP_HOURS = 0.0
MAX_SLEEP_HOURS = 24.0


def utc_now_iso() -> str:
    """Return the current UTC time as a compact ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def utc_today_iso() -> str:
    """Return today's UTC calendar date as ``YYYY-MM-DD``."""
    return datetime.now(timezone.utc).date().isoformat()


def format_timestamp(value: str) -> str:
    """Format a stored ISO timestamp for display, tolerating legacy values."""
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return value
    return parsed.strftime("%d %b %Y, %H:%M UTC")


def format_date(value: str) -> str:
    """Format a stored ``YYYY-MM-DD`` date for display."""
    try:
        return date.fromisoformat(value).strftime("%d %b %Y")
    except (TypeError, ValueError):
        return value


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


def _validate_int_range(value: int, minimum: int, maximum: int, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{label} must be an integer")
    if not minimum <= value <= maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum}")
    return value


def clamp_mood_score(score: int) -> int:
    """Validate that a mood score is in the supported 1–10 range."""
    return _validate_int_range(score, MIN_MOOD_SCORE, MAX_MOOD_SCORE, "Mood score")


def clamp_stress_level(level: int | None) -> int | None:
    """Validate an optional stress rating from 1 to 10."""
    if level is None:
        return None
    return _validate_int_range(
        level, MIN_STRESS_LEVEL, MAX_STRESS_LEVEL, "Stress level"
    )


def clamp_sleep_quality(quality: int | None) -> int | None:
    """Validate an optional sleep-quality rating from 1 to 5."""
    if quality is None:
        return None
    return _validate_int_range(
        quality, MIN_SLEEP_QUALITY, MAX_SLEEP_QUALITY, "Sleep quality"
    )


def validate_sleep_hours(hours: float | None) -> float | None:
    """Validate optional sleep duration in hours (0–24)."""
    if hours is None:
        return None
    if isinstance(hours, bool) or not isinstance(hours, (int, float)):
        raise ValueError("Sleep hours must be a number")
    value = float(hours)
    if not MIN_SLEEP_HOURS <= value <= MAX_SLEEP_HOURS:
        raise ValueError(
            f"Sleep hours must be between {MIN_SLEEP_HOURS:g} and {MAX_SLEEP_HOURS:g}"
        )
    return value


def validate_entry_date(value: str | date | None) -> str:
    """Return a validated ``YYYY-MM-DD`` date; default to today when missing."""
    if value is None:
        return utc_today_iso()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str):
        raise ValueError("Date must be a YYYY-MM-DD string")
    try:
        return date.fromisoformat(value.strip()).isoformat()
    except ValueError as exc:
        raise ValueError("Date must use the YYYY-MM-DD format") from exc
