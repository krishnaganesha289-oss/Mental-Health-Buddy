"""Home dashboard: orientation, quick actions, and a gentle status overview."""

from __future__ import annotations

import streamlit as st

from utils.app_state import get_database, get_settings

settings = get_settings()
db = get_database()

st.title("A calmer moment starts here", icon=":material/self_improvement:")
st.caption(
    "Mental Health Buddy is a private AI wellness companion for reflecting on "
    "how you feel. It is not a psychologist and does not diagnose conditions."
)

st.info(
    "If you are in immediate danger or may hurt yourself, call your local "
    "emergency number (911/999/112) or a crisis line such as 988 in the US and "
    "Canada. This app is not an emergency service.",
    icon=":material/shield:",
    title="Safety first",
)

turns = len(st.session_state.messages)
moods = db.mood_count()

with st.container(horizontal=True, horizontal_alignment="stretch"):
    st.metric("Conversation turns", turns, border=True)
    st.metric("Mood check-ins", moods, border=True)
    st.metric("Local model", settings.ollama_model, border=True)

st.subheader("What would help right now?")
with st.container(horizontal=True, horizontal_alignment="stretch"):
    with st.container(border=True):
        st.markdown("#### Talk it through")
        st.caption(
            "A slow, judgment-free conversation that stays on this device. "
            "The model runs locally through Ollama."
        )
        st.page_link(
            "app_pages/chat.py",
            label="Open AI Companion",
            icon=":material/chat:",
            width="stretch",
        )
    with st.container(border=True):
        st.markdown("#### Name the feeling")
        st.caption(
            "Log a mood score from 1 to 5 and add a short note. Entries are stored "
            "in a local SQLite database and are never sent anywhere."
        )
        st.page_link(
            "app_pages/mood_tracker.py",
            label="Open Mood Tracker",
            icon=":material/mood:",
            width="stretch",
        )

st.subheader("How this app is different")
with st.container(horizontal=True, horizontal_alignment="stretch"):
    with st.container(border=True):
        st.markdown("#### Runs locally")
        st.caption(f"Replies come from Ollama using {settings.ollama_model}, not a cloud API.")
    with st.container(border=True):
        st.markdown("#### Keeps data close")
        st.caption("Chat history lives in your browser session; the SQLite file stays in `data/`.")
    with st.container(border=True):
        st.markdown("#### Pauses on crisis")
        st.caption("Crisis-language input bypasses the model and shows human support resources.")

recent = db.get_moods(limit=5)
if recent:
    st.subheader("Recent check-ins")
    st.caption("Your newest five mood entries, stored only on this device.")
    st.dataframe(
        [
            {
                "When": entry["created_at"],
                "Mood score": entry["score"],
                "Note": entry["note"] or "—",
            }
            for entry in recent
        ],
        hide_index=True,
        width="stretch",
        alt="Recent mood check-ins with score and note",
    )

st.divider()
st.caption(
    "Mental Health Buddy supports reflection and self-care. It does not replace "
    "professional care, therapy, or emergency help."
)
