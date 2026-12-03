"""Mood Tracker: log a 1–5 check-in with an optional private note."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.app_state import get_database
from utils.helpers import format_timestamp

MOOD_LABELS = {
    1: "1 — Very low",
    2: "2 — Low",
    3: "3 — Okay",
    4: "4 — Good",
    5: "5 — Very good",
}

db = get_database()

st.title("Mood Tracker", icon=":material/mood:")
st.caption(
    "A quick check-in can make a feeling easier to name. Entries are stored "
    "only in the local SQLite database."
)

with st.container(border=True):
    with st.form("mood_form", clear_on_submit=True):
        score = st.slider(
            "How are you feeling right now?",
            min_value=1,
            max_value=5,
            value=3,
            format="%d",
            help="1 = very low, 5 = very good",
        )
        st.caption(MOOD_LABELS[score])
        note = st.text_area(
            "Anything you want to remember about it? (optional)",
            max_chars=500,
            placeholder="A short phrase is enough…",
        )
        submitted = st.form_submit_button(
            "Save check-in", icon=":material/check:", width="stretch"
        )
    if submitted:
        try:
            db.add_mood(score, note)
        except ValueError as exc:
            st.error(str(exc), icon=":material/error:")
        else:
            st.success("Saved. Thank you for checking in.", icon=":material/check:")
            st.rerun()

entries = db.get_moods(limit=50)
st.subheader("Your recent check-ins")
st.caption(f"{db.mood_count()} total entries saved on this device.")

if entries:
    chart_data = pd.DataFrame(
        {
            "Time": [entry["created_at"] for entry in reversed(entries)],
            "Mood score": [int(entry["score"]) for entry in reversed(entries)],
        }
    )
    st.line_chart(
        chart_data,
        x="Time",
        y="Mood score",
        height=220,
        alt="Line chart of mood scores over time",
    )
    st.dataframe(
        [
            {
                "When": format_timestamp(str(entry["created_at"])),
                "Score": MOOD_LABELS[int(entry["score"])],
                "Note": entry["note"] or "—",
            }
            for entry in entries
        ],
        hide_index=True,
        width="stretch",
        alt="Mood check-ins with time, score, and note",
    )
else:
    st.caption("No check-ins yet. Your first entry will appear here.")

st.caption(
    "Mood notes are private local data. Avoid writing anything you would not "
    "want stored on this device."
)
