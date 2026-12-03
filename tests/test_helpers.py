from __future__ import annotations

from datetime import date

import pytest

from utils.helpers import (
    clamp_mood_score,
    clamp_sleep_quality,
    clamp_stress_level,
    format_date,
    format_timestamp,
    truncate,
    utc_now_iso,
    utc_today_iso,
    validate_entry_date,
    validate_sleep_hours,
)


def test_utc_now_iso_is_timezone_aware() -> None:
    value = utc_now_iso()
    assert "T" in value
    assert value.endswith("+00:00")


def test_format_timestamp_handles_stored_and_bad_values() -> None:
    assert format_timestamp("2026-11-24T10:05:00+00:00") == "24 Nov 2026, 10:05 UTC"
    assert format_timestamp("not-a-date") == "not-a-date"


def test_format_date_handles_stored_and_bad_values() -> None:
    assert format_date("2026-11-24") == "24 Nov 2026"
    assert format_date("not-a-date") == "not-a-date"


def test_truncate_keeps_words_intact() -> None:
    assert truncate("a short sentence", 80) == "a short sentence"
    assert truncate("one two three four", 10) == "one two…"
    with pytest.raises(ValueError):
        truncate("text", 0)


def test_clamp_mood_score_accepts_only_one_to_ten() -> None:
    assert clamp_mood_score(1) == 1
    assert clamp_mood_score(10) == 10
    with pytest.raises(ValueError):
        clamp_mood_score(0)
    with pytest.raises(ValueError):
        clamp_mood_score(11)
    with pytest.raises(ValueError):
        clamp_mood_score(True)  # type: ignore[arg-type]


def test_clamp_stress_level_accepts_none_and_one_to_ten() -> None:
    assert clamp_stress_level(None) is None
    assert clamp_stress_level(1) == 1
    assert clamp_stress_level(10) == 10
    with pytest.raises(ValueError):
        clamp_stress_level(0)
    with pytest.raises(ValueError):
        clamp_stress_level(11)
    with pytest.raises(ValueError):
        clamp_stress_level(False)  # type: ignore[arg-type]


def test_clamp_sleep_quality_accepts_none_and_one_to_five() -> None:
    assert clamp_sleep_quality(None) is None
    assert clamp_sleep_quality(1) == 1
    assert clamp_sleep_quality(5) == 5
    with pytest.raises(ValueError):
        clamp_sleep_quality(0)
    with pytest.raises(ValueError):
        clamp_sleep_quality(6)
    with pytest.raises(ValueError):
        clamp_sleep_quality(True)  # type: ignore[arg-type]


def test_validate_sleep_hours_accepts_none_and_zero_to_24() -> None:
    assert validate_sleep_hours(None) is None
    assert validate_sleep_hours(0) == 0.0
    assert validate_sleep_hours(7.5) == 7.5
    assert validate_sleep_hours(24) == 24.0
    with pytest.raises(ValueError):
        validate_sleep_hours(-0.5)
    with pytest.raises(ValueError):
        validate_sleep_hours(25)
    with pytest.raises(ValueError):
        validate_sleep_hours("seven")  # type: ignore[arg-type]


def test_validate_entry_date_accepts_iso_dates_and_date_objects() -> None:
    assert validate_entry_date("2026-12-03") == "2026-12-03"
    assert validate_entry_date(date(2026, 12, 3)) == "2026-12-03"
    assert validate_entry_date(None) == utc_today_iso()
    with pytest.raises(ValueError):
        validate_entry_date("2026-13-40")
    with pytest.raises(ValueError):
        validate_entry_date("03/12/2026")
