from __future__ import annotations

from pathlib import Path

import pytest

from database.db import Database
from modules.memory import (
    MAX_MEMORY_LENGTH,
    MEMORY_CATEGORIES,
    add_memory,
    clear_memories,
    delete_memory,
    has_memory_consent,
    list_memories,
    memory_context,
    set_memory_consent,
    update_memory,
)


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "memory.db")
    database.initialize()
    return database


def test_memory_requires_explicit_consent(db: Database) -> None:
    assert has_memory_consent(db) is False
    with pytest.raises(PermissionError):
        add_memory(db, "likes morning walks")


def test_consented_memory_crud_and_context(db: Database) -> None:
    set_memory_consent(db, True)
    assert has_memory_consent(db) is True

    memory_id = add_memory(db, "  Prefers short check-ins in the morning  ", "preference")
    memories = list_memories(db)
    assert memories[0]["content"] == "Prefers short check-ins in the morning"
    assert MEMORY_CATEGORIES[0] == "preference"

    context = memory_context(db)
    assert context is not None
    assert "Prefers short check-ins" in context
    assert "approved" in context.lower()

    assert update_memory(db, memory_id, "Prefers evening walks", "coping") is True
    assert "evening walks" in (memory_context(db) or "")

    assert delete_memory(db, memory_id) is True
    assert memory_context(db) is None


def test_invalid_memories_are_rejected(db: Database) -> None:
    set_memory_consent(db, True)
    with pytest.raises(ValueError):
        add_memory(db, "   ")
    with pytest.raises(ValueError):
        add_memory(db, "x" * (MAX_MEMORY_LENGTH + 1))
    with pytest.raises(ValueError):
        add_memory(db, "valid", "unknown-category")


def test_revoking_consent_deletes_stored_memories(db: Database) -> None:
    set_memory_consent(db, True)
    add_memory(db, "likes tea")
    assert db.memory_count() == 1

    set_memory_consent(db, False)

    assert has_memory_consent(db) is False
    assert db.memory_count() == 0
    assert memory_context(db) is None


def test_clear_memories_keeps_consent(db: Database) -> None:
    set_memory_consent(db, True)
    add_memory(db, "one")
    add_memory(db, "two")
    assert clear_memories(db) == 2
    assert has_memory_consent(db) is True
