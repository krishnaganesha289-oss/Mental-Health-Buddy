"""User-controlled persistent memory.

Nothing is saved unless the user explicitly enables memory and then saves an
item. Revoking consent deletes stored memories, and enabling consent clears any
rows that may have been written outside this module. Memories are separate from
conversation history and never include journal text.
"""

from __future__ import annotations

from database.db import Database

MEMORY_CONSENT_KEY = "memory"
MAX_MEMORY_LENGTH = 500
MEMORY_CATEGORIES: tuple[str, ...] = (
    "preference",
    "coping",
    "context",
    "goal",
    "other",
)


def has_memory_consent(db: Database) -> bool:
    """Return whether the user has enabled persistent memory."""
    return db.get_consent(MEMORY_CONSENT_KEY)


def set_memory_consent(db: Database, enabled: bool) -> None:
    """Enable or revoke memory consent.

    Both transitions clear existing rows: revoking protects the user, and
    enabling removes anything that might predate explicit consent.
    """
    db.clear_memories()
    db.set_consent(MEMORY_CONSENT_KEY, enabled)


def _validate(content: str, category: str) -> tuple[str, str]:
    body = content.strip()
    if not body:
        raise ValueError("Memory content must not be empty")
    if len(body) > MAX_MEMORY_LENGTH:
        raise ValueError(
            f"Memory content must be {MAX_MEMORY_LENGTH} characters or fewer"
        )
    if category not in MEMORY_CATEGORIES:
        raise ValueError(f"Unknown memory category: {category}")
    return body, category


def add_memory(db: Database, content: str, category: str = "other") -> int:
    """Save an explicitly approved memory."""
    if not has_memory_consent(db):
        raise PermissionError("Enable memory consent before saving a memory")
    body, label = _validate(content, category)
    return db.add_memory(body, label)


def update_memory(
    db: Database, memory_id: int, content: str, category: str = "other"
) -> bool:
    """Edit a saved memory."""
    if not has_memory_consent(db):
        raise PermissionError("Memory consent is not enabled")
    body, label = _validate(content, category)
    return db.update_memory(memory_id, body, label)


def delete_memory(db: Database, memory_id: int) -> bool:
    """Delete one memory."""
    return db.delete_memory(memory_id)


def clear_memories(db: Database) -> int:
    """Delete every saved memory while keeping consent unchanged."""
    return db.clear_memories()


def list_memories(db: Database, limit: int = 100) -> list[dict[str, object]]:
    """List saved memories, newest first."""
    return db.get_memories(limit)


def memory_context(db: Database, limit: int = 6) -> str | None:
    """Build a compact prompt block from user-approved memories only."""
    if not has_memory_consent(db):
        return None
    memories = db.get_memories(limit)
    if not memories:
        return None
    lines = [
        f"- [{memory['category']}] {memory['content']}" for memory in memories
    ]
    return (
        "User-approved memories (explicitly saved; the user can edit or delete "
        "them at any time):\n" + "\n".join(lines)
    )
