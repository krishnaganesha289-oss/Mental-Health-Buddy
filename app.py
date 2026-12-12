"""Entry point for Mental Health Buddy.

Run with: ``streamlit run app.py`` from the project root using the project venv.
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Mental Health Buddy",
    page_icon=":material/self_improvement:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from utils.app_state import get_database, get_settings  # noqa: E402
from modules.profile import get_profile  # noqa: E402

# Conversation lives only in this browser session; no raw chat is persisted.
st.session_state.setdefault("messages", [])

settings = get_settings()
db = get_database()  # initialize local SQLite schema on first run
profile = get_profile(db)

with st.sidebar:
    st.markdown("### Mental Health Buddy")
    st.caption("A private place to check in, reflect, and find support.")
    st.caption(f"Local model: `{settings.ollama_model}`")
    st.caption("Wellness support only — not a diagnosis or emergency service.")

pages = [
    st.Page(
        "app_pages/home.py",
        title="Dashboard",
        icon=":material/space_dashboard:",
        help="Overview and quick start",
    ),
    st.Page(
        "app_pages/chat.py",
        title="AI Companion",
        icon=":material/chat:",
        help="Talk with your local AI companion",
    ),
    st.Page(
        "app_pages/voice_companion.py",
        title="Voice Companion",
        icon=":material/mic:",
        help="Speak naturally with your local companion",
    ),
    st.Page(
        "app_pages/walk_talk.py",
        title="Walk & Talk",
        icon=":material/directions_walk:",
        help="A minimal push-to-talk conversation",
    ),
    st.Page(
        "app_pages/mood_tracker.py",
        title="Mood tracker",
        icon=":material/mood:",
        help="Record and review daily check-ins",
    ),
    st.Page(
        "app_pages/insights.py",
        title="Insights",
        icon=":material/bar_chart:",
        help="Mood, emotion, stress, and sleep patterns",
    ),
    st.Page(
        "app_pages/journal.py",
        title="Journal",
        icon=":material/book:",
        help="Private dated journal entries",
    ),
    st.Page(
        "app_pages/wellness.py",
        title="Wellness toolkit",
        icon=":material/self_improvement:",
        help="Optional grounding and coping activities",
    ),
    st.Page(
        "app_pages/mindful_play.py",
        title="Mindful Play Studio",
        icon=":material/palette:",
        help="Optional creative activities and gentle puzzles",
    ),
    st.Page(
        "app_pages/thought_reframer.py",
        title="Thought Reframer",
        icon=":material/psychology:",
        help="A structured, editable reflection on an automatic thought",
    ),
    st.Page(
        "app_pages/wellness_report.py",
        title="My Wellness Report",
        icon=":material/description:",
        help="Create and export a date-bounded summary of selected personal wellness data",
    ),
    st.Page(
        "app_pages/medication_wellness.py",
        title="Medication & Wellness",
        icon=":material/medical_services:",
        help="Track personal medication and wellness events and prepare for follow-up",
    ),
    st.Page(
        "app_pages/memories.py",
        title="Memories",
        icon=":material/bookmarks:",
        help="Review and control user-approved memories",
    ),
    st.Page(
        "app_pages/profile.py",
        title="Profile",
        icon=":material/person:",
        help="Personal preferences used for personalization",
    ),
    st.Page(
        "app_pages/settings.py",
        title="Settings",
        icon=":material/settings:",
        help="Local configuration, privacy, and data controls",
    ),
]

st.navigation(pages, position="sidebar").run()
