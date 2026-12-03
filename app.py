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

# Conversation lives only in this browser session; nothing is sent to a server
# other than the local Ollama instance.
st.session_state.setdefault("messages", [])

settings = get_settings()
get_database()  # initialize local SQLite schema on first run

with st.sidebar:
    st.markdown("### Mental Health Buddy")
    st.caption("A quiet, private place to check in.")
    st.divider()
    st.caption(
        "AI wellness companion only — not a psychologist, not a diagnostic service, "
        "and not for emergencies."
    )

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
        "app_pages/mood_tracker.py",
        title="Mood Tracker",
        icon=":material/mood:",
        help="Record and review how you feel",
    ),
    st.Page(
        "app_pages/settings.py",
        title="Settings",
        icon=":material/settings:",
        help="Local configuration and connection status",
    ),
]

st.navigation(pages, position="sidebar").run()
