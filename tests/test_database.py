from __future__ import annotations

from pathlib import Path

import pytest

from database.db import Database


def test_initialize_creates_schema(tmp_path: Path) -> None:
    db = Database(tmp_path / "nested" / "mood.db")
    db.initialize()

    assert db.db_path.exists()
    with db.connect() as connection:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert {"moods", "app_settings"} <= tables


def test_add_and_read_moods(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()

    assert db.mood_count() == 0
    first = db.add_mood(4, "  a quiet morning  ")
    second = db.add_mood(2)

    assert first == 1
    assert second == 2
    assert db.mood_count() == 2
    entries = db.get_moods()
    assert [entry["score"] for entry in entries] == [2, 4]
    assert entries[1]["note"] == "a quiet morning"
    assert entries[0]["created_at"]


def test_invalid_inputs_are_rejected(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    with pytest.raises(ValueError):
        db.add_mood(9)
    with pytest.raises(ValueError):
        db.get_moods(0)
