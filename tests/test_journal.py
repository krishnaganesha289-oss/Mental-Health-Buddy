from __future__ import annotations

from pathlib import Path

import pytest

from database.db import Database
from modules.journal import (
    MAX_CONTENT_LENGTH,
    delete_entry,
    get_entry,
    journal_stats,
    list_entries,
    save_entry,
    validate_entry,
)


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "journal.db")
    database.initialize()
    return database


def test_validate_entry_normalises_text_and_emotions() -> None:
    payload = validate_entry(
        "2026-12-03",
        "  A quiet day  ",
        "  I walked by the river.  ",
        ["Anxiety", "anxiety", "happiness"],
    )
    assert payload["entry_date"] == "2026-12-03"
    assert payload["title"] == "A quiet day"
    assert payload["content"] == "I walked by the river."
    assert payload["emotions"] == ["anxiety", "happiness"]


def test_validate_entry_rejects_invalid_content_and_emotions() -> None:
    with pytest.raises(ValueError):
        validate_entry("2026-12-03", "title", "   ")
    with pytest.raises(ValueError):
        validate_entry("2026-12-03", "title", "x" * (MAX_CONTENT_LENGTH + 1))
    with pytest.raises(ValueError):
        validate_entry("2026-12-03", "title", "body", ["not-an-emotion"])


def test_save_update_search_and_delete(db: Database) -> None:
    entry_id = save_entry(
        db,
        "2026-12-01",
        "Difficult afternoon",
        "I felt overwhelmed, then called a friend.",
        ["stress", "happiness"],
    )
    assert get_entry(db, entry_id)["title"] == "Difficult afternoon"
    assert len(list_entries(db, search="called a friend")) == 1
    assert list_entries(db, search="missing") == []

    assert save_entry(
        db,
        "2026-12-02",
        "Calmer",
        "A slow evening.",
        ["happiness"],
        entry_id=entry_id,
    ) == entry_id
    updated = get_entry(db, entry_id)
    assert updated["entry_date"] == "2026-12-02"
    assert updated["content"] == "A slow evening."

    assert delete_entry(db, entry_id) is True
    assert get_entry(db, entry_id) is None


def test_stats_do_not_include_text(db: Database) -> None:
    save_entry(db, "2026-12-01", "one", "private words one")
    save_entry(db, "2026-12-01", "two", "private words two")
    save_entry(db, "2026-12-02", "three", "private words three")
    stats = journal_stats(db)
    assert stats["entries"] == 3
    assert stats["days"] == 2
    assert stats["last_date"] == "2026-12-02"
    assert "private words" not in str(stats)
