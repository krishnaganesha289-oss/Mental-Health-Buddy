"""Insights: descriptive mood, emotion, stress, and sleep patterns."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.analytics import (
    emotion_distribution,
    filter_by_range,
    journal_activity,
    mood_statistics,
    observations,
    sleep_mood_correlation,
)
from modules.charts import (
    CHART_CONFIG,
    emotion_donut,
    mood_line,
    monthly_mood_bar,
    sleep_line,
    sleep_mood_scatter,
    stress_line,
    weekly_mood_bar,
)
from modules.journal import list_entries as list_journal_entries
from utils.app_state import get_database
from utils.helpers import format_date
from utils.ui import privacy_caption

db = get_database()

st.title("Insights", icon=":material/bar_chart:")
st.caption(
    "These views describe the check-ins you saved. They are not a diagnosis and "
    "do not prove cause and effect."
)

days = st.segmented_control(
    "Time range",
    options=[7, 30, 90, None],
    default=30,
    format_func=lambda value: "All time" if value is None else f"Last {value} days",
    key="insights_range",
)
if days is None:
    entries = db.get_moods(limit=2000)
else:
    entries = filter_by_range(db.get_moods(limit=2000), int(days))

stats = mood_statistics(entries)
correlation = sleep_mood_correlation(entries)
journal = journal_activity(list_journal_entries(db, limit=2000))

with st.container(horizontal=True):
    st.metric("Check-ins", int(stats["count"]), border=True)
    st.metric(
        "Average mood",
        f"{float(stats['average_mood']):.1f}/10" if entries else "—",
        border=True,
    )
    st.metric(
        "Average stress",
        f"{float(stats['average_stress']):.1f}/10" if any(e.get("stress_level") is not None for e in entries) else "—",
        border=True,
    )
    st.metric(
        "Average sleep",
        f"{float(stats['average_sleep']):.1f}h" if any(e.get("sleep_hours") is not None for e in entries) else "—",
        border=True,
    )
    st.metric("Journal entries", int(journal["entries"]), border=True)

if not entries:
    st.info(
        "No check-ins in this range yet. Add a mood check-in to see charts and observations.",
        icon=":material/info:",
    )
    st.page_link(
        "app_pages/mood_tracker.py",
        label="Go to mood tracker",
        icon=":material/mood:",
        width="content",
    )
    privacy_caption()
    st.stop()

overview_tab, emotion_tab, sleep_tab, history_tab = st.tabs(
    [
        "Mood overview",
        "Emotion distribution",
        "Sleep and stress",
        "History",
    ]
)

with overview_tab:
    st.plotly_chart(mood_line(entries), width="stretch", config=CHART_CONFIG)
    columns = st.columns(2)
    with columns[0]:
        st.subheader("Weekly average")
        st.plotly_chart(weekly_mood_bar(entries), width="stretch", config=CHART_CONFIG)
    with columns[1]:
        st.subheader("Monthly average")
        st.plotly_chart(monthly_mood_bar(entries), width="stretch", config=CHART_CONFIG)

with emotion_tab:
    left, right = st.columns([3, 2], vertical_alignment="top")
    with left:
        st.plotly_chart(emotion_donut(entries), width="stretch", config=CHART_CONFIG)
    with right:
        distribution = emotion_distribution(entries)
        st.subheader("Most frequent tags")
        if distribution:
            st.dataframe(
                pd.DataFrame(
                    [{"Emotion": name, "Count": count} for name, count in distribution.items()]
                ),
                hide_index=True,
                width="stretch",
                alt="Emotion tag counts",
            )
        else:
            st.caption("No emotion tags yet. Add tags in the mood tracker.")

with sleep_tab:
    columns = st.columns(2)
    with columns[0]:
        st.subheader("Stress over time")
        st.plotly_chart(stress_line(entries), width="stretch", config=CHART_CONFIG)
    with columns[1]:
        st.subheader("Sleep over time")
        st.plotly_chart(sleep_line(entries), width="stretch", config=CHART_CONFIG)
    st.subheader("Sleep and mood")
    st.plotly_chart(sleep_mood_scatter(entries), width="stretch", config=CHART_CONFIG)
    if correlation is not None:
        st.caption(
            f"Descriptive correlation in this range: r = {correlation:.2f}. "
            "This shows association, not cause."
        )

with history_tab:
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Date": format_date(str(entry["entry_date"])),
                    "Mood": int(entry["score"]),
                    "Stress": entry.get("stress_level"),
                    "Sleep hours": entry.get("sleep_hours"),
                    "Emotions": ", ".join(entry.get("emotions") or []),
                    "Note": str(entry.get("note") or ""),
                }
                for entry in entries
            ]
        ),
        hide_index=True,
        width="stretch",
        alt="Mood check-in history table",
    )

st.subheader("Personalised observations")
for note in observations(entries):
    if note.endswith("diagnosis."):
        st.caption(note)
    else:
        st.markdown(f"- {note}")

privacy_caption()
