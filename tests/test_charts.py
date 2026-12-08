from __future__ import annotations

import plotly.graph_objects as go

from modules.charts import (
    empty_figure,
    emotion_donut,
    mood_band_chart,
    mood_calendar,
    mood_line,
    mood_trend,
    monthly_mood_bar,
    sleep_line,
    sleep_mood_scatter,
    stress_line,
    stress_mood_scatter,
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
        mood_trend,
        mood_band_chart,
        mood_calendar,
        weekly_mood_bar,
        monthly_mood_bar,
        emotion_donut,
        stress_line,
        sleep_line,
        sleep_mood_scatter,
        stress_mood_scatter,
    ):
        if builder is mood_calendar:
            figure = builder([], 2026, 12)
        else:
            figure = builder([])
        assert isinstance(figure, go.Figure)
        assert figure.layout.annotations


def test_mood_trend_supports_each_resolution() -> None:
    assert len(mood_trend(ENTRIES, "daily").data[0].x) == 3
    assert isinstance(mood_trend(ENTRIES, "weekly").data[0], go.Bar)
    assert isinstance(mood_trend(ENTRIES, "monthly").data[0], go.Bar)


def test_calendar_heatmap_has_unrecorded_empty_cells() -> None:
    figure = mood_calendar(ENTRIES, 2026, 12)
    assert isinstance(figure.data[0], go.Heatmap)
    assert sum(value is None for week in figure.data[0].z for value in week) > 0
    assert sum(value is not None for week in figure.data[0].z for value in week) == 2
    assert "2026-12-01" in list(figure.data[0].customdata[0]) + list(
        figure.data[0].customdata[1]
    )


def test_mood_band_and_stress_comparison_charts_use_actual_pairs() -> None:
    bands = mood_band_chart(ENTRIES, "D")
    stress_mood = stress_mood_scatter(ENTRIES)
    assert [trace.name for trace in bands.data] == ["Difficult", "Neutral", "Positive"]
    assert len(stress_mood.data[0].x) == 3
