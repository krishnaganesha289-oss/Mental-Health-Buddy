"""Private journal business rules.

Journal text stays in the local SQLite database. It is never sent to the
language model automatically and is excluded from aggregate personalisation
context.
"""

from __future__ import annotations

from datetime import date
from typing import Iterable

from database.db import Database
from modules.mood_tracker import EMOTION_CHOICES, MAX_EMOTION_TAGS
from utils.helpers import validate_entry_date

MAX_TITLE_LENGTH = 200
MAX_CONTENT_LENGTH = 20000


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


def validate_entry(
    entry_date: str | date,
    title: str,
    content: str,
    emotions: Iterable[str] | str | None = None,
) -> dict[str, object]:
    """Validate and normalise a journal entry."""
    if not isinstance(title, str):
        raise ValueError("Title must be text")
    if not isinstance(content, str):
        raise ValueError("Content must be text")
    clean_title = title.strip()
    clean_content = content.strip()
    if len(clean_title) > MAX_TITLE_LENGTH:
        raise ValueError(f"Title must be {MAX_TITLE_LENGTH} characters or fewer")
    if not clean_content:
        raise ValueError("Journal content must not be empty")
    if len(clean_content) > MAX_CONTENT_LENGTH:
        raise ValueError(
            f"Journal content must be {MAX_CONTENT_LENGTH} characters or fewer"
        )
    return {
        "entry_date": validate_entry_date(entry_date),
        "title": clean_title,
        "content": clean_content,
        "emotions": _normalise_emotions(emotions),
    }


def save_entry(
    db: Database,
    entry_date: str | date,
    title: str,
    content: str,
    emotions: Iterable[str] | str | None = None,
    *,
    entry_id: int | None = None,
) -> int:
    """Create a journal entry, or update one when ``entry_id`` is supplied."""
    payload = validate_entry(entry_date, title, content, emotions)
    if entry_id is None:
        return db.add_journal_entry(
            str(payload["entry_date"]),
            str(payload["title"]),
            str(payload["content"]),
            payload["emotions"],  # type: ignore[arg-type]
        )
    updated = db.update_journal_entry(
        entry_id,
        str(payload["entry_date"]),
        str(payload["title"]),
        str(payload["content"]),
        payload["emotions"],  # type: ignore[arg-type]
    )
    if not updated:
        raise ValueError("Journal entry no longer exists")
    return entry_id


def get_entry(db: Database, entry_id: int) -> dict[str, object] | None:
    """Return one journal entry by id."""
    return db.get_journal_entry(entry_id)


def delete_entry(db: Database, entry_id: int) -> bool:
    """Delete a journal entry."""
    return db.delete_journal_entry(entry_id)


def list_entries(
    db: Database,
    *,
    search: str | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int = 100,
) -> list[dict[str, object]]:
    """List entries newest first with optional search and date filters."""
    return db.get_journal_entries(
        limit, search=search, since=since, until=until
    )


def journal_stats(db: Database) -> dict[str, object]:
    """Summarise journal activity without exposing entry text."""
    entries = db.get_journal_entries(limit=100000)
    days = sorted({str(entry["entry_date"]) for entry in entries})
    return {
        "entries": len(entries),
        "days": len(days),
        "last_date": days[-1] if days else None,
    }
