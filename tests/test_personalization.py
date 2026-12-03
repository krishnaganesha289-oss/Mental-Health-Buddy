from __future__ import annotations

from pathlib import Path

import pytest

from database.db import Database
from modules.memory import add_memory, set_memory_consent
from modules.mood_tracker import save_checkin
from modules.personalization import build_personal_context


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "personal.db")
    database.initialize()
    return database


def test_empty_database_has_no_context(db: Database) -> None:
    context = build_personal_context(db, today="2026-12-03")
    assert context.has_context is False
    assert context.prompt_block() is None


def test_mood_summary_is_aggregate_only(db: Database) -> None:
    save_checkin(
        db,
        4,
        "very private journal text",
        stress_level=8,
        sleep_hours=5.0,
        emotions=["sadness"],
        entry_date="2026-12-01",
    )
    save_checkin(db, 8, entry_date="2026-12-02")

    context = build_personal_context(db, days=14, today="2026-12-03")
    block = context.prompt_block()

    assert block is not None
    assert "average mood 6.0/10" in block.lower()
    assert "very private journal text" not in block
    assert "not clinical" in block.lower()


def test_memories_appear_only_with_consent(db: Database) -> None:
    db.add_memory("secretly stored preference")  # bypass module on purpose
    context = build_personal_context(db, today="2026-12-03")
    assert "secretly stored preference" not in (context.prompt_block() or "")

    set_memory_consent(db, True)
    add_memory(db, "prefers a gentle tone", "preference")
    context = build_personal_context(db, today="2026-12-03")
    block = context.prompt_block()
    assert block is not None
    assert "prefers a gentle tone" in block
    assert "secretly stored preference" not in block
