from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from database.db import Database
from utils.helpers import utc_today_iso


def test_initialize_creates_schema_and_sets_version(tmp_path: Path) -> None:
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
        version = connection.execute("PRAGMA user_version").fetchone()[0]
    assert {"moods", "journal_entries", "memories", "consent_settings", "app_settings"} <= tables
    assert {
        "thought_reframing_exercises",
        "wellness_reports",
        "wellness_report_journal_entries",
        "wellness_report_thought_exercises",
        "voice_conversations",
        "voice_messages",
    } <= tables
    assert version == 6


def test_initialize_is_idempotent(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    db.initialize()
    assert db.mood_count() == 0


def test_v3_migration_preserves_existing_records(tmp_path: Path) -> None:
    db = Database(tmp_path / "v3.db")
    db.initialize()
    db.add_mood(7, "pre-migration note", entry_date="2026-11-30")
    db.add_journal_entry("2026-11-30", "Existing", "Existing private text")
    with db.connect() as connection:
        connection.execute("DROP TABLE wellness_report_journal_entries")
        connection.execute("DROP TABLE wellness_report_thought_exercises")
        connection.execute("DROP TABLE wellness_reports")
        connection.execute("DROP TABLE thought_reframing_exercises")
        connection.execute("PRAGMA user_version = 3")

    db.initialize()

    assert db.get_moods(limit=None)[0]["note"] == "pre-migration note"
    assert db.get_journal_entries(limit=None)[0]["content"] == "Existing private text"
    assert db.get_thought_reframing_exercises() == []
    with db.connect() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6


def test_add_and_read_moods_with_wellbeing_fields(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()

    assert db.mood_count() == 0
    first = db.add_mood(
        7,
        "  a quiet morning  ",
        stress_level=6,
        sleep_hours=7.5,
        sleep_quality=4,
        emotions=["anxiety", "stress"],
        entry_date="2026-12-01",
    )
    second = db.add_mood(2, entry_date="2026-12-02")

    assert first == 1
    assert second == 2
    assert db.mood_count() == 2
    entries = db.get_moods()
    assert [entry["score"] for entry in entries] == [2, 7]
    assert entries[1]["note"] == "a quiet morning"
    assert entries[1]["stress_level"] == 6
    assert entries[1]["sleep_hours"] == 7.5
    assert entries[1]["sleep_quality"] == 4
    assert entries[1]["emotions"] == ["anxiety", "stress"]
    assert entries[1]["entry_date"] == "2026-12-01"
    assert entries[0]["stress_level"] is None
    assert entries[0]["emotions"] == []
    assert entries[0]["created_at"]


def test_mood_date_lookup_update_and_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    mood_id = db.add_mood(5, "first", entry_date="2026-12-01")

    found = db.get_mood_by_date("2026-12-01")
    assert found is not None and found["id"] == mood_id

    assert db.update_mood(
        mood_id,
        8,
        "updated",
        stress_level=3,
        sleep_hours=8.0,
        sleep_quality=5,
        emotions=["happiness"],
        entry_date="2026-12-01",
    )
    updated = db.get_mood(mood_id)
    assert updated is not None
    assert updated["score"] == 8
    assert updated["note"] == "updated"
    assert updated["emotions"] == ["happiness"]

    assert db.delete_mood(mood_id) is True
    assert db.get_mood(mood_id) is None
    assert db.delete_mood(mood_id) is False


def test_moods_filter_by_date_range(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    db.add_mood(4, entry_date="2026-11-01")
    db.add_mood(6, entry_date="2026-11-15")
    db.add_mood(9, entry_date="2026-12-01")

    entries = db.get_moods(since="2026-11-10", until="2026-11-30")
    assert [entry["score"] for entry in entries] == [6]


def test_invalid_mood_inputs_are_rejected(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    with pytest.raises(ValueError):
        db.add_mood(11)
    with pytest.raises(ValueError):
        db.add_mood(5, stress_level=11)
    with pytest.raises(ValueError):
        db.add_mood(5, sleep_hours=25)
    with pytest.raises(ValueError):
        db.get_moods(0)


def test_legacy_one_to_five_schema_is_migrated_without_data_loss(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(db_path)
    connection.executescript(
        """
        CREATE TABLE moods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
            note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX idx_moods_created_at ON moods(created_at);
        INSERT INTO moods (created_at, score, note)
        VALUES ('2026-11-20T10:00:00+00:00', 3, 'legacy low');
        """
    )
    connection.commit()
    connection.close()

    db = Database(db_path)
    db.initialize()

    entries = db.get_moods()
    assert len(entries) == 1
    assert entries[0]["score"] == 3
    assert entries[0]["note"] == "legacy low"
    assert entries[0]["entry_date"] == "2026-11-20"
    assert entries[0]["emotions"] == []
    assert db.add_mood(10, entry_date="2026-12-01") == 2


def test_journal_crud_search_and_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    assert db.journal_count() == 0

    entry_id = db.add_journal_entry(
        "2026-12-01",
        "  A difficult day  ",
        "  I felt heard after a walk.  ",
        emotions=["sadness", "happiness"],
    )
    assert entry_id == 1
    entry = db.get_journal_entry(entry_id)
    assert entry is not None
    assert entry["title"] == "A difficult day"
    assert entry["content"] == "I felt heard after a walk."
    assert entry["emotions"] == ["sadness", "happiness"]

    assert db.update_journal_entry(
        entry_id, "2026-12-02", "Better", "A calmer evening.", emotions=["happiness"]
    )
    assert db.get_journal_entry(entry_id)["entry_date"] == "2026-12-02"

    assert len(db.get_journal_entries(search="calmer")) == 1
    assert db.get_journal_entries(search="missing") == []
    assert db.delete_journal_entry(entry_id) is True
    assert db.journal_count() == 0


def test_memory_crud_and_consent(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()

    assert db.get_consent("memory") is False
    db.set_consent("memory", True)
    assert db.get_consent("memory") is True

    memory_id = db.add_memory("  likes morning walks  ", category="preference")
    memories = db.get_memories()
    assert len(memories) == 1
    assert memories[0]["content"] == "likes morning walks"
    assert memories[0]["category"] == "preference"

    db.update_memory(memory_id, "prefers evening walks", category="preference")
    assert db.get_memories()[0]["content"] == "prefers evening walks"

    assert db.delete_memory(memory_id) is True
    assert db.memory_count() == 0

    db.add_memory("one")
    db.add_memory("two")
    assert db.clear_memories() == 2
    assert db.memory_count() == 0

    db.set_consent("memory", False)
    assert db.get_consent("memory") is False


def test_add_memory_requires_non_empty_content(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    with pytest.raises(ValueError):
        db.add_memory("   ")
    with pytest.raises(ValueError):
        db.add_journal_entry("2026-12-01", "title", "   ")


def test_entry_date_defaults_to_today(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    db.add_mood(5)
    assert db.get_moods()[0]["entry_date"] == utc_today_iso()


def test_clear_all_user_data_resets_counts_and_consent(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    db.add_mood(5, entry_date="2026-12-01")
    db.add_journal_entry("2026-12-01", "title", "private body")
    db.set_consent("memory", True)
    db.add_memory("likes tea")
    exercise_id = db.add_thought_reframing(
        "A difficult moment",
        "I cannot handle this",
        "anxiety",
        7,
        "I felt overwhelmed",
        "I have managed before",
        ["catastrophizing"],
        "This feels hard, and I can take one step.",
    )
    db.create_wellness_report(
        "2026-12-01",
        "2099-12-31",
        "A brief summary.",
        selected_journal_ids=[1],
        selected_exercise_ids=[exercise_id],
    )
    db.upsert_user_profile({"display_name": "Alex", "interests": ["music"]})
    medication_id = db.add_medication("Example medication")
    db.add_medication_checkin(medication_id, "missed", missed_reason="Forgot")
    db.add_symptom_entry("Headache", 4)
    goal_id = db.add_wellness_goal("Attend class")
    db.update_wellness_goal(
        goal_id, title="Attend class", status="Improving", progress_note="Went once"
    )
    db.add_prescriber_question("What should I ask?", pinned=True)
    db.save_clinic_contact(
        clinic_name="Clinic", prescriber_name="", phone="", email=""
    )

    result = db.clear_all_user_data()

    assert result == {
        "moods": 1,
        "journal": 1,
        "memories": 1,
        "thought_reframing": 1,
        "wellness_reports": 1,
        "profile": 1,
        "voice_conversations": 0,
        "medications": 1,
        "symptoms": 1,
        "wellness_goals": 1,
        "prescriber_questions": 1,
    }
    assert db.mood_count() == 0
    assert db.journal_count() == 0
    assert db.memory_count() == 0
    assert db.get_thought_reframing_exercises() == []
    assert db.get_wellness_reports() == []
    assert db.get_user_profile() is None
    assert db.get_consent("memory") is False
    assert db.get_medications() == []
    assert db.get_medication_checkins() == []
    assert db.get_symptom_entries() == []
    assert db.get_wellness_goals() == []
    assert db.get_wellness_goal_updates() == []
    assert db.get_prescriber_questions() == []
    assert db.get_clinic_contact() is None


def test_v4_database_migrates_to_v5_without_data_loss(tmp_path: Path) -> None:
    db = Database(tmp_path / "v4.db")
    db.initialize()
    db.add_mood(7, "keep me", entry_date="2026-12-01")
    with db.connect() as connection:
        connection.execute("DROP TABLE voice_messages")
        connection.execute("DROP TABLE voice_conversations")
        connection.execute("PRAGMA user_version = 4")
    db.initialize()
    with db.connect() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
    assert db.get_moods(limit=None)[0]["note"] == "keep me"


def test_app_settings_roundtrip_and_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "settings.db")
    db.initialize()
    assert db.get_app_setting("voice_speed", "1.0") == "1.0"
    db.set_app_setting("voice_speed", 1.2)
    db.set_app_setting("voice_autoplay", False)
    assert db.get_app_setting("voice_speed") == "1.2"
    assert db.get_app_setting("voice_autoplay") == "0"
    assert db.delete_app_setting("voice_speed") is True
    assert db.get_app_setting("voice_speed") is None


def test_voice_conversation_lifecycle(tmp_path: Path) -> None:
    db = Database(tmp_path / "voice.db")
    db.initialize()
    cid = db.create_voice_conversation("companion", "empathetic", "A hard day")
    assert len(cid) == 32
    db.add_voice_message(cid, "user", "I feel low", emotion_primary="sadness",
                         emotion_confidence=0.6, emotion_source="explicit",
                         safety_level="none")
    db.add_voice_message(cid, "assistant", "I'm here.", crisis=True,
                         safety_level="crisis", support_message="support")
    assert db.finalize_voice_conversation(cid) is True
    conversation = db.get_voice_conversation(cid)
    assert conversation["message_count"] == 2
    assert conversation["ended_at"] is not None
    assert [m["role"] for m in conversation["messages"]] == ["user", "assistant"]
    assert conversation["messages"][1]["crisis"] == 1
    assert db.list_voice_conversations()[0]["id"] == cid
    assert db.delete_voice_conversation(cid) is True
    assert db.get_voice_conversation(cid) is None


def test_voice_mode_and_style_are_validated(tmp_path: Path) -> None:
    db = Database(tmp_path / "voice.db")
    db.initialize()
    with pytest.raises(ValueError):
        db.create_voice_conversation("phone", "empathetic")
    with pytest.raises(ValueError):
        db.create_voice_conversation("companion", "")
    cid = db.create_voice_conversation("walk_talk", "coach")
    assert db.update_voice_conversation_style(cid, "guide") is True
    assert db.get_voice_conversation(cid)["style"] == "guide"


def test_clear_all_user_data_includes_voice(tmp_path: Path) -> None:
    db = Database(tmp_path / "voice.db")
    db.initialize()
    cid = db.create_voice_conversation("companion", "empathetic")
    db.add_voice_message(cid, "user", "hello")
    counts = db.clear_all_user_data()
    assert counts["voice_conversations"] == 1
    assert db.list_voice_conversations() == []
    with db.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM voice_messages").fetchone()[0] == 0


def test_v5_database_migrates_without_losing_existing_data(tmp_path: Path) -> None:
    db = Database(tmp_path / "v5.db")
    db.initialize()
    mood_id = db.add_mood(7, "keep this", entry_date="2026-12-01")
    with db.connect() as connection:
        for table in (
            "medication_events", "medication_checkins", "symptom_entries",
            "wellness_goal_updates", "prescriber_questions", "clinic_contact",
            "wellness_goals", "medications",
        ):
            connection.execute(f"DROP TABLE {table}")
        connection.execute("PRAGMA user_version = 5")

    db.initialize()

    assert db.get_mood(mood_id)["note"] == "keep this"
    with db.connect() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='medications'"
        ).fetchone()


def test_medication_events_checkins_and_corrections_preserve_history(tmp_path: Path) -> None:
    db = Database(tmp_path / "followup.db")
    db.initialize()
    medication_id = db.add_medication(
        "Example medication", started_on="2026-11-01", dose="10", dose_unit="mg"
    )
    assert db.update_medication(medication_id, dose="12", prescriber="Dr Example")
    assert db.get_medication(medication_id)["dose"] == "12"
    assert db.get_medication(medication_id)["prescriber"] == "Dr Example"
    with pytest.raises(ValueError, match="already exists"):
        db.add_medication("example medication", started_on="2026-11-01")
    event_id = db.add_medication_event(
        medication_id, "20 mg", previous_dose="10 mg", effective_on="2026-11-10"
    )
    db.add_medication_event(
        medication_id, "15 mg", previous_dose="10 mg",
        effective_on="2026-11-10", correction_of_id=event_id, context="Correction",
    )
    db.add_medication_checkin(
        medication_id, "missed", checked_at="2026-11-11T08:00:00+00:00",
        missed_reason="Forgot",
    )
    db.add_medication_checkin(
        medication_id, "prefer_not_to_say", checked_at="2026-11-12T08:00:00+00:00"
    )
    for reason in (
        "Felt worse", "Could not get a refill", "Cost or affordability",
        "Schedule or routine disruption", "Difficulty accessing medication",
        "Concern about side effects", "Other", "Prefer not to say",
    ):
        db.add_medication_checkin(
            medication_id, "missed", missed_reason=reason,
            checked_at="2026-11-13T08:00:00+00:00",
        )

    events = db.get_medication_events()
    checkins = db.get_medication_checkins()
    assert [event["event_type"] for event in events] == ["dose_change", "correction"]
    assert events[0]["new_dose"] == "20 mg"
    assert events[1]["correction_of_id"] == event_id
    assert [row["status"] for row in checkins] == [
        "missed", "prefer_not_to_say", *("missed" for _ in range(8))
    ]
    assert len(db.get_medication_checkins(since="2026-11-12")) == 9
    assert {
        row["missed_reason"] for row in checkins if row["missed_reason"]
    } == {
        "Forgot", "Felt worse", "Could not get a refill", "Cost or affordability",
        "Schedule or routine disruption", "Difficulty accessing medication",
        "Concern about side effects", "Other", "Prefer not to say",
    }
    with pytest.raises(ValueError, match="only valid"):
        db.add_medication_checkin(medication_id, "taken", missed_reason="Forgot")


def test_symptoms_goals_questions_contact_and_no_checkin_semantics(tmp_path: Path) -> None:
    db = Database(tmp_path / "followup.db")
    db.initialize()
    symptom_id = db.add_symptom_entry(
        "Nausea", 5, occurred_at="2026-11-11T09:30:00+00:00",
        daily_impact="Skipped breakfast",
    )
    assert db.get_symptom_entries()[0]["daily_impact"] == "Skipped breakfast"
    assert db.update_symptom_entry(
        symptom_id, "Nausea", 4, daily_impact="Ate a small breakfast"
    )
    assert db.get_symptom_entries()[0]["id"] == symptom_id

    goal_id = db.add_wellness_goal("Eat breakfast regularly")
    assert db.update_wellness_goal(
        goal_id, title="Eat breakfast regularly", status="Working towards it",
        progress_note="A few times this week",
    )
    assert [row["status"] for row in db.get_wellness_goal_updates()] == [
        "Not started", "Working towards it"
    ]

    first = db.add_prescriber_question("What should I do if I miss a dose?", pinned=True)
    second = db.add_prescriber_question("When is my next review?", pinned=True)
    questions = db.get_prescriber_questions()
    assert sum(int(row["pinned"]) for row in questions) == 1
    assert next(row for row in questions if row["id"] == second)["pinned"] == 1
    assert db.update_prescriber_question(
        first, "What should I do if I miss a dose?", answered=True, pinned=False
    )
    assert next(row for row in db.get_prescriber_questions() if row["id"] == first)["answered"] == 1
    assert db.delete_prescriber_question(second)

    db.save_clinic_contact(
        clinic_name="Clinic", prescriber_name="Dr Example", phone="+1 555 123 4567",
        email="care@example.com",
    )
    assert db.get_clinic_contact()["email"] == "care@example.com"
    db.save_clinic_contact(
        clinic_name="Updated Clinic", prescriber_name="Dr Example", phone="555 123 4567"
    )
    assert db.get_clinic_contact()["clinic_name"] == "Updated Clinic"
    with pytest.raises(ValueError, match="valid email"):
        db.save_clinic_contact(
            clinic_name="", prescriber_name="", phone="", email="bad email"
        )
    with pytest.raises(ValueError, match="valid email"):
        db.save_clinic_contact(
            clinic_name="", prescriber_name="", phone="",
            email="user@example.com](https://example.net)",
        )
    assert db.delete_clinic_contact()
    assert db.get_clinic_contact() is None

    medication_id = db.add_medication("Another medication")
    assert db.get_medication_checkins() == []
    assert db.get_medications()[0]["id"] == medication_id
    assert db.delete_symptom_entry(symptom_id)
