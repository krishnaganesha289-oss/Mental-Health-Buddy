from __future__ import annotations

from database.db import Database
from modules.medication_wellness import (
    build_followup_report,
    build_unified_timeline,
)
from utils.helpers import utc_today_iso


def test_unified_timeline_merges_recorded_categories_and_filters_dates(tmp_path) -> None:
    db = Database(tmp_path / "followup.db")
    db.initialize()
    medication_id = db.add_medication(
        "Example medication", started_on="2026-11-01", dose="10 mg"
    )
    db.add_medication_event(
        medication_id, "20 mg", previous_dose="10 mg", effective_on="2026-11-05"
    )
    db.add_medication_checkin(
        medication_id, "missed", checked_at="2026-11-06T08:00:00+00:00",
        missed_reason="Forgot",
    )
    db.add_symptom_entry(
        "Nausea", 4, occurred_at="2026-11-07T09:00:00+00:00",
        daily_impact="Skipped breakfast",
    )
    db.add_mood(6, entry_date="2026-11-08", sleep_hours=7)
    goal_id = db.add_wellness_goal("Attend class")
    db.update_wellness_goal(
        goal_id, title="Attend class", status="Improving", progress_note="Went once"
    )

    events = build_unified_timeline(
        db, "2026-11-05", "2026-11-08",
        ["Dose change", "Dose check-in", "Symptom", "Mood", "Sleep", "Goal progress"],
    )

    assert [event["date"] for event in events] == sorted(event["date"] for event in events)
    assert [event["category"] for event in events] == [
        "Dose change", "Dose check-in", "Symptom", "Mood", "Sleep",
    ]
    assert "Forgot" in events[1]["details"]
    assert "Skipped breakfast" in events[2]["details"]
    assert build_unified_timeline(db, "2026-11-01", "2026-11-01")[0]["category"] == "Medication"
    assert build_unified_timeline(db, "2026-11-09", "2026-11-10") == []
    db.add_medication_event(
        medication_id, "30 mg", previous_dose="20 mg", effective_on=None
    )
    unknown_date_event = build_unified_timeline(
        db, utc_today_iso(), utc_today_iso(), ["Dose change"]
    )[0]
    assert "effective date unknown" in unknown_date_event["title"]
    assert "recorded on" in unknown_date_event["details"]


def test_followup_report_is_deterministic_and_excludes_journal_by_default(tmp_path) -> None:
    db = Database(tmp_path / "report.db")
    db.initialize()
    medication_id = db.add_medication(
        "Example medication", started_on="2026-11-01", dose="10 mg"
    )
    db.add_medication("Second medication", started_on="2026-11-02")
    db.add_medication("Future medication", started_on="2026-11-20")
    db.add_medication_event(
        medication_id, "20 mg", previous_dose="10 mg", effective_on="2026-11-04"
    )
    db.add_medication_checkin(
        medication_id, "missed", checked_at="2026-11-05T08:00:00+00:00"
    )
    db.add_symptom_entry(
        "Nausea", 5, occurred_at="2026-11-06T08:00:00+00:00",
        daily_impact="Skipped breakfast twice this week",
    )
    db.add_mood(7, entry_date="2026-11-07", sleep_hours=7.5)
    db.add_prescriber_question("What should I do if I miss a dose?", pinned=True)
    db.add_journal_entry(
        "2026-11-07", "Private entry", "PRIVATE JOURNAL TEXT"
    )
    sections = [
        "Medication history", "Dose check-ins", "Symptoms and daily impact",
        "Mood and sleep", "Questions for my prescriber",
    ]

    report, daily_mood = build_followup_report(
        db, "2026-11-01", "2026-11-10", sections=sections,
        generated_on="2026-11-10",
    )

    assert "10 mg → 20 mg" in report
    assert "Reason:" not in report
    assert "Second medication in this period; status is unknown, not a missed dose." in report
    assert "Second medication, Future medication" not in report
    assert "Skipped breakfast twice this week" in report
    assert "PRIVATE JOURNAL TEXT" not in report
    assert "Priority" in report
    assert daily_mood == [{"date": "2026-11-07", "score": 7.0}]

    selected_report, _ = build_followup_report(
        db, "2026-11-01", "2026-11-10",
        sections=["Selected journal excerpts"],
        journal_excerpts=["Reviewed exact excerpt"],
    )
    assert "Reviewed exact excerpt" in selected_report
    assert "PRIVATE JOURNAL TEXT" not in selected_report
    assert "Medication history" not in selected_report
