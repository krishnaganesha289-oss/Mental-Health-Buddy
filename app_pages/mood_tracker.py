"""Mood tracker: daily 1–10 check-ins with stress, sleep, and notes."""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

import pandas as pd
import streamlit as st

from modules.charts import mood_line
from modules.mood_tracker import (
    EMOTION_CHOICES,
    MOOD_LABELS,
    SLEEP_QUALITY_LABELS,
    STRESS_LABELS,
    delete_checkin,
    mood_label,
    save_checkin,
    todays_checkin,
    update_checkin,
)
from utils.app_state import get_database
from utils.helpers import format_date, utc_today_iso
from utils.ui import privacy_caption

db = get_database()

st.title("Mood tracker", icon=":material/mood:")
st.caption(
    "A quick check-in can make a feeling easier to name. One entry per day keeps "
    "patterns clear; saving again for the same date updates that entry."
)

with st.expander("Medication check-in (optional)", icon=":material/medication:"):
    st.caption(
        "A missing check-in is unknown, not a missed dose. Only an explicit choice "
        "is saved. For questions about what to do after a missed dose, contact your prescriber or pharmacist."
    )
    active_medications = db.get_medications(active_only=True)
    if not active_medications:
        st.caption("No active medication records. Add one in Medication & Wellness if you want.")
    for medication in active_medications:
        medication_id = int(medication["id"])
        st.markdown(f"**{medication['name']}**")
        status_key = f"mood_quick_med_status_{medication_id}"
        reset_key = f"reset_mood_quick_med_status_{medication_id}"
        if st.session_state.pop(reset_key, False):
            st.session_state[status_key] = "No check-in (unknown)"
            st.session_state.pop(f"mood_quick_med_reason_{medication_id}", None)
            st.session_state.pop(f"mood_quick_med_note_{medication_id}", None)
        selected = st.selectbox(
            "Check-in",
            [
                "No check-in (unknown)",
                "Took as prescribed",
                "Missed a dose",
                "Not applicable",
                "Prefer not to say",
            ],
            key=status_key,
        )
        status_map = {
            "No check-in (unknown)": None,
            "Took as prescribed": "taken",
            "Missed a dose": "missed",
            "Not applicable": "not_applicable",
            "Prefer not to say": "prefer_not_to_say",
        }
        if status_map[selected] != "missed":
            st.session_state.pop(f"mood_quick_med_reason_{medication_id}", None)
            st.session_state.pop(f"mood_quick_med_note_{medication_id}", None)
        reason = ""
        note = ""
        if status_map[selected] == "missed":
            reasons = [
                "Not provided", "Forgot", "Felt worse", "Could not get a refill",
                "Cost or affordability", "Schedule or routine disruption",
                "Difficulty accessing medication", "Concern about side effects",
                "Other", "Prefer not to say",
            ]
            selected_reason = st.selectbox(
                "Optional reason",
                reasons,
                key=f"mood_quick_med_reason_{medication_id}",
            )
            reason = "" if selected_reason == "Not provided" else selected_reason
            note = st.text_input(
                "Optional note", key=f"mood_quick_med_note_{medication_id}"
            )
        if st.button("Save medication check-in", key=f"mood_quick_med_save_{medication_id}"):
            status = status_map[selected]
            if status is None:
                st.info("No entry saved. The check-in remains unknown.")
            else:
                try:
                    db.add_medication_checkin(
                        medication_id, status, missed_reason=reason, notes=note
                    )
                except ValueError as exc:
                    st.error(f"Could not save medication check-in: {exc}")
                else:
                    st.session_state[reset_key] = True
                    st.success("Medication check-in saved.")
                    st.rerun()

contact = db.get_clinic_contact()
st.info(
    "Your check-ins and personal entries are stored in this application. Your "
    "clinic does not automatically receive or monitor these entries. If you need "
    "medical help, contact your clinic or an appropriate healthcare service directly.",
    icon=":material/lock:",
)
if contact:
    st.caption("My Clinic / Prescriber Contact")
if contact and contact.get("phone"):
    st.link_button(
        f"My Clinic / Prescriber Contact · Call {contact['phone']}",
        f"tel:{quote(str(contact['phone']), safe='+()-. ')}",
        icon=":material/call:",
    )
if contact and contact.get("email"):
    st.link_button(
        "Email clinic",
        f"mailto:{quote(str(contact['email']), safe='@.+-_')}",
        icon=":material/mail:",
    )
with st.container(border=True):
    st.subheader("Check in", icon=":material/edit_note:")
    editing_id = st.session_state.get("editing_checkin_id")
    editing = db.get_mood(int(editing_id)) if editing_id is not None else None
    today_entry = todays_checkin(db) if editing is None else None
    source = editing or today_entry

    if editing:
        st.info(f"Editing the check-in for {format_date(str(editing['entry_date']))}.")
    elif today_entry:
        st.info(
            "You already checked in today. Saving will update today's entry instead "
            "of creating a duplicate."
        )

    default_date = (
        date.fromisoformat(str(source["entry_date"])) if source else date.today()
    )
    with st.form("mood_form", clear_on_submit=False):
        entry_date = st.date_input("Date", value=default_date, max_value=date.today())
        score = st.slider(
            "Mood (1–10)",
            min_value=1,
            max_value=10,
            value=int(source["score"]) if source else 6,
            help="1 = very low, 10 = very good",
        )
        st.caption(mood_label(score))
        stress = st.slider(
            "Stress level (1–10)",
            min_value=1,
            max_value=10,
            value=int(source["stress_level"]) if source and source.get("stress_level") else 5,
            help="1 = calm, 10 = overwhelmed",
        )
        st.caption(STRESS_LABELS[stress])
        include_sleep = st.checkbox(
            "Include sleep details",
            value=bool(source and source.get("sleep_hours") is not None),
        )
        sleep_hours = None
        sleep_quality = None
        if include_sleep:
            sleep_columns = st.columns(2, vertical_alignment="bottom")
            with sleep_columns[0]:
                sleep_hours = st.number_input(
                    "Sleep hours",
                    min_value=0.0,
                    max_value=24.0,
                    value=float(source["sleep_hours"])
                    if source and source.get("sleep_hours") is not None
                    else 7.0,
                    step=0.5,
                )
            with sleep_columns[1]:
                sleep_quality = st.select_slider(
                    "Sleep quality",
                    options=[1, 2, 3, 4, 5],
                    value=int(source["sleep_quality"])
                    if source and source.get("sleep_quality") is not None
                    else 3,
                    format_func=lambda value: SLEEP_QUALITY_LABELS[int(value)],
                )
        emotions = st.multiselect(
            "Emotion tags (optional)",
            options=list(EMOTION_CHOICES),
            default=list(source["emotions"]) if source else [],
            help="These are your own labels, not a diagnosis.",
        )
        note = st.text_area(
            "Short note (optional)",
            value=str(source["note"]) if source else "",
            max_chars=2000,
            placeholder="A short phrase is enough…",
        )
        action_columns = st.columns(2)
        save = action_columns[0].form_submit_button(
            "Save check-in", icon=":material/check:", width="stretch"
        )
        cancel = action_columns[1].form_submit_button(
            "Cancel edit", icon=":material/close:", width="stretch", disabled=not editing
        )

    if cancel:
        st.session_state.pop("editing_checkin_id", None)
        st.rerun()
    if save:
        try:
            if editing:
                update_checkin(
                    db,
                    int(editing["id"]),
                    score,
                    note,
                    stress_level=stress,
                    sleep_hours=sleep_hours,
                    sleep_quality=sleep_quality,
                    emotions=emotions,
                    entry_date=entry_date,
                )
            else:
                save_checkin(
                    db,
                    score,
                    note,
                    stress_level=stress,
                    sleep_hours=sleep_hours,
                    sleep_quality=sleep_quality,
                    emotions=emotions,
                    entry_date=entry_date,
                )
        except (ValueError, PermissionError) as exc:
            st.error(str(exc), icon=":material/error:")
        else:
            st.session_state.pop("editing_checkin_id", None)
            st.success("Saved. Thank you for checking in.", icon=":material/check:")
            st.rerun()

entries = db.get_moods(limit=90)
st.subheader("Your recent check-ins")
st.caption(f"{db.mood_count()} total entries saved on this device.")

if entries:
    st.plotly_chart(mood_line(entries), width="stretch", config={"displayModeBar": False})
    rows = []
    for entry in entries[:30]:
        rows.append(
            {
                "id": int(entry["id"]),
                "Date": format_date(str(entry["entry_date"])),
                "Mood": f"{int(entry['score'])}/10",
                "Stress": f"{entry['stress_level']}/10" if entry.get("stress_level") else "—",
                "Sleep": f"{entry['sleep_hours']}h" if entry.get("sleep_hours") is not None else "—",
                "Emotions": ", ".join(entry.get("emotions") or []) or "—",
                "Note": str(entry.get("note") or "")[:80] or "—",
            }
        )
    st.dataframe(
        pd.DataFrame(rows).drop(columns=["id"]),
        hide_index=True,
        width="stretch",
        alt="Recent mood check-ins with mood, stress, sleep, emotions, and notes",
    )

    with st.expander("Edit or delete an entry", icon=":material/edit:"):
        options = {
            f"{format_date(str(entry['entry_date']))} · {mood_label(int(entry['score']))}": int(
                entry["id"]
            )
            for entry in entries[:30]
        }
        label = st.selectbox("Entry", list(options.keys()))
        selected_id = options[label]
        selected = db.get_mood(selected_id)
        if selected and selected.get("note"):
            st.caption(str(selected["note"]))
        controls = st.columns(2)
        if controls[0].button("Edit selected", icon=":material/edit:", width="stretch"):
            st.session_state["editing_checkin_id"] = selected_id
            st.rerun()
        if controls[1].button("Delete selected", icon=":material/delete:", width="stretch"):
            delete_checkin(db, selected_id)
            if st.session_state.get("editing_checkin_id") == selected_id:
                st.session_state.pop("editing_checkin_id", None)
            st.success("Check-in deleted.")
            st.rerun()
else:
    st.info("No check-ins yet. Your first entry will appear here.", icon=":material/info:")

privacy_caption()
