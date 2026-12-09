"""SQLite storage for check-ins, journal entries, thoughts, reports, and consent.

Phase 2 keeps a single local user database. All queries are parameterised.
Legacy Phase 1 databases (mood score 1–5) are migrated in place without data
loss; the migration is idempotent.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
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

SCHEMA_VERSION = 5
DEFAULT_CATEGORY = "general"
MAX_MEMORY_LENGTH = 1000
MAX_EMOTION_TAGS = 20
MAX_THOUGHT_TEXT_LENGTH = 4000
MAX_VOICE_TITLE_LENGTH = 80
MAX_VOICE_MESSAGE_LENGTH = 8000
VOICE_MODES = {"companion", "walk_talk"}
VOICE_STYLES = {"empathetic", "guide", "coach"}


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


def _validate_text(value: str, label: str, *, required: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValueError(f"{label} must not be empty")
    if len(cleaned) > MAX_THOUGHT_TEXT_LENGTH:
        raise ValueError(
            f"{label} must be {MAX_THOUGHT_TEXT_LENGTH} characters or fewer"
        )
    return cleaned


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
                """
                CREATE TABLE IF NOT EXISTS thought_reframing_exercises (
                    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at            TEXT NOT NULL,
                    updated_at            TEXT NOT NULL,
                    situation             TEXT NOT NULL,
                    automatic_thought     TEXT NOT NULL,
                    emotion               TEXT NOT NULL,
                    emotion_intensity     INTEGER NOT NULL
                        CHECK (emotion_intensity BETWEEN 1 AND 10),
                    evidence_for          TEXT NOT NULL DEFAULT '',
                    evidence_against      TEXT NOT NULL DEFAULT '',
                    thinking_patterns     TEXT NOT NULL DEFAULT '[]',
                    alternative_perspective TEXT NOT NULL,
                    reflection_useful     TEXT
                        CHECK (reflection_useful IN ('yes', 'somewhat', 'no')
                            OR reflection_useful IS NULL),
                    reflection            TEXT NOT NULL DEFAULT ''
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS wellness_reports (
                    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at          TEXT NOT NULL,
                    start_date          TEXT NOT NULL,
                    end_date            TEXT NOT NULL,
                    ai_summary          TEXT,
                    personal_reflection TEXT NOT NULL DEFAULT '',
                    coping_strategies   TEXT NOT NULL DEFAULT '[]',
                    CHECK (start_date <= end_date)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS wellness_report_journal_entries (
                    report_id        INTEGER NOT NULL
                        REFERENCES wellness_reports(id) ON DELETE CASCADE,
                    journal_entry_id INTEGER NOT NULL
                        REFERENCES journal_entries(id) ON DELETE CASCADE,
                    PRIMARY KEY (report_id, journal_entry_id)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS wellness_report_thought_exercises (
                    report_id        INTEGER NOT NULL
                        REFERENCES wellness_reports(id) ON DELETE CASCADE,
                    exercise_id      INTEGER NOT NULL
                        REFERENCES thought_reframing_exercises(id) ON DELETE CASCADE,
                    PRIMARY KEY (report_id, exercise_id)
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS voice_conversations (
                    id            TEXT PRIMARY KEY,
                    created_at    TEXT NOT NULL,
                    updated_at    TEXT NOT NULL,
                    ended_at      TEXT,
                    mode          TEXT NOT NULL
                                  CHECK (mode IN ('companion','walk_talk')),
                    style         TEXT NOT NULL,
                    title         TEXT NOT NULL DEFAULT '',
                    message_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS voice_messages (
                    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id    TEXT NOT NULL
                        REFERENCES voice_conversations(id) ON DELETE CASCADE,
                    role               TEXT NOT NULL
                        CHECK (role IN ('user','assistant')),
                    content            TEXT NOT NULL,
                    created_at         TEXT NOT NULL,
                    emotion_primary    TEXT,
                    emotion_confidence REAL,
                    emotion_source     TEXT,
                    crisis             INTEGER NOT NULL DEFAULT 0,
                    safety_level       TEXT,
                    support_message    TEXT
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS user_profile (
                    id                  INTEGER PRIMARY KEY CHECK (id = 1),
                    display_name        TEXT NOT NULL DEFAULT '',
                    preferred_language  TEXT NOT NULL DEFAULT 'English',
                    communication_style TEXT NOT NULL DEFAULT 'Gentle and supportive',
                    encouragement_style TEXT NOT NULL DEFAULT 'Warm and practical',
                    interests           TEXT NOT NULL DEFAULT '[]',
                    hobbies             TEXT NOT NULL DEFAULT '[]',
                    goals               TEXT NOT NULL DEFAULT '[]',
                    favorite_activities TEXT NOT NULL DEFAULT '[]',
                    topics_enjoy        TEXT NOT NULL DEFAULT '[]',
                    wellness_goals      TEXT NOT NULL DEFAULT '[]',
                    dislikes            TEXT NOT NULL DEFAULT '[]',
                    bio                 TEXT NOT NULL DEFAULT '',
                    onboarding_complete INTEGER NOT NULL DEFAULT 0,
                    created_at          TEXT NOT NULL,
                    updated_at          TEXT NOT NULL
                )
                """
            )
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
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_thought_reframing_created_at "
                "ON thought_reframing_exercises(created_at)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_wellness_reports_created_at "
                "ON wellness_reports(created_at)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_voice_conversations_created_at "
                "ON voice_conversations(created_at)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_voice_messages_conversation "
                "ON voice_messages(conversation_id, id)"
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
        limit: int | None = 100,
        *,
        since: str | None = None,
        until: str | None = None,
    ) -> list[dict[str, object]]:
        """Return recent mood entries, newest first, optionally date-filtered."""
        if limit is not None and limit < 1:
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
        limit_sql = ""
        if limit is not None:
            limit_sql = " LIMIT ?"
            params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM moods {where} "
                f"ORDER BY entry_date DESC, created_at DESC, id DESC{limit_sql}",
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
        limit: int | None = 100,
        *,
        search: str | None = None,
        since: str | None = None,
        until: str | None = None,
    ) -> list[dict[str, object]]:
        """Return journal entries, newest first, with optional search/date filters."""
        if limit is not None and limit < 1:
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
        limit_sql = ""
        if limit is not None:
            limit_sql = " LIMIT ?"
            params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM journal_entries {where} "
                f"ORDER BY entry_date DESC, created_at DESC, id DESC{limit_sql}",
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

    # ------------------------------------------------------- thought reframing

    @staticmethod
    def _thought_row(row: sqlite3.Row) -> dict[str, object]:
        exercise = dict(row)
        exercise["thinking_patterns"] = _parse_emotions(
            exercise.get("thinking_patterns")
        )
        return exercise

    def add_thought_reframing(
        self,
        situation: str,
        automatic_thought: str,
        emotion: str,
        emotion_intensity: int,
        evidence_for: str,
        evidence_against: str,
        thinking_patterns: Iterable[str] | None,
        alternative_perspective: str,
        reflection_useful: str | None = None,
        reflection: str = "",
    ) -> int:
        """Store a completed thought-reframing exercise."""
        self._validate_thought_fields(
            situation,
            automatic_thought,
            emotion,
            emotion_intensity,
            evidence_for,
            evidence_against,
            thinking_patterns,
            alternative_perspective,
            reflection_useful,
            reflection,
        )
        now = utc_now_iso()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO thought_reframing_exercises (
                    created_at, updated_at, situation, automatic_thought, emotion,
                    emotion_intensity, evidence_for, evidence_against,
                    thinking_patterns, alternative_perspective, reflection_useful,
                    reflection
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    now,
                    situation.strip(),
                    automatic_thought.strip(),
                    emotion.strip(),
                    emotion_intensity,
                    evidence_for.strip(),
                    evidence_against.strip(),
                    _normalise_emotions(thinking_patterns),
                    alternative_perspective.strip(),
                    reflection_useful,
                    reflection.strip(),
                ),
            )
            return int(cursor.lastrowid)

    def update_thought_reframing(
        self,
        exercise_id: int,
        situation: str,
        automatic_thought: str,
        emotion: str,
        emotion_intensity: int,
        evidence_for: str,
        evidence_against: str,
        thinking_patterns: Iterable[str] | None,
        alternative_perspective: str,
        reflection_useful: str | None = None,
        reflection: str = "",
    ) -> bool:
        """Edit a completed exercise without changing its original timestamp."""
        self._validate_thought_fields(
            situation,
            automatic_thought,
            emotion,
            emotion_intensity,
            evidence_for,
            evidence_against,
            thinking_patterns,
            alternative_perspective,
            reflection_useful,
            reflection,
        )
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE thought_reframing_exercises
                SET updated_at = ?, situation = ?, automatic_thought = ?,
                    emotion = ?, emotion_intensity = ?, evidence_for = ?,
                    evidence_against = ?, thinking_patterns = ?,
                    alternative_perspective = ?, reflection_useful = ?,
                    reflection = ?
                WHERE id = ?
                """,
                (
                    utc_now_iso(),
                    situation.strip(),
                    automatic_thought.strip(),
                    emotion.strip(),
                    emotion_intensity,
                    evidence_for.strip(),
                    evidence_against.strip(),
                    _normalise_emotions(thinking_patterns),
                    alternative_perspective.strip(),
                    reflection_useful,
                    reflection.strip(),
                    exercise_id,
                ),
            )
            return cursor.rowcount > 0

    @staticmethod
    def _validate_thought_fields(
        situation: str,
        automatic_thought: str,
        emotion: str,
        emotion_intensity: int,
        evidence_for: str,
        evidence_against: str,
        thinking_patterns: Iterable[str] | None,
        alternative_perspective: str,
        reflection_useful: str | None,
        reflection: str,
    ) -> None:
        _validate_text(situation, "Situation", required=True)
        _validate_text(automatic_thought, "Automatic thought", required=True)
        _validate_text(emotion, "Emotion", required=True)
        if (
            not isinstance(emotion_intensity, int)
            or isinstance(emotion_intensity, bool)
            or not 1 <= emotion_intensity <= 10
        ):
            raise ValueError("Emotion intensity must be an integer between 1 and 10")
        _validate_text(evidence_for, "Supporting evidence")
        _validate_text(evidence_against, "Challenging evidence")
        _validate_text(alternative_perspective, "Alternative perspective", required=True)
        _validate_text(reflection, "Reflection")
        if reflection_useful not in {None, "yes", "somewhat", "no"}:
            raise ValueError("Reflection usefulness must be yes, somewhat, no, or unanswered")
        _normalise_emotions(thinking_patterns)

    def get_thought_reframing(
        self, exercise_id: int
    ) -> dict[str, object] | None:
        """Return one completed exercise."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM thought_reframing_exercises WHERE id = ?",
                (exercise_id,),
            ).fetchone()
        return self._thought_row(row) if row else None

    def get_thought_reframing_exercises(
        self,
        limit: int | None = 100,
        *,
        since: str | None = None,
        until: str | None = None,
    ) -> list[dict[str, object]]:
        """Return saved exercises, optionally filtered by creation date."""
        if limit is not None and limit < 1:
            raise ValueError("limit must be at least one")
        clauses: list[str] = []
        params: list[object] = []
        if since is not None:
            clauses.append("substr(created_at, 1, 10) >= ?")
            params.append(validate_entry_date(since))
        if until is not None:
            clauses.append("substr(created_at, 1, 10) <= ?")
            params.append(validate_entry_date(until))
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = ""
        if limit is not None:
            limit_sql = " LIMIT ?"
            params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM thought_reframing_exercises "
                f"{where} ORDER BY created_at DESC, id DESC{limit_sql}",
                params,
            ).fetchall()
        return [self._thought_row(row) for row in rows]

    def delete_thought_reframing(self, exercise_id: int) -> bool:
        """Delete one exercise."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM thought_reframing_exercises WHERE id = ?",
                (exercise_id,),
            )
            return cursor.rowcount > 0

    # ---------------------------------------------------------- wellness reports

    def create_wellness_report(
        self,
        start_date: str,
        end_date: str,
        ai_summary: str | None,
        *,
        selected_journal_ids: Iterable[int] = (),
        selected_exercise_ids: Iterable[int] = (),
        personal_reflection: str = "",
        coping_strategies: Iterable[str] = (),
    ) -> int:
        """Persist report metadata and explicit user-selected content references."""
        start = validate_entry_date(start_date)
        end = validate_entry_date(end_date)
        if start > end:
            raise ValueError("Report start date must be on or before its end date")
        journals = self._validated_ids(selected_journal_ids, "Journal entry")
        exercises = self._validated_ids(selected_exercise_ids, "Thought exercise")
        reflection_text = _validate_text(personal_reflection, "Personal reflection")
        strategies = _normalise_emotions(coping_strategies)
        summary = None if ai_summary is None else _validate_text(ai_summary, "AI summary")

        with self.connect() as connection:
            self._validate_selected_ids(
                connection, "journal_entries", journals, "entry_date", start, end
            )
            self._validate_selected_ids(
                connection,
                "thought_reframing_exercises",
                exercises,
                "substr(created_at, 1, 10)",
                start,
                end,
            )
            cursor = connection.execute(
                """
                INSERT INTO wellness_reports (
                    created_at, start_date, end_date, ai_summary,
                    personal_reflection, coping_strategies
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    start,
                    end,
                    summary,
                    reflection_text,
                    strategies,
                ),
            )
            report_id = int(cursor.lastrowid)
            connection.executemany(
                "INSERT INTO wellness_report_journal_entries "
                "(report_id, journal_entry_id) VALUES (?, ?)",
                [(report_id, entry_id) for entry_id in journals],
            )
            connection.executemany(
                "INSERT INTO wellness_report_thought_exercises "
                "(report_id, exercise_id) VALUES (?, ?)",
                [(report_id, exercise_id) for exercise_id in exercises],
            )
            return report_id

    @staticmethod
    def _validated_ids(values: Iterable[int], label: str) -> list[int]:
        identifiers: list[int] = []
        for value in values:
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{label} identifiers must be positive integers")
            if value not in identifiers:
                identifiers.append(value)
        return identifiers

    @staticmethod
    def _validate_selected_ids(
        connection: sqlite3.Connection,
        table: str,
        ids: list[int],
        date_column: str,
        start: str,
        end: str,
    ) -> None:
        if not ids:
            return
        placeholders = ", ".join("?" for _ in ids)
        rows = connection.execute(
            f"SELECT id FROM {table} WHERE id IN ({placeholders}) "
            f"AND {date_column} BETWEEN ? AND ?",
            [*ids, start, end],
        ).fetchall()
        if {int(row["id"]) for row in rows} != set(ids):
            raise ValueError(
                "Selected report content must exist and fall within the report date range"
            )

    def get_wellness_report(self, report_id: int) -> dict[str, object] | None:
        """Return report metadata and IDs of the content the user selected."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM wellness_reports WHERE id = ?", (report_id,)
            ).fetchone()
            if row is None:
                return None
            journal_rows = connection.execute(
                "SELECT journal_entry_id FROM wellness_report_journal_entries "
                "WHERE report_id = ? ORDER BY journal_entry_id",
                (report_id,),
            ).fetchall()
            exercise_rows = connection.execute(
                "SELECT exercise_id FROM wellness_report_thought_exercises "
                "WHERE report_id = ? ORDER BY exercise_id",
                (report_id,),
            ).fetchall()
        report = dict(row)
        report["coping_strategies"] = _parse_emotions(report["coping_strategies"])
        report["selected_journal_ids"] = [
            int(item["journal_entry_id"]) for item in journal_rows
        ]
        report["selected_exercise_ids"] = [
            int(item["exercise_id"]) for item in exercise_rows
        ]
        return report

    def get_wellness_reports(self) -> list[dict[str, object]]:
        """Return saved report metadata, newest first."""
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM wellness_reports ORDER BY created_at DESC, id DESC"
            ).fetchall()
        return [
            {
                **dict(row),
                "coping_strategies": _parse_emotions(row["coping_strategies"]),
            }
            for row in rows
        ]

    def delete_wellness_report(self, report_id: int) -> bool:
        """Delete report metadata and its selected-content links."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM wellness_reports WHERE id = ?", (report_id,)
            )
            return cursor.rowcount > 0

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
        """Erase all user records, reports, reflections, profile, and consent flags."""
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
                "thought_reframing": int(
                    connection.execute(
                        "SELECT COUNT(*) FROM thought_reframing_exercises"
                    ).fetchone()[0]
                ),
                "wellness_reports": int(
                    connection.execute("SELECT COUNT(*) FROM wellness_reports").fetchone()[0]
                ),
                "profile": int(
                    connection.execute(
                        "SELECT COUNT(*) FROM user_profile"
                    ).fetchone()[0]
                ),
                "voice_conversations": int(
                    connection.execute(
                        "SELECT COUNT(*) FROM voice_conversations"
                    ).fetchone()[0]
                ),
            }
            connection.execute("DELETE FROM voice_conversations")
            connection.execute("DELETE FROM wellness_reports")
            connection.execute("DELETE FROM thought_reframing_exercises")
            connection.execute("DELETE FROM moods")
            connection.execute("DELETE FROM journal_entries")
            connection.execute("DELETE FROM memories")
            connection.execute("DELETE FROM user_profile")
            connection.execute("DELETE FROM consent_settings")
        return counts

    # -------------------------------------------------- preferences and voice

    @staticmethod
    def _setting_name(key: str) -> str:
        name = key.strip() if isinstance(key, str) else ""
        if not name:
            raise ValueError("Setting key must not be empty")
        return name

    def get_app_setting(self, key: str, default: str | None = None) -> str | None:
        """Return a stored application preference, or ``default`` if unset."""
        name = self._setting_name(key)
        with self.connect() as connection:
            row = connection.execute(
                "SELECT value FROM app_settings WHERE key = ?", (name,)
            ).fetchone()
        return str(row["value"]) if row is not None else default

    def set_app_setting(self, key: str, value: str | int | float | bool) -> None:
        """Persist an application preference as text."""
        name = self._setting_name(key)
        if isinstance(value, bool):
            text = "1" if value else "0"
        elif isinstance(value, (int, float)):
            text = str(value)
        elif isinstance(value, str):
            text = value
        else:
            raise ValueError("Setting value must be text or a number")
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (name, text, utc_now_iso()),
            )

    def delete_app_setting(self, key: str) -> bool:
        name = self._setting_name(key)
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM app_settings WHERE key = ?", (name,)
            )
        return cursor.rowcount > 0

    @staticmethod
    def _voice_mode(mode: str) -> str:
        value = mode.strip().lower() if isinstance(mode, str) else ""
        if value not in VOICE_MODES:
            raise ValueError(
                "mode must be one of: " + ", ".join(sorted(VOICE_MODES))
            )
        return value

    @staticmethod
    def _voice_style(style: str) -> str:
        value = style.strip().lower() if isinstance(style, str) else ""
        if value not in VOICE_STYLES:
            raise ValueError(
                "style must be one of: " + ", ".join(sorted(VOICE_STYLES))
            )
        return value

    def create_voice_conversation(
        self, mode: str, style: str, title: str = ""
    ) -> str:
        """Create an opt-in saved voice conversation and return its id."""
        mode = self._voice_mode(mode)
        style = self._voice_style(style)
        if not isinstance(title, str):
            raise ValueError("title must be text")
        cleaned_title = title.strip()[:MAX_VOICE_TITLE_LENGTH]
        conversation_id = uuid.uuid4().hex
        now = utc_now_iso()
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO voice_conversations (
                    id, created_at, updated_at, ended_at, mode, style, title,
                    message_count
                ) VALUES (?, ?, ?, NULL, ?, ?, ?, 0)
                """,
                (conversation_id, now, now, mode, style, cleaned_title),
            )
        return conversation_id

    def add_voice_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *,
        emotion_primary: str | None = None,
        emotion_confidence: float | None = None,
        emotion_source: str | None = None,
        crisis: bool = False,
        safety_level: str | None = None,
        support_message: str | None = None,
    ) -> int:
        """Append one user or assistant message to a saved conversation."""
        if role not in {"user", "assistant"}:
            raise ValueError("role must be 'user' or 'assistant'")
        if not isinstance(content, str):
            raise ValueError("content must be text")
        text = content.strip()
        if not text:
            raise ValueError("content must not be empty")
        if len(text) > MAX_VOICE_MESSAGE_LENGTH:
            raise ValueError(
                f"content must be {MAX_VOICE_MESSAGE_LENGTH} characters or fewer"
            )
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise ValueError("conversation_id must not be empty")
        confidence = (
            float(emotion_confidence) if emotion_confidence is not None else None
        )
        now = utc_now_iso()
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM voice_conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if exists is None:
                raise ValueError("Voice conversation not found")
            cursor = connection.execute(
                """
                INSERT INTO voice_messages (
                    conversation_id, role, content, created_at,
                    emotion_primary, emotion_confidence, emotion_source,
                    crisis, safety_level, support_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    text,
                    now,
                    emotion_primary,
                    confidence,
                    emotion_source,
                    1 if crisis else 0,
                    safety_level,
                    support_message,
                ),
            )
            connection.execute(
                """
                UPDATE voice_conversations
                SET message_count = message_count + 1, updated_at = ?
                WHERE id = ?
                """,
                (now, conversation_id),
            )
        return int(cursor.lastrowid)

    def finalize_voice_conversation(self, conversation_id: str) -> bool:
        """Mark a saved voice conversation as ended and refresh its count."""
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise ValueError("conversation_id must not be empty")
        now = utc_now_iso()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE voice_conversations
                SET ended_at = ?,
                    updated_at = ?,
                    message_count = (
                        SELECT COUNT(*) FROM voice_messages
                        WHERE conversation_id = ?
                    )
                WHERE id = ?
                """,
                (now, now, conversation_id, conversation_id),
            )
        return cursor.rowcount > 0

    def update_voice_conversation_style(
        self, conversation_id: str, style: str
    ) -> bool:
        style = self._voice_style(style)
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE voice_conversations
                SET style = ?, updated_at = ?
                WHERE id = ?
                """,
                (style, utc_now_iso(), conversation_id),
            )
        return cursor.rowcount > 0

    def list_voice_conversations(self, limit: int = 50) -> list[dict]:
        """List saved voice conversations, newest first."""
        if not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM voice_conversations
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def count_voice_conversations(self) -> int:
        """Return the number of saved voice conversations."""
        with self.connect() as connection:
            return int(
                connection.execute(
                    "SELECT COUNT(*) FROM voice_conversations"
                ).fetchone()[0]
            )

    def get_voice_conversation(self, conversation_id: str) -> dict | None:
        """Return one saved voice conversation with its messages."""
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise ValueError("conversation_id must not be empty")
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM voice_conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None:
                return None
            messages = connection.execute(
                """
                SELECT * FROM voice_messages
                WHERE conversation_id = ?
                ORDER BY id
                """,
                (conversation_id,),
            ).fetchall()
        data = dict(row)
        data["messages"] = [dict(message) for message in messages]
        return data

    def delete_voice_conversation(self, conversation_id: str) -> bool:
        """Delete one saved conversation and its messages."""
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise ValueError("conversation_id must not be empty")
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM voice_conversations WHERE id = ?",
                (conversation_id,),
            )
        return cursor.rowcount > 0

    def clear_voice_conversations(self) -> int:
        """Delete every saved voice conversation and return the count removed."""
        with self.connect() as connection:
            count = int(
                connection.execute(
                    "SELECT COUNT(*) FROM voice_conversations"
                ).fetchone()[0]
            )
            connection.execute("DELETE FROM voice_conversations")
        return count

    # ------------------------------------------------------------ user profile

    @staticmethod
    def _profile_row(row):
        if row is None:
            return None
        data = dict(row)
        for key in (
            "interests", "hobbies", "goals", "favorite_activities",
            "topics_enjoy", "wellness_goals", "dislikes",
        ):
            raw = data.get(key)
            if isinstance(raw, str) and raw:
                try:
                    parsed = json.loads(raw)
                except (TypeError, ValueError):
                    parsed = []
                data[key] = [str(item) for item in parsed if isinstance(item, str)]
            else:
                data[key] = []
        data["onboarding_complete"] = bool(data.get("onboarding_complete"))
        return data

    def get_user_profile(self):
        """Return the single local user profile, if it exists."""
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        return self._profile_row(row)

    def upsert_user_profile(self, profile):
        """Create or update the single local user profile."""
        now = utc_now_iso()
        existing = self.get_user_profile()
        created_at = str(existing.get("created_at")) if existing else now

        def text_value(key, default="", max_len=200):
            value = profile.get(key, default)
            if not isinstance(value, str):
                raise ValueError(f"{key} must be text")
            return value.strip()[:max_len]

        def list_value(key, max_items=20, max_len=60):
            value = profile.get(key, [])
            if isinstance(value, str):
                parts = [part.strip() for part in value.replace("\n", ",").split(",")]
            elif isinstance(value, list):
                parts = [str(item).strip() for item in value]
            else:
                raise ValueError(f"{key} must be a list")
            cleaned = []
            for part in parts:
                if not part:
                    continue
                part = part[:max_len]
                if part.lower() not in {c.lower() for c in cleaned}:
                    cleaned.append(part)
            if len(cleaned) > max_items:
                raise ValueError(f"{key} can have at most {max_items} items")
            return json.dumps(cleaned, ensure_ascii=False)

        display_name = text_value("display_name", max_len=80)
        preferred_language = text_value("preferred_language", "English", max_len=40) or "English"
        communication_style = text_value("communication_style", "Gentle and supportive", max_len=60) or "Gentle and supportive"
        encouragement_style = text_value("encouragement_style", "Warm and practical", max_len=60) or "Warm and practical"
        bio = text_value("bio", max_len=500)
        onboarding_complete = 1 if bool(profile.get("onboarding_complete")) else 0
        payload = (
            1, display_name, preferred_language, communication_style, encouragement_style,
            list_value("interests"), list_value("hobbies"), list_value("goals"),
            list_value("favorite_activities"), list_value("topics_enjoy"),
            list_value("wellness_goals"), list_value("dislikes"),
            bio, onboarding_complete, created_at, now,
        )
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO user_profile (
                    id, display_name, preferred_language, communication_style,
                    encouragement_style, interests, hobbies, goals, favorite_activities,
                    topics_enjoy, wellness_goals, dislikes, bio, onboarding_complete,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    display_name=excluded.display_name,
                    preferred_language=excluded.preferred_language,
                    communication_style=excluded.communication_style,
                    encouragement_style=excluded.encouragement_style,
                    interests=excluded.interests,
                    hobbies=excluded.hobbies,
                    goals=excluded.goals,
                    favorite_activities=excluded.favorite_activities,
                    topics_enjoy=excluded.topics_enjoy,
                    wellness_goals=excluded.wellness_goals,
                    dislikes=excluded.dislikes,
                    bio=excluded.bio,
                    onboarding_complete=excluded.onboarding_complete,
                    updated_at=excluded.updated_at
                """,
                payload,
            )
        result = self.get_user_profile()
        assert result is not None
        return result

    def delete_user_profile(self) -> bool:
        """Delete the local user profile."""
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM user_profile WHERE id = 1")
            return cursor.rowcount > 0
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
