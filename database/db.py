"""SQLite storage for mood check-ins, journal entries, memories and consent.

Phase 2 keeps a single local user database. All queries are parameterised.
Legacy Phase 1 databases (mood score 1–5) are migrated in place without data
loss; the migration is idempotent.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

from utils.helpers import (
    clamp_mood_score,
    clamp_sleep_quality,
    clamp_stress_level,
    utc_now_iso,
    validate_entry_date,
    validate_sleep_hours,
)

SCHEMA_VERSION = 3
DEFAULT_CATEGORY = "general"
MAX_MEMORY_LENGTH = 1000
MAX_EMOTION_TAGS = 20


def _normalise_emotions(emotions: Iterable[str] | str | None) -> str:
    """Serialise emotion tags as a compact, de-duplicated JSON list."""
    if emotions is None:
        return "[]"
    tags = [emotions] if isinstance(emotions, str) else list(emotions)
    cleaned: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("Emotion tags must be strings")
        value = tag.strip().lower()
        if not value:
            continue
        value = value[:40]
        if value not in cleaned:
            cleaned.append(value)
    if len(cleaned) > MAX_EMOTION_TAGS:
        raise ValueError(f"At most {MAX_EMOTION_TAGS} emotion tags are allowed")
    return json.dumps(cleaned, ensure_ascii=False)


def _parse_emotions(value: object) -> list[str]:
    """Read a stored JSON emotion list, tolerating malformed legacy values."""
    if not isinstance(value, str) or not value:
        return []
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return []
    if not isinstance(parsed, list):
        return []
    return [str(tag) for tag in parsed if isinstance(tag, str)]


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
            connection.execute("PRAGMA foreign_keys=ON")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    # ------------------------------------------------------------------ schema

    def initialize(self) -> None:
        """Create or migrate the schema. Safe to call on every startup."""
        with self.connect() as connection:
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
                """
                CREATE TABLE IF NOT EXISTS consent_settings (
                    key         TEXT PRIMARY KEY,
                    value       TEXT NOT NULL,
                    updated_at  TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at  TEXT NOT NULL,
                    updated_at  TEXT NOT NULL,
                    content     TEXT NOT NULL,
                    category    TEXT NOT NULL DEFAULT 'general'
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS journal_entries (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at  TEXT NOT NULL,
                    updated_at  TEXT NOT NULL,
                    entry_date  TEXT NOT NULL,
                    title       TEXT NOT NULL DEFAULT '',
                    content     TEXT NOT NULL,
                    emotions    TEXT NOT NULL DEFAULT '[]'
                )
                """
            )
            self._migrate_or_create_moods(connection)
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_moods_entry_date "
                "ON moods(entry_date)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_moods_created_at ON moods(created_at)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_journal_entry_date "
                "ON journal_entries(entry_date)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_created_at "
                "ON memories(created_at)"
            )
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @staticmethod
    def _table_columns(
        connection: sqlite3.Connection, table: str
    ) -> dict[str, sqlite3.Row]:
        rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
        return {str(row["name"]): row for row in rows}

    @staticmethod
    def _table_sql(connection: sqlite3.Connection, table: str) -> str:
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
        return str(row["sql"] or "") if row else ""

    @staticmethod
    def _create_moods_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE moods (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at     TEXT NOT NULL,
                entry_date     TEXT NOT NULL,
                score          INTEGER NOT NULL CHECK (score BETWEEN 1 AND 10),
                stress_level   INTEGER CHECK (stress_level BETWEEN 1 AND 10),
                sleep_hours    REAL CHECK (sleep_hours BETWEEN 0 AND 24),
                sleep_quality  INTEGER CHECK (sleep_quality BETWEEN 1 AND 5),
                note           TEXT NOT NULL DEFAULT '',
                emotions       TEXT NOT NULL DEFAULT '[]',
                updated_at     TEXT NOT NULL
            )
            """
        )

    def _migrate_or_create_moods(self, connection: sqlite3.Connection) -> None:
        columns = self._table_columns(connection, "moods")
        if not columns:
            self._create_moods_table(connection)
            return

        required = {
            "entry_date",
            "stress_level",
            "sleep_hours",
            "sleep_quality",
            "emotions",
            "updated_at",
        }
        legacy_check = "BETWEEN 1 AND 5" in self._table_sql(connection, "moods").upper()
        if required <= set(columns) and not legacy_check:
            return

        # Rebuild the table so the old CHECK(score BETWEEN 1 AND 5) no longer
        # applies, preserving every legacy row.
        connection.execute("DROP INDEX IF EXISTS idx_moods_entry_date")
        connection.execute("DROP INDEX IF EXISTS idx_moods_created_at")
        connection.execute("ALTER TABLE moods RENAME TO moods_legacy")
        self._create_moods_table(connection)

        legacy = self._table_columns(connection, "moods_legacy")

        def expr(name: str, fallback: str) -> str:
            return name if name in legacy else fallback

        entry_date = expr("entry_date", "substr(created_at, 1, 10)")
        stress = expr("stress_level", "NULL")
        sleep_hours = expr("sleep_hours", "NULL")
        sleep_quality = expr("sleep_quality", "NULL")
        note = expr("note", "''")
        emotions = expr("emotions", "'[]'")
        updated_at = expr("updated_at", "created_at")
        connection.execute(
            f"""
            INSERT INTO moods (
                id, created_at, entry_date, score, stress_level, sleep_hours,
                sleep_quality, note, emotions, updated_at
            )
            SELECT
                id,
                created_at,
                COALESCE(NULLIF({entry_date}, ''), substr(created_at, 1, 10)),
                CASE
                    WHEN score < 1 THEN 1
                    WHEN score > 10 THEN 10
                    ELSE score
                END,
                {stress},
                {sleep_hours},
                {sleep_quality},
                {note},
                COALESCE({emotions}, '[]'),
                {updated_at}
            FROM moods_legacy
            """
        )
        connection.execute("DROP TABLE moods_legacy")

    # ------------------------------------------------------------------- moods

    def add_mood(
        self,
        score: int,
        note: str = "",
        *,
        stress_level: int | None = None,
        sleep_hours: float | None = None,
        sleep_quality: int | None = None,
        emotions: Iterable[str] | str | None = None,
        entry_date: str | None = None,
    ) -> int:
        """Insert one mood entry and return its row id."""
        validated = clamp_mood_score(score)
        stress = clamp_stress_level(stress_level)
        sleep = validate_sleep_hours(sleep_hours)
        quality = clamp_sleep_quality(sleep_quality)
        parsed_date = validate_entry_date(entry_date)
        now = utc_now_iso()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO moods (
                    created_at, entry_date, score, stress_level, sleep_hours,
                    sleep_quality, note, emotions, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    parsed_date,
                    validated,
                    stress,
                    sleep,
                    quality,
                    note.strip(),
                    _normalise_emotions(emotions),
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def update_mood(
        self,
        mood_id: int,
        score: int,
        note: str = "",
        *,
        stress_level: int | None = None,
        sleep_hours: float | None = None,
        sleep_quality: int | None = None,
        emotions: Iterable[str] | str | None = None,
        entry_date: str | None = None,
    ) -> bool:
        """Replace an existing mood entry. Returns False when it is missing."""
        validated = clamp_mood_score(score)
        stress = clamp_stress_level(stress_level)
        sleep = validate_sleep_hours(sleep_hours)
        quality = clamp_sleep_quality(sleep_quality)
        with self.connect() as connection:
            current = connection.execute(
                "SELECT entry_date FROM moods WHERE id = ?", (mood_id,)
            ).fetchone()
            if current is None:
                return False
            parsed_date = validate_entry_date(
                entry_date if entry_date is not None else current["entry_date"]
            )
            cursor = connection.execute(
                """
                UPDATE moods
                SET entry_date = ?, score = ?, stress_level = ?, sleep_hours = ?,
                    sleep_quality = ?, note = ?, emotions = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    parsed_date,
                    validated,
                    stress,
                    sleep,
                    quality,
                    note.strip(),
                    _normalise_emotions(emotions),
                    utc_now_iso(),
                    mood_id,
                ),
            )
            return cursor.rowcount > 0

    @staticmethod
    def _mood_row(row: sqlite3.Row) -> dict[str, object]:
        entry = dict(row)
        entry["emotions"] = _parse_emotions(entry.get("emotions"))
        return entry

    def get_mood(self, mood_id: int) -> dict[str, object] | None:
        """Return one mood entry by id."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM moods WHERE id = ?", (mood_id,)
            ).fetchone()
        return self._mood_row(row) if row else None

    def get_mood_by_date(self, entry_date: str) -> dict[str, object] | None:
        """Return the newest mood entry for a calendar date."""
        parsed_date = validate_entry_date(entry_date)
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM moods WHERE entry_date = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (parsed_date,),
            ).fetchone()
        return self._mood_row(row) if row else None

    def get_moods(
        self,
        limit: int = 100,
        *,
        since: str | None = None,
        until: str | None = None,
    ) -> list[dict[str, object]]:
        """Return recent mood entries, newest first, optionally date-filtered."""
        if limit < 1:
            raise ValueError("limit must be at least one")
        clauses: list[str] = []
        params: list[object] = []
        if since is not None:
            clauses.append("entry_date >= ?")
            params.append(validate_entry_date(since))
        if until is not None:
            clauses.append("entry_date <= ?")
            params.append(validate_entry_date(until))
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM moods {where} "
                "ORDER BY entry_date DESC, created_at DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
        return [self._mood_row(row) for row in rows]

    def delete_mood(self, mood_id: int) -> bool:
        """Delete a mood entry; returns False when it does not exist."""
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM moods WHERE id = ?", (mood_id,))
            return cursor.rowcount > 0

    def mood_count(self) -> int:
        """Return the total number of stored mood entries."""
        with self.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM moods").fetchone()
        return int(row["total"]) if row else 0

    # ----------------------------------------------------------------- journal

    def add_journal_entry(
        self,
        entry_date: str,
        title: str,
        content: str,
        emotions: Iterable[str] | str | None = None,
    ) -> int:
        """Create a private journal entry."""
        parsed_date = validate_entry_date(entry_date)
        body = content.strip()
        if not body:
            raise ValueError("Journal content must not be empty")
        now = utc_now_iso()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO journal_entries (
                    created_at, updated_at, entry_date, title, content, emotions
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    now,
                    parsed_date,
                    title.strip()[:200],
                    body,
                    _normalise_emotions(emotions),
                ),
            )
            return int(cursor.lastrowid)

    def update_journal_entry(
        self,
        entry_id: int,
        entry_date: str,
        title: str,
        content: str,
        emotions: Iterable[str] | str | None = None,
    ) -> bool:
        """Replace an existing journal entry."""
        parsed_date = validate_entry_date(entry_date)
        body = content.strip()
        if not body:
            raise ValueError("Journal content must not be empty")
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE journal_entries
                SET entry_date = ?, title = ?, content = ?, emotions = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    parsed_date,
                    title.strip()[:200],
                    body,
                    _normalise_emotions(emotions),
                    utc_now_iso(),
                    entry_id,
                ),
            )
            return cursor.rowcount > 0

    @staticmethod
    def _journal_row(row: sqlite3.Row) -> dict[str, object]:
        entry = dict(row)
        entry["emotions"] = _parse_emotions(entry.get("emotions"))
        return entry

    def get_journal_entry(self, entry_id: int) -> dict[str, object] | None:
        """Return one journal entry by id."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM journal_entries WHERE id = ?", (entry_id,)
            ).fetchone()
        return self._journal_row(row) if row else None

    def get_journal_entries(
        self,
        limit: int = 100,
        *,
        search: str | None = None,
        since: str | None = None,
        until: str | None = None,
    ) -> list[dict[str, object]]:
        """Return journal entries, newest first, with optional search/date filters."""
        if limit < 1:
            raise ValueError("limit must be at least one")
        clauses: list[str] = []
        params: list[object] = []
        if since is not None:
            clauses.append("entry_date >= ?")
            params.append(validate_entry_date(since))
        if until is not None:
            clauses.append("entry_date <= ?")
            params.append(validate_entry_date(until))
        if search and search.strip():
            clauses.append("(title LIKE ? OR content LIKE ?)")
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM journal_entries {where} "
                "ORDER BY entry_date DESC, created_at DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
        return [self._journal_row(row) for row in rows]

    def delete_journal_entry(self, entry_id: int) -> bool:
        """Delete a journal entry; returns False when it does not exist."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM journal_entries WHERE id = ?", (entry_id,)
            )
            return cursor.rowcount > 0

    def journal_count(self) -> int:
        """Return the total number of journal entries."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM journal_entries"
            ).fetchone()
        return int(row["total"]) if row else 0

    # ---------------------------------------------------------------- memories

    def add_memory(self, content: str, category: str = DEFAULT_CATEGORY) -> int:
        """Store a user-approved memory. Callers must check consent first."""
        body = content.strip()
        if not body:
            raise ValueError("Memory content must not be empty")
        if len(body) > MAX_MEMORY_LENGTH:
            raise ValueError(
                f"Memory content must be {MAX_MEMORY_LENGTH} characters or fewer"
            )
        now = utc_now_iso()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO memories (created_at, updated_at, content, category)
                VALUES (?, ?, ?, ?)
                """,
                (now, now, body, category.strip()[:40] or DEFAULT_CATEGORY),
            )
            return int(cursor.lastrowid)

    def update_memory(
        self, memory_id: int, content: str, category: str = DEFAULT_CATEGORY
    ) -> bool:
        """Edit an existing memory."""
        body = content.strip()
        if not body:
            raise ValueError("Memory content must not be empty")
        if len(body) > MAX_MEMORY_LENGTH:
            raise ValueError(
                f"Memory content must be {MAX_MEMORY_LENGTH} characters or fewer"
            )
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE memories
                SET content = ?, category = ?, updated_at = ?
                WHERE id = ?
                """,
                (body, category.strip()[:40] or DEFAULT_CATEGORY, utc_now_iso(), memory_id),
            )
            return cursor.rowcount > 0

    def get_memories(self, limit: int = 100) -> list[dict[str, object]]:
        """Return saved memories, newest first."""
        if limit < 1:
            raise ValueError("limit must be at least one")
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM memories ORDER BY created_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_memory(self, memory_id: int) -> bool:
        """Delete one saved memory."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM memories WHERE id = ?", (memory_id,)
            )
            return cursor.rowcount > 0

    def clear_memories(self) -> int:
        """Delete every saved memory and return how many were removed."""
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM memories")
            return cursor.rowcount

    def memory_count(self) -> int:
        """Return the total number of saved memories."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM memories"
            ).fetchone()
        return int(row["total"]) if row else 0

    # ------------------------------------------------------------ data deletion

    def clear_moods(self) -> int:
        """Delete every mood check-in and return the number removed."""
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM moods")
            return cursor.rowcount

    def clear_journal_entries(self) -> int:
        """Delete every journal entry and return the number removed."""
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM journal_entries")
            return cursor.rowcount

    def clear_all_user_data(self) -> dict[str, int]:
        """Erase check-ins, journal entries, memories and consent flags."""
        with self.connect() as connection:
            counts = {
                "moods": int(
                    connection.execute("SELECT COUNT(*) FROM moods").fetchone()[0]
                ),
                "journal": int(
                    connection.execute(
                        "SELECT COUNT(*) FROM journal_entries"
                    ).fetchone()[0]
                ),
                "memories": int(
                    connection.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
                ),
            }
            connection.execute("DELETE FROM moods")
            connection.execute("DELETE FROM journal_entries")
            connection.execute("DELETE FROM memories")
            connection.execute("DELETE FROM consent_settings")
        return counts

    # ----------------------------------------------------------------- consent

    def get_consent(self, key: str) -> bool:
        """Return a stored consent flag, defaulting to False."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT value FROM consent_settings WHERE key = ?", (key.strip(),)
            ).fetchone()
        return bool(row and str(row["value"]) == "1")

    def set_consent(self, key: str, enabled: bool) -> None:
        """Persist a consent flag with a timestamp."""
        name = key.strip()
        if not name:
            raise ValueError("Consent key must not be empty")
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO consent_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (name, "1" if enabled else "0", utc_now_iso()),
            )
