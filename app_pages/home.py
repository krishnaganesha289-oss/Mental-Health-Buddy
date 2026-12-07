"""Dashboard: today's state, quick actions, and gentle personalised context."""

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
from modules.mood_tracker import mood_label
from modules.profile import get_profile, profile_completion
from utils.app_state import get_database, get_settings
from utils.helpers import format_date, truncate
from utils.ui import privacy_caption, safety_banner

db = get_database()
settings = get_settings()
profile = get_profile(db) or {}
name = str(profile.get('display_name') or '').strip()
completion = profile_completion(profile)

with st.container(horizontal=True):
    hero_copy, hero_photo = st.columns([1.25, 1])
    with hero_copy:
        st.title(f"Welcome back, {name}" if name else "A calmer moment starts here", icon=":material/self_improvement:")
        st.caption(
            "Mental Health Buddy is a private AI wellness companion for reflecting "
            "on how you feel. It is not a psychologist and does not diagnose conditions."
        )
    with hero_photo:
        st.image(
            str(Path(__file__).resolve().parents[1] / "assets" / "quiet-lake.jpg"),
            caption="A quiet place to pause.",
            alt="Still alpine lake beneath cloudy mountains and evergreen trees",
            width="stretch",
        )

safety_banner()

if completion < 60:
    with st.container(border=True):
        st.markdown("#### Make this more personal")
        st.caption("Add your name, interests, and preferences so the companion can tailor suggestions and tone to you.")
        st.page_link("app_pages/profile.py", label="Complete your profile", icon=":material/person:", width="content")

entries = db.get_moods(limit=1000)
week = filter_by_range(entries, 7)
stats = mood_statistics(week)
today = today_summary(entries)
streak = checkin_streak(entries)
journal = journal_entry_stats(db)

with st.container(horizontal=True):
    st.metric(
        "Today's mood",
        mood_label(int(today["score"])) if today else "Not logged",
        border=True,
    )
    st.metric(
        "7-day average",
        f"{float(stats['average_mood']):.1f}/10" if week else "—",
        border=True,
    )
    st.metric("Check-ins (7 days)", len(week), border=True)
    st.metric("Journal entries", int(journal["entries"]), border=True)
    st.metric("Check-in streak", f"{streak} day{'s' if streak != 1 else ''}", border=True)

st.subheader("What would help right now?")
quick_actions = (
    (
        "Talk it through",
        "A slow, judgment-free conversation with your local model.",
        "app_pages/chat.py",
        "Open AI Companion",
        ":material/chat:",
    ),
    (
        "Check in",
        "Mood, stress, sleep, and a short note — one entry per day.",
        "app_pages/mood_tracker.py",
        "Open mood tracker",
        ":material/mood:",
    ),
    (
        "Notice patterns",
        "See your own trends in mood, stress, sleep, and emotion tags.",
        "app_pages/insights.py",
        "Open insights",
        ":material/bar_chart:",
    ),
    (
        "Try an activity",
        "Optional grounding, breathing, and journaling prompts.",
        "app_pages/wellness.py",
        "Open toolkit",
        ":material/self_improvement:",
    ),
)
for column, (title, description, path, label, icon) in zip(
    st.columns(4), quick_actions
):
    with column.container(border=True, height="stretch"):
        st.markdown(f"#### {title}")
        st.caption(description)
        st.space("stretch")
        st.page_link(path, label=label, icon=icon, width="stretch")

if today:
    with st.container(border=True):
        st.subheader("Today's check-in", icon=":material/check_circle:")
        mood = int(today["score"])
        detail_columns = st.columns(3)
        detail_columns[0].metric("Mood", f"{mood}/10")
        stress = today.get("stress_level")
        detail_columns[1].metric("Stress", f"{stress}/10" if stress is not None else "—")
        sleep = today.get("sleep_hours")
        detail_columns[2].metric("Sleep", f"{sleep}h" if sleep is not None else "—")
        tags = ", ".join(today.get("emotions") or []) or "none"
        st.caption(f"Emotion tags: {tags}")
        if today.get("note"):
            st.caption(truncate(str(today["note"]), 180))
else:
    with st.container(border=True):
        st.subheader("No check-in today", icon=":material/edit_note:")
        st.caption("A single entry is enough to start seeing your own patterns.")
        st.page_link(
            "app_pages/mood_tracker.py",
            label="Add today's check-in",
            icon=":material/add:",
            width="content",
        )

notes = observations(entries)
with st.container(border=True):
    st.subheader("What your entries suggest", icon=":material/lightbulb:")
    for note in notes[:-1] if len(notes) > 1 else notes:
        st.markdown(f"- {note}")
    st.caption(notes[-1] if len(notes) > 1 else "")

if entries:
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
    st.subheader("Recent check-ins")
    st.dataframe(
        pd.DataFrame(recent_rows),
        hide_index=True,
        width="stretch",
        alt="Your five most recent mood check-ins",
    )

privacy_caption()
st.caption(
    f"Model: `{settings.ollama_model}` via local Ollama. This app supports "
    "reflection and self-care; it does not replace professional care."
)
