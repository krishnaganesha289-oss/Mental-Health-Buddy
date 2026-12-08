from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from database.db import Database
from modules.analytics import (
    OBSERVATION_DISCLAIMER,
    checkin_frame,
    checkin_streak,
    daily_summary,
    emotion_distribution,
    filter_by_range,
    journal_activity,
    monthly_summary,
    mood_band_summary,
    mood_calendar_month,
    observations,
    sleep_mood_correlation,
    stress_trend,
    today_summary,
    weekly_summary,
    weekly_summary_facts,
)


def make_entry(
    score: int,
    entry_date: str,
    *,
    stress: int | None = None,
    sleep: float | None = None,
    emotions: list[str] | None = None,
    entry_id: int = 1,
) -> dict[str, object]:
    return {
        "id": entry_id,
        "created_at": f"{entry_date}T10:00:00+00:00",
        "entry_date": entry_date,
        "score": score,
        "stress_level": stress,
        "sleep_hours": sleep,
        "sleep_quality": None,
        "note": "",
        "emotions": emotions or [],
        "updated_at": f"{entry_date}T10:00:00+00:00",
    }


ENTRIES = [
    make_entry(4, "2026-11-01", stress=8, sleep=5.0, emotions=["sadness"], entry_id=1),
    make_entry(6, "2026-11-15", stress=6, sleep=7.0, emotions=["anxiety"], entry_id=2),
    make_entry(8, "2026-12-01", stress=4, sleep=8.0, emotions=["happiness", "anxiety"], entry_id=3),
    make_entry(9, "2026-12-02", stress=3, sleep=8.5, emotions=["happiness"], entry_id=4),
]


def test_empty_frame_has_stable_columns() -> None:
    frame = checkin_frame([])
    assert frame.empty
    assert {"entry_date", "mood", "stress", "sleep_hours", "emotions"} <= set(frame.columns)


def test_daily_summary_averages_values() -> None:
    summary = daily_summary(ENTRIES)
    assert list(summary["checkins"]) == [1, 1, 1, 1]
    assert summary.loc[summary["entry_date"] == "2026-12-01", "mood"].iloc[0] == 8


def test_weekly_and_monthly_summaries() -> None:
    weekly = weekly_summary(ENTRIES)
    monthly = monthly_summary(ENTRIES)
    assert len(weekly) >= 3
    assert len(monthly) == 2
    assert monthly["mood"].iloc[-1] == pytest.approx(8.5)


def test_emotion_distribution_counts_tags() -> None:
    distribution = emotion_distribution(ENTRIES)
    assert distribution["anxiety"] == 2
    assert distribution["happiness"] == 2
    assert distribution["sadness"] == 1


def test_emotion_distribution_ignores_unsupported_legacy_tags() -> None:
    assert emotion_distribution(
        [{"emotions": ["mixed", "neutrality", "unmapped-emotion"]}]
    ) == {"mixed": 1, "neutrality": 1}


def test_stress_trend_and_sleep_correlation() -> None:
    trend = stress_trend(ENTRIES)
    assert list(trend["stress"]) == [8.0, 6.0, 4.0, 3.0]
    assert sleep_mood_correlation(ENTRIES) == pytest.approx(0.99, abs=0.02)


def test_correlation_requires_enough_data() -> None:
    assert sleep_mood_correlation(ENTRIES[:2]) is None


def test_observations_cover_empty_and_insufficient_data() -> None:
    assert observations([])[0].startswith("No check-ins yet")
    assert "few" in " ".join(observations(ENTRIES[:1])).lower()


def test_observations_are_personalised_and_caveated() -> None:
    notes = observations(ENTRIES, today="2026-12-03")
    text = " ".join(notes)
    assert "average mood" in text.lower()
    assert "sleep" in text.lower()
    assert notes[-1] == OBSERVATION_DISCLAIMER


def test_observations_flag_high_stress() -> None:
    entries = [make_entry(3, f"2026-12-0{day}", stress=9) for day in range(1, 5)]
    assert any("stress" in note.lower() and "high" in note.lower() for note in observations(entries, today="2026-12-05"))


def test_streak_and_today_and_range_filter() -> None:
    entries = [
        make_entry(5, "2026-11-29"),
        make_entry(5, "2026-11-30"),
        make_entry(5, "2026-12-01"),
        make_entry(5, "2026-12-02"),
    ]
    assert checkin_streak(entries, today="2026-12-03") == 4
    assert today_summary(entries, today="2026-12-02")["score"] == 5
    assert len(filter_by_range(entries, days=7, today="2026-12-03")) == 4
    assert filter_by_range(entries, days=None, today="2026-12-03") == entries


def test_journal_activity_counts_days_and_entries() -> None:
    entries = [
        {"entry_date": "2026-12-01"},
        {"entry_date": "2026-12-01"},
        {"entry_date": "2026-12-02"},
    ]
    activity = journal_activity(entries)
    assert activity["entries"] == 3
    assert activity["days"] == 2
    assert activity["last_date"] == "2026-12-02"


def test_mood_bands_use_recorded_scores_and_clear_boundaries() -> None:
    entries = [
        make_entry(3, "2026-12-01", entry_id=1),
        make_entry(4, "2026-12-02", entry_id=2),
        make_entry(6, "2026-12-03", entry_id=3),
        make_entry(7, "2026-12-04", entry_id=4),
        make_entry(10, "2026-12-05", entry_id=5),
    ]
    summary = mood_band_summary(entries)
    assert list(summary["difficult"]) == [1, 0, 0, 0, 0]
    assert list(summary["neutral"]) == [0, 1, 1, 0, 0]
    assert list(summary["positive"]) == [0, 0, 0, 1, 1]


def test_mood_calendar_leaves_unrecorded_dates_empty() -> None:
    calendar = mood_calendar_month(
        [
            make_entry(8, "2026-12-01"),
            make_entry(3, "2026-12-31", entry_id=31),
        ],
        2026,
        12,
    )
    first = calendar.loc[calendar["entry_date"] == "2026-12-01"].iloc[0]
    missing = calendar.loc[calendar["entry_date"] == "2026-12-02"].iloc[0]
    assert first["mood"] == 8
    assert first["checkins"] == 1
    assert pd.isna(missing["mood"])
    assert missing["checkins"] == 0
    assert calendar["day"].notna().sum() == 31


def test_weekly_summary_facts_only_include_actual_aggregates() -> None:
    facts = weekly_summary_facts(ENTRIES, "2026-11-01", "2026-12-03")
    assert facts["checkins"] == len(ENTRIES)
    assert facts["average_mood"] == pytest.approx(6.75)
    assert facts["stress_observations"] == 4
    assert facts["sleep_observations"] == 4
    assert facts["emotion_counts"]["anxiety"] == 2
    assert "note" not in facts


def test_weekly_summary_facts_filter_outside_dates_and_validate_range() -> None:
    facts = weekly_summary_facts(ENTRIES, "2026-12-01", "2026-12-02")
    assert facts["checkins"] == 2
    assert facts["average_mood"] == 8.5
    with pytest.raises(ValueError, match="on or before"):
        weekly_summary_facts(ENTRIES, "2026-12-03", "2026-12-01")


def test_analytics_use_sqlite_records_and_inclusive_date_filters(tmp_path: Path) -> None:
    db = Database(tmp_path / "analytics.db")
    db.initialize()
    db.add_mood(3, "private note", stress_level=8, entry_date="2026-12-01")
    db.add_mood(
        9,
        "another private note",
        stress_level=2,
        sleep_hours=7.5,
        emotions=["happiness"],
        entry_date="2026-12-02",
    )

    selected = db.get_moods(
        limit=None, since="2026-12-02", until="2026-12-02"
    )
    assert len(selected) == 1
    assert selected[0]["entry_date"] == "2026-12-02"
    assert daily_summary(selected).iloc[0]["mood"] == 9
    assert emotion_distribution(selected) == {"happiness": 1}
    facts = weekly_summary_facts(selected, "2026-12-02", "2026-12-02")
    assert facts["average_mood"] == 9
    assert facts["sleep_observations"] == 1
    assert "another private note" not in str(facts)
