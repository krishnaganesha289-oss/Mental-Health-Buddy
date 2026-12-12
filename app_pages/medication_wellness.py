"""Medication tracking and privacy-first follow-up preparation."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from urllib.parse import quote

import pandas as pd
import plotly.express as px
import streamlit as st
from reportlab.platypus.doctemplate import LayoutError

from database.db import Database
from modules.medication_wellness import (
    REPORT_DISCLAIMER,
    TIMELINE_CATEGORIES,
    build_followup_report,
    build_unified_timeline,
)
from modules.wellness_report import create_pdf
from utils.app_state import get_database

db: Database = get_database()
TODAY = date.today()
CHECKIN_LABELS = {
    "No check-in (unknown)": None,
    "Took as prescribed": "taken",
    "Missed a dose": "missed",
    "Not applicable": "not_applicable",
    "Prefer not to say": "prefer_not_to_say",
}
MISSED_REASONS = (
    "Forgot", "Felt worse", "Could not get a refill", "Cost or affordability",
    "Schedule or routine disruption", "Difficulty accessing medication",
    "Concern about side effects", "Other", "Prefer not to say",
)
GOAL_STATUSES = (
    "Not started", "Working towards it", "Improving", "Achieved", "Paused"
)


def _show_error(action: str, error: Exception) -> None:
    st.error(f"{action}: {error}", icon=":material/error:")


def _contact_notice() -> None:
    st.info(
        "Your check-ins and personal entries are stored in this application. Your "
        "clinic does not automatically receive or monitor these entries. If you "
        "need medical help, contact your clinic or an appropriate healthcare "
        "service directly.",
        icon=":material/lock:",
    )
    contact = db.get_clinic_contact()
    if contact:
        st.caption(
            f"My Clinic / Prescriber Contact: {contact['clinic_name'] or 'Clinic'}"
            + (f" · {contact['prescriber_name']}" if contact["prescriber_name"] else "")
        )
        if contact["phone"]:
            st.link_button(
                f"Call {contact['phone']}",
                f"tel:{quote(str(contact['phone']), safe='+()-. ')}",
                icon=":material/call:",
            )
        if contact["email"]:
            st.link_button(
                "Email clinic",
                f"mailto:{quote(str(contact['email']), safe='@.+-_')}",
                icon=":material/mail:",
            )


st.title("Medication & Wellness", icon=":material/medical_services:")
st.caption(
    "A private record to help you notice what you want to discuss at an appointment. "
    "This is not a diagnostic or prescribing tool."
)
_contact_notice()

tab_labels = [
    "Overview & timeline", "Medication & check-in", "Symptoms",
    "Personal goals", "Prescriber questions", "Follow-up preparation",
    "Clinic contact",
]
requested_tab = st.query_params.get("tab")
default_tab = requested_tab if requested_tab in tab_labels else tab_labels[0]
(
    overview,
    medications_tab,
    symptoms_tab,
    goals_tab,
    questions_tab,
    prep_tab,
    contact_tab,
) = st.tabs(tab_labels, default=default_tab)

with overview:
    st.subheader("Your recorded events")
    default_start = TODAY - timedelta(days=29)
    date_columns = st.columns(2)
    start_date = date_columns[0].date_input(
        "From", value=default_start, max_value=TODAY, key="timeline_start"
    )
    end_date = date_columns[1].date_input(
        "To", value=TODAY, max_value=TODAY, key="timeline_end"
    )
    categories = st.multiselect(
        "Event categories",
        options=list(TIMELINE_CATEGORIES),
        default=list(TIMELINE_CATEGORIES),
        key="timeline_categories",
    )
    try:
        events = build_unified_timeline(
            db, start_date.isoformat(), end_date.isoformat(), categories
        )
    except ValueError as exc:
        st.error(str(exc))
        events = []
    if events:
        colors = {
            "Medication": "#2F6F6B", "Dose change": "#5C7D9A",
            "Dose check-in": "#7FB5AE", "Symptom": "#C77D5A",
            "Mood": "#8C9A7B", "Sleep": "#B58BA6", "Goal progress": "#D9B26A",
        }
        figure = px.scatter(
            pd.DataFrame(events),
            x="date",
            y="category",
            color="category",
            color_discrete_map=colors,
            hover_name="title",
            hover_data={"details": True, "record_id": False, "date": True},
            custom_data=["details"],
        )
        figure.update_traces(
            marker={"size": 12},
            hovertemplate="%{x}<br><b>%{hovertext}</b><br>%{customdata[0]}<extra></extra>",
        )
        figure.update_layout(
            height=max(280, 56 * len(set(str(row["category"]) for row in events))),
            margin={"l": 8, "r": 8, "t": 12, "b": 12},
            xaxis_title=None,
            yaxis_title=None,
            legend_title=None,
            showlegend=False,
        )
        st.plotly_chart(
            figure, width="stretch", config={"displayModeBar": False},
            alt="Chronological view of recorded medication and wellness events",
        )
        event_labels = {
            f"{item['date']} · {item['category']} · {item['title']} "
            f"(#{item['record_id']})": item
            for item in events
        }
        selected_event = st.selectbox("Inspect a recorded event", list(event_labels))
        with st.container(border=True):
            st.markdown(f"**{event_labels[selected_event]['title']}**")
            st.caption(
                f"{event_labels[selected_event]['date']} · "
                f"{event_labels[selected_event]['category']}"
            )
            st.write(event_labels[selected_event]["details"])
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Date": item["date"],
                        "Type": item["category"],
                        "Event": item["title"],
                        "Recorded details": item["details"],
                    }
                    for item in events
                ]
            ),
            hide_index=True,
            width="stretch",
            alt="Recorded follow-up events, sorted chronologically",
        )
        st.caption(
            "This is a sequence of recorded events only. It does not show medical "
            "causation. Empty dates are not interpreted as missed events."
        )
    else:
        st.info("No events match these dates and categories yet.")
with medications_tab:
    st.subheader("Medication timeline")
    with st.expander("Add a medication", expanded=not db.get_medications()):
        with st.form("add_medication_form", clear_on_submit=True):
            name = st.text_input("Medication name *", max_chars=200)
            prescriber = st.text_input("Prescriber name (optional)", max_chars=200)
            unknown_start = st.checkbox("I don't know the start date")
            estimated_start = st.checkbox(
                "Start date is approximate", disabled=unknown_start
            )
            started_on = st.date_input(
                "Start date",
                value=TODAY,
                max_value=TODAY,
                disabled=unknown_start,
            )
            cols = st.columns(3)
            dose = cols[0].text_input("Current prescribed dose (optional)", max_chars=100)
            dose_unit = cols[1].text_input("Dose unit (optional)", max_chars=60)
            frequency = cols[2].text_input("Frequency (optional)", max_chars=100)
            notes = st.text_area("Notes (optional)", max_chars=4000)
            submitted = st.form_submit_button("Save medication", type="primary")
        if submitted:
            try:
                db.add_medication(
                    name,
                    prescriber=prescriber,
                    started_on=None if unknown_start else started_on.isoformat(),
                    start_date_estimated=estimated_start and not unknown_start,
                    dose=dose,
                    dose_unit=dose_unit,
                    frequency=frequency,
                    notes=notes,
                )
            except (ValueError, TypeError) as exc:
                _show_error("Could not save medication", exc)
            else:
                st.success("Medication record saved.")
                st.rerun()

    medication_records = db.get_medications()
    if medication_records:
        med_labels = {
            f"{item['name']} · {item['status']} (#{item['id']})": int(item["id"])
            for item in medication_records
        }
        med_label = st.selectbox("Select a medication", list(med_labels))
        medication_id = med_labels[med_label]
        selected_med = db.get_medication(medication_id)
        assert selected_med is not None
        st.markdown(
            f"**{selected_med['name']}** · Start date: "
            f"{selected_med['started_on'] or 'not recorded'}"
            + (" (approximate)" if selected_med["start_date_estimated"] else "")
        )
        with st.expander("Edit medication details"):
            with st.form(f"edit_medication_{medication_id}"):
                edit_name = st.text_input("Name", value=str(selected_med["name"]))
                edit_prescriber = st.text_input(
                    "Prescriber", value=str(selected_med["prescriber"])
                )
                edit_start_unknown = st.checkbox(
                    "Start date unknown",
                    value=selected_med["started_on"] is None,
                    key=f"unknown_start_{medication_id}",
                )
                edit_start = st.date_input(
                    "Start date",
                    value=date.fromisoformat(str(selected_med["started_on"]))
                    if selected_med["started_on"]
                    else TODAY,
                    max_value=TODAY,
                    disabled=edit_start_unknown,
                    key=f"start_date_{medication_id}",
                )
                edit_estimated = st.checkbox(
                    "Approximate date",
                    value=bool(selected_med["start_date_estimated"]),
                    key=f"estimated_start_{medication_id}",
                    disabled=edit_start_unknown,
                )
                edit_dose_cols = st.columns(3)
                edit_dose = edit_dose_cols[0].text_input(
                    "Current dose", value=str(selected_med["dose"])
                )
                edit_unit = edit_dose_cols[1].text_input(
                    "Dose unit", value=str(selected_med["dose_unit"])
                )
                edit_frequency = edit_dose_cols[2].text_input(
                    "Frequency", value=str(selected_med["frequency"])
                )
                edit_status = st.selectbox(
                    "Status", ["Active", "Paused", "Discontinued"],
                    index=["Active", "Paused", "Discontinued"].index(str(selected_med["status"])),
                )
                edit_notes = st.text_area("Notes", value=str(selected_med["notes"]))
                save_med = st.form_submit_button("Save changes")
            if save_med:
                try:
                    db.update_medication(
                        medication_id,
                        name=edit_name,
                        prescriber=edit_prescriber,
                        started_on=None if edit_start_unknown else edit_start.isoformat(),
                        start_date_estimated=edit_estimated and not edit_start_unknown,
                        dose=edit_dose,
                        dose_unit=edit_unit,
                        frequency=edit_frequency,
                        status=edit_status,
                        notes=edit_notes,
                    )
                except (ValueError, TypeError) as exc:
                    _show_error("Could not update medication", exc)
                else:
                    st.success("Medication details updated.")
                    st.rerun()
        if st.button(
            "Delete this medication and its linked records",
            key=f"delete_medication_{medication_id}",
            icon=":material/delete:",
        ):
            st.session_state["delete_medication_confirm"] = medication_id
        if st.session_state.get("delete_medication_confirm") == medication_id:
            st.warning("This permanently removes the medication and its associated check-ins and dose events.")
            if st.button("Confirm delete medication", key=f"confirm_delete_med_{medication_id}"):
                db.delete_medication(medication_id)
                st.session_state.pop("delete_medication_confirm", None)
                st.rerun()

        with st.expander("Record a dose change or correct a past record"):
            past_events = [
                event for event in db.get_medication_events()
                if event["medication_id"] == medication_id
            ]
            correction_choices = {"New dose change": None}
            correction_choices.update({
                f"Correct event #{event['id']} ({event['new_dose'] or 'dose unknown'})": int(event["id"])
                for event in past_events
            })
            correction_label = st.selectbox(
                "Record as", list(correction_choices),
                key=f"dose_correction_{medication_id}",
            )
            with st.form(f"dose_event_{medication_id}"):
                previous_dose = st.text_input("Previous dose (if known)")
                new_dose = st.text_input("New dose (if known)")
                unknown_effective = st.checkbox("Effective date unknown")
                approximate_effective = st.checkbox(
                    "Effective date is approximate", disabled=unknown_effective
                )
                effective_on = st.date_input(
                    "Effective date", value=TODAY, max_value=TODAY,
                    disabled=unknown_effective,
                )
                context = st.text_area("Optional context", max_chars=2000)
                save_event = st.form_submit_button("Add to medication history")
            if save_event:
                try:
                    db.add_medication_event(
                        medication_id, new_dose,
                        previous_dose=previous_dose,
                        effective_on=None if unknown_effective else effective_on.isoformat(),
                        date_estimated=approximate_effective and not unknown_effective,
                        context=context,
                        correction_of_id=correction_choices[correction_label],
                    )
                except ValueError as exc:
                    _show_error("Could not record dose history", exc)
                else:
                    st.success("Dose history event added. Earlier history was retained.")
                    st.rerun()
        if past_events:
            st.markdown("**Recorded dose history**")
            for event in past_events:
                st.caption(
                    f"{event['effective_on'] or 'Date unknown'} · "
                    f"{event['previous_dose'] or 'Not recorded'} → "
                    f"{event['new_dose'] or 'Not recorded'} · "
                    f"{event['event_type'].replace('_', ' ')}"
                    + (f" · correction of #{event['correction_of_id']}" if event["correction_of_id"] else "")
                )

        st.divider()
        st.subheader("Daily medication check-in")
        st.caption("A blank check-in stays unknown. No missed-dose record is created unless you select it.")
        st.caption(
            "For questions about what to do after a missed dose, contact your "
            "prescriber or pharmacist."
        )
        active_medications = [item for item in medication_records if item["status"] == "Active"]
        if not active_medications:
            st.info("Add or activate a medication to record a check-in.")
        for item in active_medications:
            med_id = int(item["id"])
            with st.container(border=True):
                st.markdown(f"**{item['name']}**")
                status_key = f"med_checkin_status_{med_id}"
                reset_key = f"reset_med_checkin_status_{med_id}"
                if st.session_state.pop(reset_key, False):
                    st.session_state[status_key] = "No check-in (unknown)"
                    st.session_state.pop(f"med_checkin_reason_{med_id}", None)
                    st.session_state.pop(f"med_checkin_note_{med_id}", None)
                selected_status = st.selectbox(
                    "Check-in",
                    list(CHECKIN_LABELS),
                    key=status_key,
                    help="Leaving this at No check-in records nothing.",
                )
                if CHECKIN_LABELS[selected_status] != "missed":
                    st.session_state.pop(f"med_checkin_reason_{med_id}", None)
                    st.session_state.pop(f"med_checkin_note_{med_id}", None)
                reason = ""
                note = ""
                if CHECKIN_LABELS[selected_status] == "missed":
                    reason_key = f"med_checkin_reason_{med_id}"
                    reason_choice = st.selectbox(
                        "Optional reason", ["Not provided", *MISSED_REASONS],
                        key=reason_key,
                    )
                    reason = "" if reason_choice == "Not provided" else reason_choice
                    note = st.text_input(
                        "Optional note", key=f"med_checkin_note_{med_id}", max_chars=1000
                    )
                    st.caption("No judgment—this is simply your record.")
                if st.button("Save check-in", key=f"save_med_checkin_{med_id}"):
                    status = CHECKIN_LABELS[selected_status]
                    if status is None:
                        st.info("No entry saved. No check-in remains unknown.")
                    else:
                        try:
                            db.add_medication_checkin(
                                med_id, status, missed_reason=reason, notes=note
                            )
                        except ValueError as exc:
                            _show_error("Could not save check-in", exc)
                        else:
                            st.session_state[reset_key] = True
                            st.success("Check-in saved.")
                            st.rerun()
        recent_checkins = db.get_medication_checkins()
        if recent_checkins:
            st.markdown("**Recent check-ins**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "When": item["checked_at"],
                            "Medication": item["medication_name"],
                            "Status": str(item["status"]).replace("_", " "),
                            "Reason": item["missed_reason"] or "—",
                        }
                        for item in recent_checkins[-20:][::-1]
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
            checkin_options = {
                f"{item['checked_at']} · {item['medication_name']} · {item['status']} "
                f"(#{item['id']})": int(item["id"])
                for item in recent_checkins[-20:][::-1]
            }
            with st.expander("Remove an incorrect check-in"):
                checkin_label = st.selectbox(
                    "Check-in to remove", list(checkin_options),
                    key="remove_medication_checkin_choice",
                )
                if st.button("Delete selected check-in", key="delete_medication_checkin"):
                    db.delete_medication_checkin(checkin_options[checkin_label])
                    st.rerun()

with symptoms_tab:
    st.subheader("Symptom timeline")
    st.caption("Record your own words and observations; this tool does not diagnose or infer causes.")
    st.info(
        "If a symptom feels severe or urgent, contact an appropriate healthcare "
        "professional or service promptly. This app cannot assess or monitor urgent symptoms.",
        icon=":material/health_and_safety:",
    )
    with st.form("symptom_form", clear_on_submit=True):
        symptom_name = st.text_input("Symptom *", max_chars=200)
        onset_unknown = st.checkbox("Onset date unknown")
        onset_estimated = st.checkbox(
            "Onset date is approximate", disabled=onset_unknown
        )
        onset_date = st.date_input("When did it start?", value=TODAY, max_value=TODAY, disabled=onset_unknown)
        occurred_date = st.date_input("Date of this entry", value=TODAY, max_value=TODAY)
        occurred_time = st.time_input("Time of this entry", value=datetime.now().time().replace(second=0, microsecond=0))
        severity = st.slider("Severity (your rating)", 1, 10, 5)
        symptom_cols = st.columns(3)
        duration = symptom_cols[0].text_input("Duration (optional)")
        frequency = symptom_cols[1].text_input("Frequency (optional)")
        trend = symptom_cols[2].selectbox(
            "Recently", ["unchanged", "improving", "worsening"],
            format_func=lambda value: value.capitalize(),
        )
        impacts = st.multiselect(
            "How did this affect your day? (optional)",
            [
                "Skipped breakfast", "Missed morning class", "Difficulty concentrating",
                "Could not complete normal work", "Interrupted sleep",
                "Avoided social activities", "Other",
            ],
        )
        other_impact = st.text_area(
            "Your own description / additional impact details",
            placeholder="Use your own words, for example: nausea made me skip breakfast twice this week.",
            max_chars=2000,
        )
        symptom_notes = st.text_area("Optional personal notes", max_chars=3000)
        save_symptom = st.form_submit_button("Save symptom entry", type="primary")
    if save_symptom:
        impact_text = "; ".join([*impacts, other_impact.strip()] if other_impact.strip() else impacts)
        try:
            db.add_symptom_entry(
                symptom_name,
                severity,
                onset_on=None if onset_unknown else onset_date.isoformat(),
                onset_date_estimated=onset_estimated and not onset_unknown,
                occurred_at=datetime.combine(occurred_date, occurred_time).isoformat(),
                duration=duration,
                frequency=frequency,
                change_over_time=trend,
                daily_impact=impact_text,
                notes=symptom_notes,
            )
        except ValueError as exc:
            _show_error("Could not save symptom entry", exc)
        else:
            st.success("Symptom entry saved in your words.")
            if severity >= 9:
                st.warning(
                    "You marked this as severe. Consider contacting your healthcare "
                    "professional promptly. This app cannot assess urgent symptoms.",
                    icon=":material/health_and_safety:",
                )
            st.rerun()
    symptoms = db.get_symptom_entries()
    if symptoms:
        for item in reversed(symptoms[-30:]):
            with st.expander(
                f"{item['occurred_at'][:10]} · {item['symptom']} · {item['severity']}/10"
            ):
                st.write(f"**How this affected my day:** {item['daily_impact'] or 'Not recorded'}")
                st.caption(
                    f"Onset: {item['onset_on'] or 'unknown'} · Duration: "
                    f"{item['duration'] or 'not recorded'} · Frequency: "
                    f"{item['frequency'] or 'not recorded'} · {item['change_over_time']}"
                )
                if item["notes"]:
                    st.write(item["notes"])
                if int(item["severity"]) >= 9:
                    st.warning("For a severe or urgent concern, contact an appropriate healthcare service.")
                occurred = datetime.fromisoformat(str(item["occurred_at"]))
                with st.form(f"edit_symptom_{item['id']}"):
                    edited_name = st.text_input(
                        "Symptom", value=str(item["symptom"]),
                        key=f"edit_symptom_name_{item['id']}",
                    )
                    edit_severity = st.slider(
                        "Severity", 1, 10, int(item["severity"]),
                        key=f"edit_symptom_severity_{item['id']}",
                    )
                    edit_onset_unknown = st.checkbox(
                        "Onset date unknown",
                        value=item["onset_on"] is None,
                        key=f"edit_symptom_unknown_{item['id']}",
                    )
                    edit_onset = st.date_input(
                        "Onset date",
                        value=date.fromisoformat(str(item["onset_on"]))
                        if item["onset_on"] else TODAY,
                        max_value=TODAY,
                        disabled=edit_onset_unknown,
                        key=f"edit_symptom_onset_{item['id']}",
                    )
                    edit_onset_estimated = st.checkbox(
                        "Onset date approximate",
                        value=bool(item["onset_date_estimated"]),
                        key=f"edit_symptom_estimated_{item['id']}",
                        disabled=edit_onset_unknown,
                    )
                    edit_occurred_date = st.date_input(
                        "Entry date", value=occurred.date(), max_value=TODAY,
                        key=f"edit_symptom_date_{item['id']}",
                    )
                    edit_occurred_time = st.time_input(
                        "Entry time", value=occurred.time().replace(second=0, microsecond=0),
                        key=f"edit_symptom_time_{item['id']}",
                    )
                    edit_duration = st.text_input(
                        "Duration", value=str(item["duration"]),
                        key=f"edit_symptom_duration_{item['id']}",
                    )
                    edit_frequency = st.text_input(
                        "Frequency", value=str(item["frequency"]),
                        key=f"edit_symptom_frequency_{item['id']}",
                    )
                    edit_trend = st.selectbox(
                        "Recently", ["unchanged", "improving", "worsening"],
                        index=["unchanged", "improving", "worsening"].index(
                            str(item["change_over_time"])
                        ),
                        key=f"edit_symptom_trend_{item['id']}",
                    )
                    edit_impact = st.text_area(
                        "How did this affect your day?",
                        value=str(item["daily_impact"]),
                        key=f"edit_symptom_impact_{item['id']}",
                    )
                    edit_notes = st.text_area(
                        "Notes", value=str(item["notes"]),
                        key=f"edit_symptom_notes_{item['id']}",
                    )
                    save_symptom_edit = st.form_submit_button("Save symptom changes")
                if save_symptom_edit:
                    try:
                        db.update_symptom_entry(
                            int(item["id"]), edited_name, edit_severity,
                            onset_on=None if edit_onset_unknown else edit_onset.isoformat(),
                            onset_date_estimated=edit_onset_estimated and not edit_onset_unknown,
                            occurred_at=datetime.combine(
                                edit_occurred_date, edit_occurred_time
                            ).isoformat(),
                            duration=edit_duration,
                            frequency=edit_frequency,
                            change_over_time=edit_trend,
                            daily_impact=edit_impact,
                            notes=edit_notes,
                        )
                    except ValueError as exc:
                        _show_error("Could not update symptom entry", exc)
                    else:
                        st.success("Symptom entry updated.")
                        st.rerun()
                if st.button("Delete entry", key=f"delete_symptom_{item['id']}"):
                    db.delete_symptom_entry(int(item["id"]))
                    st.rerun()
    else:
        st.info("No symptom entries yet.")

with goals_tab:
    st.subheader("What do I want to get back to doing?")
    with st.form("wellness_goal_form", clear_on_submit=True):
        goal_title = st.text_input("Goal *", placeholder="Make it to my morning class")
        goal_description = st.text_area("What does this mean to you? (optional)")
        no_target_date = st.checkbox("No target date")
        target_date = st.date_input("Optional target date", value=TODAY, min_value=TODAY, disabled=no_target_date)
        goal_status = st.selectbox("Current self-reported status", GOAL_STATUSES)
        progress_note = st.text_area("Progress note (optional)")
        save_goal = st.form_submit_button("Add personal goal")
    if save_goal:
        try:
            db.add_wellness_goal(
                goal_title,
                description=goal_description,
                target_on=None if no_target_date else target_date.isoformat(),
                status=goal_status,
                progress_note=progress_note,
            )
        except ValueError as exc:
            _show_error("Could not save goal", exc)
        else:
            st.success("Your goal was saved.")
            st.rerun()
    goals = db.get_wellness_goals()
    for goal in goals:
        with st.expander(f"{goal['title']} · {goal['status']}"):
            st.write(goal["description"] or "No description added.")
            with st.form(f"edit_goal_{goal['id']}"):
                goal_new_title = st.text_input("Goal title", value=str(goal["title"]))
                goal_new_description = st.text_area("Description", value=str(goal["description"]))
                goal_no_target = st.checkbox(
                    "No target date",
                    value=goal["target_on"] is None,
                    key=f"goal_no_target_{goal['id']}",
                )
                goal_new_target = st.date_input(
                    "Target date",
                    value=date.fromisoformat(str(goal["target_on"]))
                    if goal["target_on"] else TODAY,
                    disabled=goal_no_target,
                    key=f"goal_target_{goal['id']}",
                )
                goal_new_status = st.selectbox(
                    "Status", GOAL_STATUSES, index=GOAL_STATUSES.index(str(goal["status"]))
                )
                goal_new_note = st.text_area("Progress note", value=str(goal["progress_note"]))
                save_goal_update = st.form_submit_button("Save progress")
            if save_goal_update:
                try:
                    db.update_wellness_goal(
                        int(goal["id"]),
                        title=goal_new_title,
                        description=goal_new_description,
                        target_on=None if goal_no_target else goal_new_target.isoformat(),
                        status=goal_new_status,
                        progress_note=goal_new_note,
                    )
                except ValueError as exc:
                    _show_error("Could not update goal", exc)
                else:
                    st.success("Progress updated. Previous progress notes are retained.")
                    st.rerun()
            updates = [
                update for update in db.get_wellness_goal_updates()
                if update["goal_id"] == goal["id"]
            ]
            if updates:
                st.caption("Progress history")
                for update in updates:
                    st.caption(f"{update['recorded_at'][:10]} · {update['status']} · {update['progress_note']}")
            if st.button("Delete goal", key=f"delete_goal_{goal['id']}"):
                db.delete_wellness_goal(int(goal["id"]))
                st.rerun()
    if not goals:
        st.info("Create a personally meaningful goal when you are ready. Progress is yours to define.")

with questions_tab:
    st.subheader("Questions for my prescriber")
    with st.form("prescriber_question_form", clear_on_submit=True):
        question_text = st.text_input("Add a question", max_chars=1000)
        priority = st.checkbox("Pin as my priority question")
        add_question = st.form_submit_button("Add question")
    if add_question:
        try:
            db.add_prescriber_question(question_text, pinned=priority)
        except ValueError as exc:
            _show_error("Could not save question", exc)
        else:
            st.success("Question saved. The app does not answer medical questions.")
            st.rerun()
    questions = db.get_prescriber_questions()
    if questions:
        question_labels = {
            f"{'★ Priority · ' if item['pinned'] else ''}{item['question']} "
            f"({'answered' if item['answered'] else 'unanswered'})": int(item["id"])
            for item in questions
        }
        question_label = st.selectbox("Select a question to edit", list(question_labels))
        question_id = question_labels[question_label]
        selected_question = next(item for item in questions if item["id"] == question_id)
        with st.form(f"edit_question_{question_id}"):
            edited_question = st.text_area(
                "Question wording", value=str(selected_question["question"]), max_chars=1000
            )
            answered = st.checkbox("Mark answered", value=bool(selected_question["answered"]))
            pinned = st.checkbox("Pin as priority (only one at a time)", value=bool(selected_question["pinned"]))
            update_question = st.form_submit_button("Save question")
        if update_question:
            try:
                db.update_prescriber_question(
                    question_id, edited_question, answered=answered, pinned=pinned
                )
            except ValueError as exc:
                _show_error("Could not update question", exc)
            else:
                st.success("Question updated.")
                st.rerun()
        if st.button("Delete selected question", key=f"delete_question_{question_id}"):
            db.delete_prescriber_question(question_id)
            st.rerun()
    else:
        st.info("Add questions whenever they come to mind. Your priority question appears in follow-up preparation.")

with prep_tab:
    st.subheader("Prepare for my follow-up")
    st.caption("A structured summary of your recorded observations—no diagnosis or causal conclusions.")
    report_start, report_end = st.columns(2)
    start = report_start.date_input(
        "Report from", value=TODAY - timedelta(days=13), max_value=TODAY, key="followup_start"
    )
    end = report_end.date_input(
        "Report to", value=TODAY, max_value=TODAY, key="followup_end"
    )
    section_names = [
        "Medication history", "Dose check-ins", "Symptoms and daily impact",
        "Mood and sleep", "Personal wellness goals", "Questions for my prescriber",
        "Additional notes",
    ]
    with st.form("followup_content_form"):
        st.markdown("**Choose the sections to include**")
        include_sections = [
            section for section in section_names
            if st.checkbox(section, value=True, key=f"include_section_{section}")
        ]
        user_notes = st.text_area("Additional notes (optional)", max_chars=4000)
        include_journal = st.checkbox("Include selected journal excerpts (optional)", value=False)
        create_preview = st.form_submit_button(
            "Create follow-up preview", type="primary", icon=":material/preview:"
        )
    journals = db.get_journal_entries(limit=None, since=start.isoformat(), until=end.isoformat())
    journal_labels = {
        f"{item['entry_date']} · {item.get('title') or 'Journal entry'} (#{item['id']})": item
        for item in journals
    }
    selected_journal_labels = st.multiselect(
        "Select individual journal excerpts (nothing is selected by default)",
        list(journal_labels),
        key="followup_journal_select",
    )
    selected_journal_labels = [
        label for label in selected_journal_labels if label in journal_labels
    ]
    excerpts: list[str] = []
    for label in selected_journal_labels:
        item = journal_labels[label]
        excerpts.append(
            st.text_area(
                f"Review/edit excerpt · {label}",
                value=str(item["content"]),
                key=f"followup_excerpt_{item['id']}",
                max_chars=4000,
            )
        )
    journal_snapshot = (
        start.isoformat(),
        end.isoformat(),
        tuple(
            (int(journal_labels[label]["id"]), excerpt)
            for label, excerpt in zip(selected_journal_labels, excerpts)
        ),
    )
    if selected_journal_labels:
        approve_journal = st.button(
            "Approve these exact excerpts for inclusion",
            key="approve_followup_journal",
        )
        if approve_journal:
            st.session_state["approved_followup_journal_snapshot"] = journal_snapshot
    journal_approved = (
        bool(selected_journal_labels)
        and st.session_state.get("approved_followup_journal_snapshot")
        == journal_snapshot
    )
    if selected_journal_labels and not journal_approved:
        st.caption(
            "Journal excerpts stay excluded until you approve this exact selection and wording."
        )
    if include_journal and selected_journal_labels and journal_approved:
        include_sections.append("Selected journal excerpts")
    elif include_journal:
        st.caption("Journal content will be omitted unless the exact excerpts are approved.")

    if create_preview:
        if start > end:
            st.error("Report start date must be on or before end date.")
        elif include_journal and selected_journal_labels and not journal_approved:
            st.error("Review and confirm the exact selected journal excerpts before including them.")
        else:
            try:
                markdown, daily_mood = build_followup_report(
                    db,
                    start.isoformat(),
                    end.isoformat(),
                    sections=include_sections,
                    notes=user_notes,
                    journal_excerpts=excerpts if include_journal and journal_approved else (),
                    generated_on=TODAY.isoformat(),
                )
            except ValueError as exc:
                _show_error("Could not prepare report", exc)
            else:
                st.session_state["followup_report_markdown"] = markdown
                st.session_state["followup_report_start"] = start.isoformat()
                st.session_state["followup_report_end"] = end.isoformat()
                st.session_state["followup_report_mood"] = daily_mood
                st.session_state["followup_report_edited"] = markdown
                st.session_state.pop("followup_report_approved_content", None)
                st.rerun()
    report_markdown = st.session_state.get("followup_report_markdown")
    if report_markdown:
        st.divider()
        st.markdown("### Exact report preview")
        edited_report = st.text_area(
            "Review or edit the report content before export",
            value=report_markdown,
            height=460,
            key="followup_report_edited",
        )
        st.markdown(edited_report)
        if REPORT_DISCLAIMER not in edited_report:
            st.warning("Keep the required report disclaimer in the preview before exporting.")
        confirm_export = st.button(
            "Confirm this exact preview and enable exports",
            type="primary",
            disabled=REPORT_DISCLAIMER not in edited_report,
        )
        if confirm_export:
            st.session_state["followup_report_approved_content"] = edited_report
        if (
            st.session_state.get("followup_report_approved_content")
            == edited_report
        ):
            file_stem = (
                f"medication-wellness-follow-up-{st.session_state['followup_report_start']}"
                f"-to-{st.session_state['followup_report_end']}"
            )
            col_a, col_b = st.columns(2)
            col_a.download_button(
                "Download approved Markdown",
                data=edited_report,
                file_name=f"{file_stem}.md",
                mime="text/markdown",
                width="stretch",
            )
            try:
                pdf = create_pdf(
                    edited_report,
                    st.session_state["followup_report_mood"],
                    st.session_state["followup_report_start"],
                    st.session_state["followup_report_end"],
                    TODAY.isoformat(),
                    ensure_disclaimer=False,
                )
            except (OSError, ValueError, RuntimeError, LayoutError) as exc:
                _show_error("Could not create PDF", exc)
            else:
                col_b.download_button(
                    "Download approved PDF",
                    data=pdf,
                    file_name=f"{file_stem}.pdf",
                    mime="application/pdf",
                    width="stretch",
                )
        elif st.session_state.get("followup_report_approved_content") is not None:
            st.info("The preview changed after approval. Review it and confirm again.")

with contact_tab:
    st.subheader("My Clinic / Prescriber Contact")
    contact = db.get_clinic_contact() or {}
    if st.session_state.pop("reset_clinic_contact_form", False):
        for field in (
            "clinic_name", "prescriber_name", "phone", "email", "appointment_details"
        ):
            st.session_state.pop(f"clinic_{field}", None)
    with st.form("clinic_contact_form"):
        clinic_name = st.text_input(
            "Clinic name", value=str(contact.get("clinic_name", "")), key="clinic_clinic_name"
        )
        prescriber_name = st.text_input(
            "Prescriber's name", value=str(contact.get("prescriber_name", "")),
            key="clinic_prescriber_name",
        )
        phone = st.text_input(
            "Phone number", value=str(contact.get("phone", "")), key="clinic_phone"
        )
        email = st.text_input(
            "Email address (optional)", value=str(contact.get("email", "")),
            key="clinic_email",
        )
        appointment_details = st.text_area(
            "Appointment details (optional)",
            value=str(contact.get("appointment_details", "")),
            key="clinic_appointment_details",
        )
        save_contact = st.form_submit_button("Save contact")
    if save_contact:
        try:
            db.save_clinic_contact(
                clinic_name=clinic_name,
                prescriber_name=prescriber_name,
                phone=phone,
                email=email,
                appointment_details=appointment_details,
            )
        except ValueError as exc:
            _show_error("Could not save contact", exc)
        else:
            st.success("Contact saved on this device. No records are sent to this contact.")
            st.rerun()
    if contact and st.button("Delete saved contact", icon=":material/delete:"):
        db.delete_clinic_contact()
        st.session_state["reset_clinic_contact_form"] = True
        st.success("Saved contact deleted.")
        st.rerun()
    if contact.get("phone"):
        st.link_button(
            f"Call {contact['phone']}",
            f"tel:{contact['phone']}",
            icon=":material/call:",
        )
    if contact.get("email"):
        st.link_button(
            "Email prescriber",
            f"mailto:{quote(str(contact['email']), safe='@.+-_')}",
            icon=":material/mail:",
        )
    st.caption("Tap-to-call and tap-to-email availability depends on your device.")
