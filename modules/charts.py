"""Plotly chart builders with a calm, consistent visual theme.

Charts accept stored check-in dictionaries so pages do not repeat aggregation
or styling logic. Every builder returns an empty-state figure rather than
raising when there is not enough data.
"""

from __future__ import annotations

from typing import Iterable, Mapping

import plotly.graph_objects as go

from modules.analytics import (
    checkin_frame,
    daily_summary,
    emotion_distribution,
    monthly_summary,
    sleep_mood_correlation,
    stress_trend,
    weekly_summary,
)

ACCENT = "#2F6F6B"
ACCENT_SOFT = "#7FB5AE"
CLAY = "#C77D5A"
SAND = "#D9C8AE"
INK = "#22313A"
GRID = "rgba(34, 49, 58, 0.10)"
PALETTE = [
    "#2F6F6B",
    "#C77D5A",
    "#7FB5AE",
    "#D9B26A",
    "#8C9A7B",
    "#B58BA6",
    "#5C7D9A",
    "#C9A227",
    "#8A8F98",
]

CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
    "scrollZoom": False,
}

FONT_FAMILY = (
    '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, '
    "sans-serif"
)


def _layout(height: int = 300, *, y_range: list[float] | None = None) -> dict:
    layout: dict = {
        "height": height,
        "margin": {"l": 16, "r": 16, "t": 18, "b": 16},
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": FONT_FAMILY, "color": INK, "size": 13},
        "hoverlabel": {
            "bgcolor": "#FFFFFF",
            "font": {"family": FONT_FAMILY, "color": INK},
            "bordercolor": "rgba(34,49,58,0.15)",
        },
        "showlegend": False,
        "xaxis": {
            "showgrid": False,
            "zeroline": False,
            "linecolor": GRID,
            "tickfont": {"size": 12},
        },
        "yaxis": {
            "showgrid": True,
            "gridcolor": GRID,
            "zeroline": False,
            "linecolor": "rgba(0,0,0,0)",
            "tickfont": {"size": 12},
        },
    }
    if y_range is not None:
        layout["yaxis"]["range"] = y_range
    return layout


def empty_figure(message: str = "Not enough data yet") -> go.Figure:
    """Return a blank figure carrying a clear empty-state message."""
    figure = go.Figure()
    figure.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"size": 14, "color": "rgba(34,49,58,0.62)"},
    )
    figure.update_layout(**_layout(260))
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    return figure


def mood_line(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Daily mood over time (1–10)."""
    summary = daily_summary(entries)
    if summary.empty:
        return empty_figure("Add a check-in to see your mood over time")
    figure = go.Figure(
        go.Scatter(
            x=summary["entry_date"],
            y=summary["mood"],
            mode="lines+markers",
            line={"color": ACCENT, "width": 2.5, "shape": "spline"},
            marker={"size": 8, "color": ACCENT, "line": {"width": 0}},
            fill="tozeroy",
            fillcolor="rgba(47,111,107,0.09)",
            hovertemplate="%{x}<br>Mood %{y:.1f}/10<extra></extra>",
            name="Mood",
        )
    )
    figure.update_layout(**_layout(300, y_range=[0, 10.5]))
    figure.update_yaxes(dtick=2)
    return figure


def _mood_bar(
    entries: Iterable[Mapping[str, object]], period: str, empty_message: str
) -> go.Figure:
    summary = weekly_summary(entries) if period == "week" else monthly_summary(entries)
    if summary.empty:
        return empty_figure(empty_message)
    figure = go.Figure(
        go.Bar(
            x=summary[period],
            y=summary["mood"],
            marker={"color": ACCENT_SOFT, "line": {"width": 0}},
            hovertemplate="%{x}<br>Mood %{y:.1f}/10<extra></extra>",
            name="Mood",
        )
    )
    figure.update_layout(**_layout(290, y_range=[0, 10.5]))
    figure.update_yaxes(dtick=2)
    figure.update_xaxes(type="category")
    return figure


def weekly_mood_bar(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Average mood per week."""
    return _mood_bar(entries, "week", "A week of check-ins will appear here")


def monthly_mood_bar(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Average mood per month."""
    return _mood_bar(entries, "month", "A month of check-ins will appear here")


def emotion_donut(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Share of user-selected emotion tags."""
    counts = emotion_distribution(entries)
    if not counts:
        return empty_figure("Tag emotions in a check-in to see their share")
    labels = list(counts)
    values = [counts[label] for label in labels]
    colors = [PALETTE[index % len(PALETTE)] for index in range(len(labels))]
    figure = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.55,
            sort=False,
            marker={"colors": colors, "line": {"color": "#FFFFFF", "width": 2}},
            textinfo="label+percent",
            textposition="outside",
            hovertemplate="%{label}: %{value} check-in(s)<extra></extra>",
        )
    )
    layout = _layout(330)
    layout["showlegend"] = False
    layout["margin"] = {"l": 24, "r": 24, "t": 28, "b": 24}
    figure.update_layout(**layout)
    return figure


def stress_line(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Daily stress over time (1–10), skipping days without a rating."""
    trend = stress_trend(entries)
    if trend.empty:
        return empty_figure("Add stress ratings to see this trend")
    figure = go.Figure(
        go.Scatter(
            x=trend["entry_date"],
            y=trend["stress"],
            mode="lines+markers",
            line={"color": CLAY, "width": 2.5, "shape": "spline"},
            marker={"size": 8, "color": CLAY},
            hovertemplate="%{x}<br>Stress %{y:.1f}/10<extra></extra>",
            name="Stress",
        )
    )
    figure.update_layout(**_layout(290, y_range=[0, 10.5]))
    figure.update_yaxes(dtick=2)
    return figure


def sleep_line(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Daily sleep duration, skipping days without sleep data."""
    summary = daily_summary(entries)
    if summary.empty:
        return empty_figure("Add sleep hours to see this trend")
    trend = summary.dropna(subset=["sleep_hours"])
    if trend.empty:
        return empty_figure("Add sleep hours to see this trend")
    figure = go.Figure(
        go.Scatter(
            x=trend["entry_date"],
            y=trend["sleep_hours"],
            mode="lines+markers",
            line={"color": "#5C7D9A", "width": 2.5, "shape": "spline"},
            marker={"size": 8, "color": "#5C7D9A"},
            hovertemplate="%{x}<br>%{y:.1f} hours<extra></extra>",
            name="Sleep",
        )
    )
    figure.update_layout(**_layout(290, y_range=[0, 12.5]))
    figure.update_yaxes(dtick=2, ticksuffix="h")
    return figure


def sleep_mood_scatter(entries: Iterable[Mapping[str, object]]) -> go.Figure:
    """Sleep hours against mood, with a descriptive correlation note."""
    frame = checkin_frame(entries).dropna(subset=["sleep_hours", "mood"])
    if frame.empty:
        return empty_figure("Add sleep hours and mood to compare them")
    correlation = sleep_mood_correlation(entries)
    figure = go.Figure(
        go.Scatter(
            x=frame["sleep_hours"],
            y=frame["mood"],
            mode="markers",
            marker={
                "size": 11,
                "color": ACCENT,
                "opacity": 0.75,
                "line": {"width": 1, "color": "#FFFFFF"},
            },
            text=frame["entry_date"].dt.strftime("%Y-%m-%d"),
            hovertemplate="%{text}<br>%{x:.1f}h sleep · mood %{y:.0f}/10<extra></extra>",
            name="Check-ins",
        )
    )
    layout = _layout(300, y_range=[0, 10.5])
    layout["xaxis"]["title"] = {"text": "Sleep (hours)", "font": {"size": 12}}
    layout["yaxis"]["title"] = {"text": "Mood (1–10)", "font": {"size": 12}}
    layout["margin"] = {"l": 44, "r": 20, "t": 28, "b": 40}
    if correlation is not None:
        layout["annotations"] = [
            {
                "text": f"Descriptive correlation r = {correlation:.2f} · not causation",
                "x": 0.98,
                "y": 1.04,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "right",
                "showarrow": False,
                "font": {"size": 11, "color": "rgba(34,49,58,0.60)"},
            }
        ]
    figure.update_layout(**layout)
    figure.update_xaxes(dtick=1, range=[0, 12.5])
    return figure
