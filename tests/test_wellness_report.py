from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from core.ollama_client import OllamaUnavailableError
from database.db import Database
from modules.wellness_report import (
    REPORT_DISCLAIMER,
    build_report_markdown,
    collect_report_data,
    create_pdf,
    generate_neutral_summary,
    report_has_content,
    try_generate_neutral_summary,
)


class FakeClient:
    def __init__(self, response: str = "The selected records include varied moods.") -> None:
        self.response = response
        self.messages = None

    def chat(self, messages):
        self.messages = messages
        return self.response


def test_empty_report_notes_missing_data_and_still_exports_pdf(tmp_path: Path) -> None:
    db = Database(tmp_path / "empty.db")
    db.initialize()
    data = collect_report_data(db, "2026-11-01", "2026-11-14")

    assert not report_has_content(data)
    markdown = build_report_markdown(data, None, generated_on="2026-11-14")
    assert "Insufficient data" in markdown
    assert "AI summary unavailable" in markdown
    assert REPORT_DISCLAIMER in markdown
    pdf = create_pdf(markdown, data.daily_mood, data.start_date, data.end_date, "2026-11-14")
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_report_filters_dates_averages_mood_and_counts_tags(tmp_path: Path) -> None:
    db = Database(tmp_path / "range.db")
    db.initialize()
    db.add_mood(4, entry_date="2026-11-01", emotions=["sadness"])
    db.add_mood(8, entry_date="2026-11-01", emotions=["anxiety"])
    db.add_mood(
        9,
        entry_date="2026-11-15",
        stress_level=6,
        sleep_hours=7.5,
        sleep_quality=4,
        emotions=["happiness"],
    )
    db.add_mood(2, entry_date="2026-11-30", stress_level=8, sleep_hours=5.5)
    db.add_journal_entry("2026-11-02", "Private title", "PRIVATE JOURNAL BODY")
    db.add_journal_entry("2026-11-16", "Outside range", "Not in this report")

    data = collect_report_data(db, "2026-11-01", "2026-11-15")
    assert len(data.moods) == 3
    assert data.daily_mood == [
        {"date": "2026-11-01", "score": 6.0},
        {"date": "2026-11-15", "score": 9.0},
    ]
    assert data.emotion_counts == {"sadness": 1, "anxiety": 1, "happiness": 1}
    assert data.stress_values == [6]
    markdown = build_report_markdown(data, None)
    assert "| 2026-11-15 | 7.5 | 4 |" in markdown
    assert len(data.selected_journals) == 0
    assert "PRIVATE JOURNAL BODY" not in markdown


def test_only_explicitly_selected_journal_entries_reach_summary(tmp_path: Path) -> None:
    db = Database(tmp_path / "private.db")
    db.initialize()
    today = date.today().isoformat()
    selected_id = db.add_journal_entry(today, "Chosen", "A detail I selected.")
    db.add_journal_entry(today, "Not chosen", "PRIVATE UNSELECTED CONTENT")
    data = collect_report_data(
        db,
        today,
        today,
        selected_journal_ids=[selected_id],
        coping_strategies=["grounding-54321"],
    )
    client = FakeClient()
    summary = generate_neutral_summary(client, data)

    assert summary == client.response
    assert "A detail I selected." in client.messages[1]["content"]
    assert "PRIVATE UNSELECTED CONTENT" not in client.messages[1]["content"]
    assert "selected_journal_highlights" in client.messages[1]["content"]
    assert "5-4-3-2-1 grounding" in client.messages[1]["content"]
    assert "5-4-3-2-1 grounding" in build_report_markdown(data, summary)


def test_report_metadata_preserves_selected_content_relationships(
    tmp_path: Path,
) -> None:
    db = Database(tmp_path / "metadata.db")
    db.initialize()
    today = date.today().isoformat()
    journal_id = db.add_journal_entry(today, "Highlight", "Selected body")
    exercise_id = db.add_thought_reframing(
        "A moment",
        "A thought",
        "anxiety",
        5,
        "",
        "",
        [],
        "A balanced view.",
    )
    report_id = db.create_wellness_report(
        today,
        today,
        "Neutral summary.",
        selected_journal_ids=[journal_id],
        selected_exercise_ids=[exercise_id],
        personal_reflection="I want to take a pause.",
        coping_strategies=["grounding-54321"],
    )

    saved = db.get_wellness_report(report_id)
    assert saved is not None
    assert saved["selected_journal_ids"] == [journal_id]
    assert saved["selected_exercise_ids"] == [exercise_id]
    assert saved["personal_reflection"] == "I want to take a pause."
    assert saved["coping_strategies"] == ["grounding-54321"]

    db.delete_journal_entry(journal_id)
    assert db.get_wellness_report(report_id)["selected_journal_ids"] == []
    assert db.delete_wellness_report(report_id)
    assert db.get_wellness_report(report_id) is None


def test_report_selection_outside_range_is_rejected(tmp_path: Path) -> None:
    db = Database(tmp_path / "validation.db")
    db.initialize()
    journal_id = db.add_journal_entry("2026-11-02", "Outside", "Not in range")
    with pytest.raises(ValueError, match="date range"):
        db.create_wellness_report(
            "2026-11-01",
            "2026-11-01",
            None,
            selected_journal_ids=[journal_id],
        )


def test_ollama_unavailable_returns_explicit_report_fallback(tmp_path: Path) -> None:
    db = Database(tmp_path / "unavailable.db")
    db.initialize()
    db.add_mood(6, entry_date="2026-11-01")
    data = collect_report_data(db, "2026-11-01", "2026-11-01")

    class UnavailableClient:
        def chat(self, messages):
            raise OllamaUnavailableError("Ollama is unavailable")

    summary, error = try_generate_neutral_summary(UnavailableClient(), data)
    assert summary is None
    assert error == "Ollama is unavailable"
    markdown = build_report_markdown(data, summary)
    assert "AI summary unavailable" in markdown


def test_pdf_includes_mood_chart_and_disclaimer(tmp_path: Path) -> None:
    db = Database(tmp_path / "pdf.db")
    db.initialize()
    db.add_mood(4, entry_date="2026-11-01")
    db.add_mood(8, entry_date="2026-11-02")
    data = collect_report_data(db, "2026-11-01", "2026-11-02")
    markdown = build_report_markdown(data, "Two mood check-ins were recorded.")

    pdf = create_pdf(
        markdown + "\n\nA café reflection 🫶.",
        data.daily_mood,
        data.start_date,
        data.end_date,
        "2026-11-03",
    )
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000
