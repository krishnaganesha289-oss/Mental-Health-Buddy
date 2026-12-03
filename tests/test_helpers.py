from __future__ import annotations

import pytest

from utils.helpers import clamp_mood_score, format_timestamp, truncate, utc_now_iso


def test_utc_now_iso_is_timezone_aware() -> None:
    value = utc_now_iso()
    assert "T" in value
    assert value.endswith("+00:00")


def test_format_timestamp_handles_stored_and_bad_values() -> None:
    assert format_timestamp("2026-11-24T10:05:00+00:00") == "24 Nov 2026, 10:05 UTC"
    assert format_timestamp("not-a-date") == "not-a-date"


def test_truncate_keeps_words_intact() -> None:
    assert truncate("a short sentence", 80) == "a short sentence"
    assert truncate("one two three four", 10) == "one two…"
    with pytest.raises(ValueError):
        truncate("text", 0)


def test_clamp_mood_score_accepts_only_one_to_five() -> None:
    assert clamp_mood_score(1) == 1
    assert clamp_mood_score(5) == 5
    with pytest.raises(ValueError):
        clamp_mood_score(0)
    with pytest.raises(ValueError):
        clamp_mood_score(6)
    with pytest.raises(ValueError):
        clamp_mood_score(True)  # type: ignore[arg-type]
