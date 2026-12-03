"""Mood check-in business rules.

One check-in per calendar date keeps daily records clean; saving again for the
same date updates that entry. Journal text stays in the database and is never
included in the aggregate context sent to the language model.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Iterable

from database.db import Database
from modules.emotion_detector import ALL_EMOTIONS
from utils.helpers import (
    clamp_mood_score,
    clamp_sleep_quality,
    clamp_stress_level,
    utc_today_iso,
    validate_entry_date,
    validate_sleep_hours,
)

MAX_JOURNAL_LENGTH = 2000
MAX_EMOTION_TAGS = 20

MOOD_LABELS: dict[int, str] = {
    1: "1 · Very low",
    2: "2 · Low",
    3: "3 · Struggling",
    4: "4 · Unsettled",
    5: "5 · Neutral",
    6: "6 · Okay",
    7: "7 · Good",
    8: "8 · Good",
    9: "9 · Very good",
    10: "10 · Excellent",
}

STRESS_LABELS: dict[int, str] = {
    1: "1 · Very calm",
    2: "2 · Calm",
    3: "3 · Mild",
    4: "4 · Manageable",
    5: "5 · Moderate",
    6: "6 · Noticeable",
    7: "7 · High",
    8: "8 · Very high",
    9: "9 · Severe",
    10: "10 · Overwhelming",
}

SLEEP_QUALITY_LABELS: dict[int, str] = {
    1: "1 · Very poor",
    2: "2 · Poor",
    3: "3 · Fair",
    4: "4 · Good",
    5: "5 · Restful",
}

EMOTION_CHOICES: tuple[str, ...] = ALL_EMOTIONS


def mood_label(score: int) -> str:
    """Return a human-readable label for a 1–10 mood score."""
    return MOOD_LABELS[clamp_mood_score(score)]


def _normalise_emotions(emotions: Iterable[str] | str | None) -> list[str]:
    if emotions is None:
        return []
    tags = [emotions] if isinstance(emotions, str) else list(emotions)
    cleaned: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("Emotion tags must be strings")
        value = tag.strip().lower()
        if not value:
            continue
        if value not in EMOTION_CHOICES:
            raise ValueError(f"Unknown emotion tag: {value}")
        if value not in cleaned:
            cleaned.append(value)
    if len(cleaned) > MAX_EMOTION_TAGS:
        raise ValueError(f"At most {MAX_EMOTION_TAGS} emotion tags are allowed")
    return cleaned


def validate_checkin(
    score: int,
    stress_level: int | None = None,
    sleep_hours: float | None = None,
    sleep_quality: int | None = None,
    journal: str | None = "",
    emotions: Iterable[str] | str | None = None,
    entry_date: str | date | None = None,
) -> dict[str, object]:
    """Validate and normalise a complete check-in payload."""
    if journal is None:
        journal = ""
    if not isinstance(journal, str):
        raise ValueError("Journal must be text")
    note = journal.strip()
    if len(note) > MAX_JOURNAL_LENGTH:
        raise ValueError(
            f"Journal must be {MAX_JOURNAL_LENGTH} characters or fewer"
        )
    return {
        "score": clamp_mood_score(score),
        "stress_level": clamp_stress_level(stress_level),
        "sleep_hours": validate_sleep_hours(sleep_hours),
        "sleep_quality": clamp_sleep_quality(sleep_quality),
        "journal": note,
        "emotions": _normalise_emotions(emotions),
        "entry_date": validate_entry_date(entry_date),
    }


def _persist(
    db: Database, mood_id: int | None, payload: dict[str, object]
) -> int:
    kwargs = {
        "stress_level": payload["stress_level"],
        "sleep_hours": payload["sleep_hours"],
        "sleep_quality": payload["sleep_quality"],
        "emotions": payload["emotions"],
        "entry_date": payload["entry_date"],
    }
    if mood_id is None:
        return db.add_mood(int(payload["score"]), str(payload["journal"]), **kwargs)  # type: ignore[arg-type]
    db.update_mood(
        mood_id,
        int(payload["score"]),
        str(payload["journal"]),
        **kwargs,  # type: ignore[arg-type]
    )
    return mood_id


def save_checkin(
    db: Database,
    score: int,
    journal: str = "",
    *,
    stress_level: int | None = None,
    sleep_hours: float | None = None,
    sleep_quality: int | None = None,
    emotions: Iterable[str] | str | None = None,
    entry_date: str | date | None = None,
) -> int:
    """Create or update the single check-in for a calendar date."""
    payload = validate_checkin(
        score,
        stress_level=stress_level,
        sleep_hours=sleep_hours,
        sleep_quality=sleep_quality,
        journal=journal,
        emotions=emotions,
        entry_date=entry_date,
    )
    existing = db.get_mood_by_date(str(payload["entry_date"]))
    mood_id = int(existing["id"]) if existing else None
    return _persist(db, mood_id, payload)


def update_checkin(
    db: Database,
    checkin_id: int,
    score: int,
    journal: str = "",
    *,
    stress_level: int | None = None,
    sleep_hours: float | None = None,
    sleep_quality: int | None = None,
    emotions: Iterable[str] | str | None = None,
    entry_date: str | date | None = None,
) -> bool:
    """Update a specific check-in without creating a duplicate."""
    payload = validate_checkin(
        score,
        stress_level=stress_level,
        sleep_hours=sleep_hours,
        sleep_quality=sleep_quality,
        journal=journal,
        emotions=emotions,
        entry_date=entry_date,
    )
    return db.update_mood(
        checkin_id,
        int(payload["score"]),
        str(payload["journal"]),
        stress_level=payload["stress_level"],  # type: ignore[arg-type]
        sleep_hours=payload["sleep_hours"],  # type: ignore[arg-type]
        sleep_quality=payload["sleep_quality"],  # type: ignore[arg-type]
        emotions=payload["emotions"],  # type: ignore[arg-type]
        entry_date=str(payload["entry_date"]),
    )


def delete_checkin(db: Database, checkin_id: int) -> bool:
    """Delete one check-in."""
    return db.delete_mood(checkin_id)


def get_checkin(db: Database, checkin_id: int) -> dict[str, object] | None:
    """Return one check-in."""
    return db.get_mood(checkin_id)


def list_checkins(
    db: Database,
    limit: int = 100,
    *,
    since: str | None = None,
    until: str | None = None,
) -> list[dict[str, object]]:
    """Return check-ins, newest first."""
    return db.get_moods(limit, since=since, until=until)


def todays_checkin(
    db: Database, today: str | date | None = None
) -> dict[str, object] | None:
    """Return today's check-in, if one exists."""
    return db.get_mood_by_date(validate_entry_date(today))


def mood_context(
    db: Database, days: int = 14, today: str | date | None = None
) -> str | None:
    """Build an aggregate-only mood summary for personalisation.

    No journal or note text is included. The wording explicitly frames these
    values as self-reported signals, not clinical data.
    """
    if days < 1:
        raise ValueError("days must be at least one")
    end = date.fromisoformat(validate_entry_date(today))
    start = end - timedelta(days=days - 1)
    entries = db.get_moods(
        1000, since=start.isoformat(), until=end.isoformat()
    )
    if not entries:
        return None

    count = len(entries)
    average_mood = sum(float(entry["score"]) for entry in entries) / count
    parts = [
        f"Recent self-reported mood check-ins (last {days} days): "
        f"{count} check-ins; average mood {average_mood:.1f}/10"
    ]

    stress_values = [
        float(entry["stress_level"])
        for entry in entries
        if entry.get("stress_level") is not None
    ]
    if stress_values:
        parts.append(f"average stress {sum(stress_values) / len(stress_values):.1f}/10")

    sleep_values = [
        float(entry["sleep_hours"])
        for entry in entries
        if entry.get("sleep_hours") is not None
    ]
    if sleep_values:
        parts.append(f"average sleep {sum(sleep_values) / len(sleep_values):.1f}h")

    emotion_counts: Counter[str] = Counter()
    for entry in entries:
        emotion_counts.update(entry.get("emotions") or [])
    if emotion_counts:
        top = ", ".join(tag for tag, _ in emotion_counts.most_common(3))
        parts.append(f"most common emotion tags: {top}")

    return "; ".join(parts) + ". These are self-reported wellness signals, not clinical data."
