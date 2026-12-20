"""The primary dashboard for Mental Health Buddy."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from modules.analytics import (
    checkin_streak,
    filter_by_range,
    mood_statistics,
    observations,
    today_summary,
)
from modules.journal import journal_stats as journal_entry_stats
from modules.journal import list_entries as list_journal_entries
from modules.mood_tracker import mood_label
from modules.profile import get_profile, profile_completion
from utils.app_state import get_database, get_settings
from utils.helpers import format_date, truncate
from utils.ui import privacy_caption, safety_banner

db = get_database()
settings = get_settings()
profile = get_profile(db) or {}
name = str(profile.get("display_name") or "").strip()
completion = profile_completion(profile)

st.session_state.setdefault("mhb_onboarding_complete", False)

if not st.session_state["mhb_onboarding_complete"]:
    with st.container(border=True):
        st.markdown('<div class="mhb-eyebrow">Welcome to Mental Health Buddy</div>', unsafe_allow_html=True)
        st.subheader("A private place for everyday emotional check-ins")
        intro_left, intro_right = st.columns([1.55, .75], vertical_alignment="center")
        with intro_left:
            st.caption(
                "Use mood check-ins to notice patterns, journaling for reflection, "
                "and the AI companion for a private conversation."
            )
            st.caption(
                "Mood tracking uses a quick 1–10 rating and optional context. "
                "Journal entries remain local and are not sent to the AI automatically."
            )
        with intro_right:
            st.image(
                str(Path(__file__).resolve().parents[1] / "assets" / "journal-reflection.jpg"),
                caption="A private place for reflection.",
                width="stretch",
            )
            st.caption(
                "Entries stay in a local SQLite database. The core AI experience "
                "uses a local Ollama model; no external AI API is required."
            )
        explore = st.columns([1, 3])[0]
        with explore:
            if st.button("Explore the app", type="primary", icon=":material/explore:", width="stretch"):
                st.session_state["mhb_onboarding_complete"] = True
                st.rerun()

safety_banner()

hero_left, hero_right = st.columns([1.7, 1], vertical_alignment="center")
with hero_left:
    st.markdown('<div class="mhb-eyebrow">Daily wellness</div>', unsafe_allow_html=True)
    st.title(f"Welcome back, {name}" if name else "Welcome back")
    st.caption(
        "A calm overview of how today is feeling, what has changed, "
        "and where you may want support."
    )
with hero_right:
    st.image(
        str(Path(__file__).resolve().parents[1] / "assets" / "quiet-lake.jpg"),
        caption="A quiet place to pause.",
        width="stretch",
    )
    st.page_link(
        "app_pages/mood_tracker.py",
        label="Daily check-in",
        icon=":material/add_circle:",
        width="stretch",
    )

if completion < 60:
    with st.container(border=True):
        profile_left, profile_right = st.columns([3, 1], vertical_alignment="center")
        with profile_left:
            st.markdown("#### Make this space more personal")
            st.caption("Add preferences that shape the tone and suggestions in the companion.")
        with profile_right:
            st.page_link(
                "app_pages/profile.py",
                label="Complete profile",
                icon=":material/person:",
                width="stretch",
            )

entries = db.get_moods(limit=1000)
week = filter_by_range(entries, 7)
stats = mood_statistics(week)
today = today_summary(entries)
streak = checkin_streak(entries)
journal = journal_entry_stats(db)

metric_columns = st.columns(5)
metric_columns[0].metric(
    "Today",
    mood_label(int(today["score"])) if today else "Not logged",
    border=True,
)
metric_columns[1].metric(
    "7-day average",
    f"{float(stats['average_mood']):.1f}/10" if week else "—",
    border=True,
)
metric_columns[2].metric("Check-ins", len(week), border=True)
metric_columns[3].metric("Journal entries", int(journal["entries"]), border=True)
metric_columns[4].metric(
    "Streak",
    f"{streak} day{'s' if streak != 1 else ''}",
    border=True,
)

overview_left, overview_right = st.columns([1.35, 1])
with overview_left:
    with st.container(border=True):
        st.subheader("Today's wellness overview", icon=":material/check_circle:")
        if today:
            mood_value = int(today["score"])
            detail = st.columns(3)
            detail[0].metric("Mood", f"{mood_value}/10")
            stress = today.get("stress_level")
            detail[1].metric("Stress", f"{stress}/10" if stress is not None else "—")
            sleep = today.get("sleep_hours")
            detail[2].metric("Sleep", f"{sleep}h" if sleep is not None else "—")
            tags = ", ".join(today.get("emotions") or []) or "No emotion tags"
            st.caption(f"Emotions: {tags}")
            if today.get("note"):
                st.write(truncate(str(today["note"]), 180))
        else:
            st.caption("No check-in has been saved today.")
            st.page_link(
                "app_pages/mood_tracker.py",
                label="Start today's check-in",
                icon=":material/edit_note:",
                width="content",
            )

with overview_right:
    with st.container(border=True):
        st.subheader("Mental weather", icon=":material/cloud:")
        if today:
            mood_value = int(today["score"])
            if mood_value >= 8:
                weather = "Mostly clear"
                detail = "Today looks steadier and brighter in your recorded signals."
            elif mood_value >= 5:
                weather = "Mixed skies"
                detail = "A mixed day may benefit from a small check-in or grounding pause."
            else:
                weather = "Heavy skies"
                detail = "Consider reducing demands and reaching for support that feels safe."
            st.markdown(f"#### {weather}")
            st.caption(detail)
        elif week:
            st.markdown("#### Forecast incomplete")
            st.caption("A today check-in will add more context to this summary.")
        else:
            st.markdown("#### Quiet forecast")
            st.caption("Your mental weather will appear after mood check-ins.")

st.subheader("Quick access")
quick_actions = (
    ("AI Companion", "Private conversation with the local companion.", "app_pages/chat.py", "Open AI Companion", ":material/chat:", "Companion"),
    ("Journal", "Put longer thoughts into words.", "app_pages/journal.py", "Open Journal", ":material/book:", "Journal"),
    ("Insights", "Explore mood, stress, sleep and emotion trends.", "app_pages/insights.py", "Open Insights", ":material/bar_chart:", "Insights"),
    ("Wellness toolkit", "Try optional breathing and coping activities.", "app_pages/wellness.py", "Open Wellness toolkit", ":material/self_improvement:", "Toolkit"),
)
for row_start in (0,):
    columns = st.columns(4)
    for column, action in zip(columns, quick_actions):
        title, description, path, label, icon, category = action
        with column:
            with st.container(border=True):
                st.markdown(f"#### {title}")
                st.caption(description)
                st.page_link(path, label=label, icon=icon, width="stretch")

content_left, content_right = st.columns([1.35, 1])
with content_left:
    recent_journal = list_journal_entries(db, limit=3)
    with st.container(border=True):
        st.subheader("Recent journal activity", icon=":material/edit_note:")
        if recent_journal:
            for item in recent_journal:
                title = str(item.get("title") or "Untitled entry").strip() or "Untitled entry"
                st.markdown(f"**{title}**")
                st.caption(f"{format_date(str(item['entry_date']))} · {truncate(str(item.get('content') or ''), 90)}")
        else:
            st.caption("No journal entries yet.")
            st.page_link("app_pages/journal.py", label="Write the first entry", icon=":material/add:", width="content")

with content_right:
    with st.container(border=True):
        st.subheader("Wellness progress", icon=":material/monitoring:")
        if week:
            st.progress(min(1.0, len(week) / 7), text=f"{len(week)} of 7 recent check-ins")
            st.caption(f"{streak} day{'s' if streak != 1 else ''} in the current streak")
        else:
            st.progress(0.0, text="Start with today's check-in")
            st.caption("Consistency matters more than perfection.")

if entries:
    with st.container(border=True):
        st.subheader("Recent check-ins")
        recent_rows = []
        for entry in entries[:5]:
            recent_rows.append(
                {
                    "Date": format_date(str(entry["entry_date"])),
                    "Mood": mood_label(int(entry["score"])),
                    "Emotions": ", ".join(entry.get("emotions") or []) or "—",
                    "Note": truncate(str(entry.get("note") or ""), 100) or "—",
                }
            )
        st.dataframe(
            pd.DataFrame(recent_rows),
            hide_index=True,
            width="stretch",
            alt="Your five most recent mood check-ins",
        )

notes = observations(entries)
if notes:
    with st.container(border=True):
        st.subheader("What your entries suggest", icon=":material/lightbulb:")
        for note in notes:
            st.markdown(f"- {note}")

privacy_caption()
st.caption(
    f"Core AI model: `{settings.ollama_model}` via local Ollama. "
    "This app supports reflection and self-care; it does not replace professional care."
)
