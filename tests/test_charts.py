from __future__ import annotations

import plotly.graph_objects as go

from modules.charts import (
    empty_figure,
    emotion_donut,
    mood_line,
    monthly_mood_bar,
    sleep_line,
    sleep_mood_scatter,
    stress_line,
    weekly_mood_bar,
)


def entry(score: int, day: str, *, stress=None, sleep=None, emotions=None):
    return {
        "id": int(day[-2:]),
        "entry_date": day,
        "score": score,
        "stress_level": stress,
        "sleep_hours": sleep,
        "sleep_quality": None,
        "emotions": emotions or [],
        "note": "",
        "created_at": f"{day}T10:00:00+00:00",
    }


ENTRIES = [
    entry(4, "2026-11-30", stress=8, sleep=5.0, emotions=["sadness"]),
    entry(6, "2026-12-01", stress=6, sleep=7.0, emotions=["anxiety"]),
    entry(8, "2026-12-02", stress=4, sleep=8.0, emotions=["happiness"]),
]


def test_empty_figure_is_a_figure_with_a_message() -> None:
    figure = empty_figure("Nothing here yet")
    assert isinstance(figure, go.Figure)
    assert "Nothing here yet" in figure.layout.annotations[0].text


def test_mood_line_uses_daily_scores() -> None:
    figure = mood_line(ENTRIES)
    assert isinstance(figure, go.Figure)
    assert len(figure.data) == 1
    assert list(figure.data[0].y) == [4, 6, 8]
    assert figure.data[0].mode == "lines+markers"


def test_weekly_and_monthly_bars() -> None:
    weekly = weekly_mood_bar(ENTRIES)
    monthly = monthly_mood_bar(ENTRIES)
    assert isinstance(weekly.data[0], go.Bar)
    assert isinstance(monthly.data[0], go.Bar)
    assert len(monthly.data[0].y) == 2


def test_emotion_donut_counts_tags() -> None:
    figure = emotion_donut(ENTRIES)
    assert isinstance(figure.data[0], go.Pie)
    assert set(figure.data[0].labels) == {"sadness", "anxiety", "happiness"}
    assert list(figure.data[0].values) == [1, 1, 1]


def test_stress_and_sleep_lines_skip_missing_values() -> None:
    entries = ENTRIES + [entry(5, "2026-12-03")]
    assert list(stress_line(entries).data[0].y) == [8, 6, 4]
    assert list(sleep_line(entries).data[0].y) == [5.0, 7.0, 8.0]


def test_sleep_scatter_handles_insufficient_data() -> None:
    figure = sleep_mood_scatter(ENTRIES)
    assert isinstance(figure, go.Figure)
    assert len(figure.data) == 1
    assert isinstance(figure.data[0], go.Scatter)


def test_all_builders_handle_empty_data() -> None:
    for builder in (
        mood_line,
        weekly_mood_bar,
        monthly_mood_bar,
        emotion_donut,
        stress_line,
        sleep_line,
        sleep_mood_scatter,
    ):
        figure = builder([])
        assert isinstance(figure, go.Figure)
        assert figure.layout.annotations
