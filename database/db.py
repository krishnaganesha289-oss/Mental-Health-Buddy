"""Minimal SQLite storage.

Phase 1 only needs a safe schema for mood tracking; higher-level features
(memory, consent, analytics) can build on these tables later.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from utils.helpers import clamp_mood_score, utc_now_iso


class Database:
    """Small parameterized-query wrapper around a local SQLite file."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create tables if they do not exist. Safe to call on every startup."""
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS moods (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at  TEXT NOT NULL,
                    score       INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
                    note        TEXT NOT NULL DEFAULT ''
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key         TEXT PRIMARY KEY,
                    value       TEXT NOT NULL,
                    updated_at  TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_moods_created_at ON moods(created_at)"
            )

    def add_mood(self, score: int, note: str = "") -> int:
        """Insert one mood entry and return its row id."""
        validated = clamp_mood_score(score)
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO moods (created_at, score, note) VALUES (?, ?, ?)",
                (utc_now_iso(), validated, note.strip()),
            )
            return int(cursor.lastrowid)

    def get_moods(self, limit: int = 100) -> list[dict[str, object]]:
        """Return recent mood entries, newest first."""
        if limit < 1:
            raise ValueError("limit must be at least one")
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT id, created_at, score, note FROM moods "
                "ORDER BY created_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def mood_count(self) -> int:
        """Return the total number of stored mood entries."""
        with self.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM moods").fetchone()
        return int(row["total"]) if row else 0
