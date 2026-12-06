"""Private journal: dated entries stored only on this device."""

from __future__ import annotations

from datetime import date

import streamlit as st

from modules.journal import delete_entry, get_entry, list_entries, save_entry
from modules.mood_tracker import EMOTION_CHOICES
from utils.app_state import get_database
from utils.helpers import format_date, utc_today_iso
from utils.ui import privacy_caption

db = get_database()

st.title("Journal", icon=":material/book:")
st.caption(
    "A private place for longer reflection. Entries are stored locally and are "
    "never sent to an AI model unless you choose to share a message in chat."
)

editing_id = st.session_state.get("editing_journal_id")
editing = get_entry(db, int(editing_id)) if editing_id is not None else None

with st.container(border=True):
    st.subheader("Edit entry" if editing else "New entry", icon=":material/edit_note:")
    if editing:
        st.info(f"Editing: {format_date(str(editing['entry_date']))}")
    with st.form("journal_form", clear_on_submit=not editing):
        entry_date = st.date_input(
            "Date",
            value=date.fromisoformat(str(editing["entry_date"])) if editing else date.today(),
            max_value=date.today(),
        )
        title = st.text_input(
            "Title (optional)",
            value=str(editing["title"]) if editing else "",
            max_chars=200,
            placeholder="A word or two about today",
        )
        content = st.text_area(
            "Journal entry",
            value=str(editing["content"]) if editing else "",
            height=220,
            max_chars=20000,
            placeholder="Write whatever feels useful to put into words…",
        )
        emotions = st.multiselect(
            "Emotion tags (optional)",
            options=list(EMOTION_CHOICES),
            default=list(editing["emotions"]) if editing else [],
        )
        actions = st.columns(2)
        save = actions[0].form_submit_button(
            "Save entry", icon=":material/check:", width="stretch"
        )
        cancel = actions[1].form_submit_button(
            "Cancel edit", icon=":material/close:", width="stretch", disabled=not editing
        )

    if cancel:
        st.session_state.pop("editing_journal_id", None)
        st.rerun()
    if save:
        try:
            save_entry(
                db,
                entry_date,
                title,
                content,
                emotions,
                entry_id=int(editing["id"]) if editing else None,
            )
        except ValueError as exc:
            st.error(str(exc), icon=":material/error:")
        else:
            st.session_state.pop("editing_journal_id", None)
            st.success("Journal entry saved.", icon=":material/check:")
            st.rerun()

search = st.text_input(
    "Search entries",
    placeholder="Search by title or text",
    label_visibility="collapsed",
)
entries = list_entries(db, search=search, limit=200)

st.subheader("Your entries")
st.caption(f"{len(entries)} shown · {db.journal_count()} total on this device.")

if not entries:
    st.info("No journal entries yet. Your writing stays on this device.", icon=":material/info:")
else:
    for entry in entries:
        label = format_date(str(entry["entry_date"]))
        title = str(entry.get("title") or "").strip()
        if title:
            label = f"{label} · {title}"
        with st.expander(label, icon=":material/article:"):
            tags = ", ".join(entry.get("emotions") or [])
            if tags:
                st.caption(f"Emotion tags: {tags}")
            st.write(str(entry["content"]))
            controls = st.columns(2)
            if controls[0].button(
                "Edit",
                key=f"edit_journal_{entry['id']}",
                icon=":material/edit:",
                width="stretch",
            ):
                st.session_state["editing_journal_id"] = int(entry["id"])
                st.rerun()
            if controls[1].button(
                "Delete",
                key=f"delete_journal_{entry['id']}",
                icon=":material/delete:",
                width="stretch",
            ):
                delete_entry(db, int(entry["id"]))
                if st.session_state.get("editing_journal_id") == int(entry["id"]):
                    st.session_state.pop("editing_journal_id", None)
                st.success("Journal entry deleted.")
                st.rerun()

privacy_caption()
