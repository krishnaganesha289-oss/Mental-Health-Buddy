from __future__ import annotations

from pathlib import Path

import pytest

from database.db import Database
from modules.mood_tracker import (
    MOOD_LABELS,
    delete_checkin,
    get_checkin,
    list_checkins,
    mood_context,
    mood_label,
    save_checkin,
    todays_checkin,
    update_checkin,
    validate_checkin,
)


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "mood.db")
    database.initialize()
    return database


def test_mood_labels_cover_one_to_ten() -> None:
    assert set(MOOD_LABELS) == set(range(1, 11))
    assert mood_label(1).startswith("1")
    assert mood_label(10).startswith("10")


def test_validate_checkin_normalises_optional_fields() -> None:
    payload = validate_checkin(
        7,
        stress_level=5,
        sleep_hours=7.5,
        sleep_quality=4,
        journal="  a calm day  ",
        emotions=["Anxiety", "stress", "anxiety"],
        entry_date="2026-12-03",
    )
    assert payload["score"] == 7
    assert payload["stress_level"] == 5
    assert payload["sleep_hours"] == 7.5
    assert payload["sleep_quality"] == 4
    assert payload["journal"] == "a calm day"
    assert payload["emotions"] == ["anxiety", "stress"]
    assert payload["entry_date"] == "2026-12-03"


def test_validate_checkin_rejects_bad_values() -> None:
    with pytest.raises(ValueError):
        validate_checkin(0)
    with pytest.raises(ValueError):
        validate_checkin(11)
    with pytest.raises(ValueError):
        validate_checkin(5, stress_level=0)
    with pytest.raises(ValueError):
        validate_checkin(5, sleep_hours=25)
    with pytest.raises(ValueError):
        validate_checkin(5, sleep_quality=6)
    with pytest.raises(ValueError):
        validate_checkin(5, journal="x" * 2001)
    with pytest.raises(ValueError):
        validate_checkin(5, emotions=["not-an-emotion"])


def test_save_checkin_upserts_one_entry_per_day(db: Database) -> None:
    first = save_checkin(
        db,
        4,
        "first",
        stress_level=8,
        emotions=["sadness"],
        entry_date="2026-12-01",
    )
    second = save_checkin(
        db,
        8,
        "second",
        stress_level=3,
        sleep_hours=8.0,
        emotions=["happiness"],
        entry_date="2026-12-01",
    )

    assert first == second
    assert db.mood_count() == 1
    entry = get_checkin(db, first)
    assert entry is not None
    assert entry["score"] == 8
    assert entry["note"] == "second"
    assert entry["stress_level"] == 3


def test_update_and_delete_checkin(db: Database) -> None:
    entry_id = save_checkin(db, 5, "old", entry_date="2026-12-01")
    assert update_checkin(
        db,
        entry_id,
        score=9,
        journal="new",
        stress_level=2,
        sleep_hours=7.0,
        sleep_quality=5,
        emotions=["happiness"],
        entry_date="2026-12-01",
    )
    assert get_checkin(db, entry_id)["score"] == 9
    assert delete_checkin(db, entry_id) is True
    assert get_checkin(db, entry_id) is None
    assert delete_checkin(db, entry_id) is False


def test_list_checkins_and_today(db: Database) -> None:
    save_checkin(db, 3, entry_date="2026-11-01")
    save_checkin(db, 7, entry_date="2026-12-03")
    assert [entry["score"] for entry in list_checkins(db)] == [7, 3]
    today = todays_checkin(db, today="2026-12-03")
    assert today is not None and today["score"] == 7
    assert todays_checkin(db, today="2026-12-04") is None


def test_mood_context_is_aggregate_and_never_includes_journal_text(db: Database) -> None:
    save_checkin(
        db,
        2,
        "private journal words",
        stress_level=9,
        sleep_hours=4.0,
        emotions=["sadness", "stress"],
        entry_date="2026-12-01",
    )
    save_checkin(
        db,
        8,
        "another private note",
        stress_level=3,
        sleep_hours=8.5,
        emotions=["happiness"],
        entry_date="2026-12-02",
    )

    context = mood_context(db, days=14, today="2026-12-03")

    assert context is not None
    assert "2 check-ins" in context
    assert "5.0/10" in context
    assert "private journal" not in context
    assert "another private note" not in context
    assert "not clinical" in context.lower()


def test_mood_context_returns_none_without_recent_data(db: Database) -> None:
    save_checkin(db, 5, entry_date="2026-01-01")
    assert mood_context(db, days=14, today="2026-12-03") is None
