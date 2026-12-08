"""Insights: descriptive mood, emotion, stress, and sleep patterns."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core.ollama_client import OllamaError
from modules.analytics import (
    emotion_distribution,
    journal_activity,
    mood_statistics,
    observations,
    sleep_mood_correlation,
    weekly_summary_facts,
)
from modules.charts import (
    CHART_CONFIG,
    emotion_donut,
    mood_band_chart,
    mood_calendar,
    mood_line,
    mood_trend,
    sleep_line,
    sleep_mood_scatter,
    stress_line,
    stress_mood_scatter,
)
from modules.journal import list_entries as list_journal_entries
from utils.app_state import get_chatbot, get_database
from utils.helpers import format_date
from utils.ui import privacy_caption

db = get_database()

st.title("Insights", icon=":material/bar_chart:")
st.caption(
    "These views describe the check-ins you saved. They are not a diagnosis and "
    "do not prove cause and effect."
)

period = st.segmented_control(
    "Time range",
    options=["Last 7 days", "Last 30 days", "Last 90 days", "Custom range", "All time"],
    default="Last 30 days",
    key="insights_date_range",
)
if period == "Custom range":
    selected_range = st.date_input(
        "Choose start and end dates",
        value=(date.today() - timedelta(days=29), date.today()),
        max_value=date.today(),
        key="insights_custom_dates",
    )
    if not isinstance(selected_range, tuple) or len(selected_range) != 2:
        st.caption("Choose both a start date and an end date to see this range.")
        entries = []
    elif selected_range[0] > selected_range[1]:
        st.error("The start date must be on or before the end date.")
        entries = []
    else:
        entries = db.get_moods(
            limit=None,
            since=selected_range[0].isoformat(),
            until=selected_range[1].isoformat(),
        )
elif period == "All time":
    entries = db.get_moods(limit=None)
else:
    days = int(period.split()[1])
    entries = db.get_moods(
        limit=None,
        since=(date.today() - timedelta(days=days - 1)).isoformat(),
        until=date.today().isoformat(),
    )

trend_period = st.segmented_control(
    "Mood trend",
    options=["Daily", "Weekly", "Monthly"],
    default="Daily",
    key="insights_trend_period",
)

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

overview_tab, emotion_tab, sleep_tab, calendar_tab, weekly_tab, history_tab = st.tabs(
    [
        "Mood overview",
        "Emotion distribution",
        "Sleep and stress",
        "Mood calendar",
        "Weekly summary",
        "History",
    ]
)

with overview_tab:
    trend_key = trend_period.lower()
    st.plotly_chart(
        mood_trend(entries, trend_key),
        width="stretch",
        config=CHART_CONFIG,
        alt=f"{trend_period} mood trend for recorded check-ins",
    )
    st.caption(
        "Mood bands are grouped from recorded 1–10 scores: difficult 1–3, "
        "neutral 4–6, positive 7–10. These are descriptive score ranges, not emotion labels."
    )
    band_period = {"Daily": "D", "Weekly": "W", "Monthly": "M"}[trend_period]
    st.plotly_chart(
        mood_band_chart(entries, band_period),
        width="stretch",
        config=CHART_CONFIG,
        alt="Counts of check-in mood scores in three clearly defined score bands",
    )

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
    stress_observations = sum(
        entry.get("stress_level") is not None for entry in entries
    )
    sleep_observations = sum(
        entry.get("sleep_hours") is not None for entry in entries
    )
    with columns[0]:
        st.subheader("Stress over time")
        st.plotly_chart(stress_line(entries), width="stretch", config=CHART_CONFIG)
        st.caption(f"Based on {stress_observations} stress observation(s).")
    with columns[1]:
        st.subheader("Sleep over time")
        st.plotly_chart(sleep_line(entries), width="stretch", config=CHART_CONFIG)
        st.caption(f"Based on {sleep_observations} sleep observation(s).")
    st.subheader("Sleep and mood")
    sleep_mood_pairs = sum(
        entry.get("sleep_hours") is not None and entry.get("score") is not None
        for entry in entries
    )
    stress_mood_pairs = sum(
        entry.get("stress_level") is not None and entry.get("score") is not None
        for entry in entries
    )
    st.plotly_chart(
        sleep_mood_scatter(entries),
        width="stretch",
        config=CHART_CONFIG,
        alt="Recorded sleep hours compared with mood ratings",
    )
    st.caption(
        f"Sleep and mood comparison: {sleep_mood_pairs} paired check-in(s). "
        "Association does not imply causation."
    )
    st.subheader("Stress and mood")
    st.plotly_chart(
        stress_mood_scatter(entries),
        width="stretch",
        config=CHART_CONFIG,
        alt="Recorded stress ratings compared with mood ratings",
    )
    st.caption(
        f"Stress and mood comparison: {stress_mood_pairs} paired check-in(s). "
        "Association does not imply causation."
    )
    if correlation is not None:
        st.caption(
            f"Descriptive correlation in this range: r = {correlation:.2f}. "
            "This shows association, not cause."
        )

with calendar_tab:
    all_entries = db.get_moods(limit=None)
    recorded_months = {
        (int(str(entry["entry_date"])[:4]), int(str(entry["entry_date"])[5:7]))
        for entry in all_entries
        if entry.get("entry_date")
    }
    recorded_months.add((date.today().year, date.today().month))
    months = sorted(recorded_months, reverse=True)
    selected_month = st.selectbox(
        "Calendar month",
        options=months,
        format_func=lambda value: date(value[0], value[1], 1).strftime("%B %Y"),
        key="insights_calendar_month",
    )
    st.plotly_chart(
        mood_calendar(all_entries, selected_month[0], selected_month[1]),
        width="stretch",
        config=CHART_CONFIG,
        alt="Monthly calendar of recorded mood scores; blank cells have no recorded check-in",
    )
    st.caption("Dates without a saved check-in are intentionally left empty.")
    month_prefix = f"{selected_month[0]:04d}-{selected_month[1]:02d}-"
    dates_with_entries = sorted(
        {
            str(entry["entry_date"])
            for entry in all_entries
            if str(entry.get("entry_date", "")).startswith(month_prefix)
        },
        reverse=True,
    )
    if dates_with_entries:
        selected_date = st.selectbox(
            "View a recorded date",
            options=dates_with_entries,
            format_func=format_date,
            key="insights_calendar_selected_date",
        )
        selected_entries = [
            entry for entry in all_entries if str(entry["entry_date"]) == selected_date
        ]
        if selected_entries:
            selected = selected_entries[0]
            st.subheader(format_date(selected_date))
            detail_columns = st.columns(3)
            detail_columns[0].metric("Mood", f"{selected['score']}/10")
            detail_columns[1].metric(
                "Stress",
                f"{selected['stress_level']}/10"
                if selected.get("stress_level") is not None
                else "—",
            )
            detail_columns[2].metric(
                "Sleep",
                f"{selected['sleep_hours']}h"
                if selected.get("sleep_hours") is not None
                else "—",
            )
            st.caption(
                "Emotion tags: "
                + (", ".join(selected.get("emotions") or []) or "none recorded")
            )
            if selected.get("note"):
                st.write(str(selected["note"]))
    else:
        st.info("There are no recorded check-ins in this month.")

with weekly_tab:
    week_end = st.date_input(
        "Week ending",
        value=date.today(),
        max_value=date.today(),
        key="weekly_summary_end_date",
    )
    week_start = week_end - timedelta(days=6)
    weekly_entries = db.get_moods(
        limit=None,
        since=week_start.isoformat(),
        until=week_end.isoformat(),
    )
    st.caption(
        f"{week_start.strftime('%b %d, %Y')} – {week_end.strftime('%b %d, %Y')} · "
        f"{len(weekly_entries)} recorded check-in(s)"
    )
    if weekly_entries:
        weekly_stats = mood_statistics(weekly_entries)
        report_columns = st.columns(3)
        report_columns[0].metric("Average mood", f"{weekly_stats['average_mood']:.1f}/10")
        report_columns[1].metric(
            "Stress observations",
            sum(entry.get("stress_level") is not None for entry in weekly_entries),
        )
        report_columns[2].metric(
            "Sleep observations",
            sum(entry.get("sleep_hours") is not None for entry in weekly_entries),
        )
        st.plotly_chart(
            mood_line(weekly_entries),
            width="stretch",
            config=CHART_CONFIG,
            alt="Daily mood averages in the selected week",
        )
        weekly_emotions = emotion_distribution(weekly_entries)
        st.subheader("Most frequently recorded emotions")
        if weekly_emotions:
            st.dataframe(
                pd.DataFrame(
                    [
                        {"Emotion": emotion, "Count": count}
                        for emotion, count in weekly_emotions.items()
                    ]
                ),
                hide_index=True,
                width="stretch",
                alt="Emotion tags recorded during the selected week",
            )
        else:
            st.caption("No emotion tags were recorded this week.")

        stress_observations = sum(
            entry.get("stress_level") is not None for entry in weekly_entries
        )
        sleep_observations = sum(
            entry.get("sleep_hours") is not None for entry in weekly_entries
        )
        summary_columns = st.columns(2)
        with summary_columns[0]:
            st.subheader("Stress pattern")
            st.plotly_chart(
                stress_line(weekly_entries),
                width="stretch",
                config=CHART_CONFIG,
                alt="Recorded stress ratings during the selected week",
            )
            st.caption(f"Based on {stress_observations} stress observation(s).")
        with summary_columns[1]:
            st.subheader("Sleep pattern")
            st.plotly_chart(
                sleep_line(weekly_entries),
                width="stretch",
                config=CHART_CONFIG,
                alt="Recorded sleep duration during the selected week",
            )
            st.caption(f"Based on {sleep_observations} sleep observation(s).")

        notes = [
            entry
            for entry in weekly_entries
            if str(entry.get("note") or "").strip()
        ]
        st.subheader("Personal reflections")
        show_reflections = st.checkbox(
            "Show notes saved with my mood check-ins",
            value=False,
            key=f"weekly_reflections_{week_end.isoformat()}",
        )
        if show_reflections and notes:
            for entry in notes:
                st.markdown(
                    f"**{format_date(str(entry['entry_date']))}**  \n"
                    f"{str(entry['note'])}"
                )
        elif not notes:
            st.caption("No check-in notes were recorded this week.")

        if notes:
            milestone_options = {
                f"{format_date(str(entry['entry_date']))} · "
                f"{str(entry['note']).replace(chr(10), ' ')[:120]} (#{entry['id']})": entry
                for entry in notes
            }
            selected_milestones = st.multiselect(
                "Check-in notes you want to highlight as positive milestones (optional)",
                options=list(milestone_options),
                key=f"weekly_milestones_{week_end.isoformat()}",
            )
            if selected_milestones:
                st.markdown("#### Milestones you highlighted")
                for label in selected_milestones:
                    st.markdown(f"- {label}")
        else:
            st.caption("No check-in notes are available to highlight as milestones.")

        st.subheader("Optional local AI summary")
        st.caption(
            "If you choose, only aggregate check-in dates, mood averages, recorded "
            "emotion counts, and stress/sleep averages are sent to your configured "
            "local Ollama model. Check-in notes and journal entries are excluded."
        )
        if st.button(
            "Summarize these recorded facts with local AI",
            key=f"weekly_ai_{week_end.isoformat()}",
            icon=":material/auto_awesome:",
        ):
            facts = weekly_summary_facts(
                weekly_entries, week_start.isoformat(), week_end.isoformat()
            )
            try:
                with st.spinner("Asking the local model for a factual summary..."):
                    summary = get_chatbot().client.chat(
                        [
                            {
                                "role": "system",
                                "content": (
                                    "Summarize only the factual values in the supplied "
                                    "JSON in 2–4 neutral sentences. Do not invent missing "
                                    "data, infer a diagnosis, offer clinical conclusions, "
                                    "or claim causation. If data is sparse, say so plainly."
                                ),
                            },
                            {"role": "user", "content": json.dumps(facts)},
                        ]
                    )
            except OllamaError as exc:
                st.error(f"The local AI summary could not be generated: {exc}")
            else:
                st.session_state[f"weekly_summary_ai_{week_end.isoformat()}"] = summary
        saved_summary = st.session_state.get(
            f"weekly_summary_ai_{week_end.isoformat()}"
        )
        if saved_summary:
            st.info(saved_summary)
    else:
        st.info("No check-ins were recorded in this week. There is nothing to summarize.")
        st.caption("No journal data is read for this weekly summary.")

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
