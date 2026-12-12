"""Date-bounded, editable personal wellness report and exports."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from modules.charts import mood_line
from modules.wellness import ACTIVITIES
from modules.wellness_report import (
    build_report_markdown,
    collect_report_data,
    create_pdf,
    ensure_report_disclaimer,
    report_has_content,
    try_generate_neutral_summary,
)
from utils.app_state import get_chatbot, get_database
from utils.helpers import format_date, utc_now_iso
from utils.ui import privacy_caption

db = get_database()
today = date.today()
st.title("My Wellness Report", icon=":material/description:")
st.caption(
    "A date-bounded summary of your own recorded check-ins and the private content "
    "you explicitly choose to include."
)
st.info(
    "This is a personal wellness summary, not a clinical assessment or a replacement "
    "for a qualified professional. Summaries use only available records.",
    icon=":material/info:",
)
st.page_link(
    "app_pages/medication_wellness.py",
    label="Prepare for my follow-up",
    icon=":material/event_note:",
    query_params={"tab": "Follow-up preparation"},
)

period = st.segmented_control(
    "Report period",
    ["Previous 14 days", "Previous 30 days", "Custom range"],
    default="Previous 14 days",
    key="wellness_report_period",
)
if period == "Previous 30 days":
    start_date, end_date = today - timedelta(days=29), today
elif period == "Custom range":
    selected_range = st.date_input(
        "Choose start and end dates",
        value=(today - timedelta(days=13), today),
        max_value=today,
        key="wellness_report_custom_dates",
    )
    if not isinstance(selected_range, tuple) or len(selected_range) != 2:
        st.caption("Choose both a start date and an end date to continue.")
        start_date = end_date = None
    else:
        start_date, end_date = selected_range
else:
    start_date, end_date = today - timedelta(days=13), today

report_form_submitted = False
if start_date is not None and end_date is not None:
    start_iso, end_iso = start_date.isoformat(), end_date.isoformat()
    journals = db.get_journal_entries(limit=None, since=start_iso, until=end_iso)
    exercises = db.get_thought_reframing_exercises(
        limit=None, since=start_iso, until=end_iso
    )
    journal_options = {
        f"{format_date(str(entry['entry_date']))} · "
        f"{str(entry.get('title') or 'Journal entry')[:70]} "
        f"(#{entry['id']})": int(entry["id"])
        for entry in journals
    }
    exercise_options = {
        f"{str(entry['created_at'])[:10]} · "
        f"{str(entry['automatic_thought'])[:70]} (#{entry['id']})": int(entry["id"])
        for entry in exercises
    }
    strategy_options = {
        f"{activity.title} · {activity.category}": activity.id for activity in ACTIVITIES
    }
    selection_key = f"{start_iso}_{end_iso}"
    with st.form(f"wellness_report_form_{selection_key}"):
        st.subheader("Choose what to include")
        st.caption(
            "Journal entries are private. Only entries you select here are included "
            "in the report or sent to the local Ollama model for its summary."
        )
        selected_journals = st.multiselect(
            "Journal highlights (optional)",
            options=list(journal_options),
            key=f"report_journals_{selection_key}",
        )
        selected_exercises = st.multiselect(
            "Completed thought-reframing exercises (optional)",
            options=list(exercise_options),
            key=f"report_exercises_{selection_key}",
        )
        personal_reflection = st.text_area(
            "Personal reflection for this report (optional)",
            max_chars=4000,
            key=f"report_reflection_{selection_key}",
        )
        selected_strategies = st.multiselect(
            "Coping strategies you want to note (optional)",
            options=list(strategy_options),
            key=f"report_strategies_{selection_key}",
        )
        report_form_submitted = st.form_submit_button(
            "Generate report preview",
            icon=":material/description:",
            type="primary",
            width="stretch",
        )

    if report_form_submitted:
        journal_ids = [journal_options[label] for label in selected_journals]
        exercise_ids = [exercise_options[label] for label in selected_exercises]
        strategy_ids = [strategy_options[label] for label in selected_strategies]
        try:
            data = collect_report_data(
                db,
                start_iso,
                end_iso,
                selected_journal_ids=journal_ids,
                selected_exercise_ids=exercise_ids,
                personal_reflection=personal_reflection,
                coping_strategies=strategy_ids,
            )
        except ValueError as exc:
            st.error(f"Could not prepare report: {exc}", icon=":material/error:")
        else:
            ai_summary = None
            summary_error = None
            if report_has_content(data):
                ai_summary, summary_error = try_generate_neutral_summary(
                    get_chatbot().client, data
                )
            report_id = db.create_wellness_report(
                start_iso,
                end_iso,
                ai_summary,
                selected_journal_ids=journal_ids,
                selected_exercise_ids=exercise_ids,
                personal_reflection=personal_reflection,
                coping_strategies=strategy_ids,
            )
            generated_on = utc_now_iso()[:10]
            markdown = build_report_markdown(
                data, ai_summary, generated_on=generated_on
            )
            st.session_state["wellness_report_preview"] = {
                "report_id": report_id,
                "markdown": markdown,
                "daily_mood": data.daily_mood,
                "start_date": start_iso,
                "end_date": end_iso,
                "generated_on": generated_on,
                "summary_error": summary_error,
            }
            st.session_state["wellness_report_edited_markdown"] = markdown
            st.rerun()

preview = st.session_state.get("wellness_report_preview")
if preview:
    st.divider()
    st.subheader("Report preview")
    if preview["summary_error"]:
        st.warning(
            "The local AI summary could not be generated: "
            f"{preview['summary_error']} Recorded facts remain available below.",
            icon=":material/warning:",
        )
    if not preview["daily_mood"]:
        st.info(
            "Insufficient mood data for a trend chart. Other selected information "
            "and missing-data notes are still shown."
        )
    else:
        st.plotly_chart(
            mood_line(
                [
                    {
                        "entry_date": item["date"],
                        "score": item["score"],
                        "stress_level": None,
                        "sleep_hours": None,
                        "sleep_quality": None,
                        "emotions": [],
                        "note": "",
                    }
                    for item in preview["daily_mood"]
                ]
            ),
            width="stretch",
            config={"displayModeBar": False},
            alt="Daily average mood over the selected report date range",
            key=f"report_chart_{preview['report_id']}",
        )
    st.caption(
        f"{preview['start_date']} to {preview['end_date']} · "
        f"Generated {preview['generated_on']} · saved report #{preview['report_id']}"
    )
    edited_markdown = st.text_area(
        "Review and edit the report before exporting",
        key="wellness_report_edited_markdown",
        height=520,
    )
    export_markdown = ensure_report_disclaimer(edited_markdown)
    with st.expander("Rendered report preview", expanded=True):
        st.markdown(export_markdown)
    file_stem = f"wellness-report-{preview['start_date']}-to-{preview['end_date']}"
    download_columns = st.columns(2)
    download_columns[0].download_button(
        "Download Markdown",
        data=export_markdown,
        file_name=f"{file_stem}.md",
        mime="text/markdown",
        icon=":material/download:",
        width="stretch",
    )
    try:
        pdf_bytes = create_pdf(
            export_markdown,
            preview["daily_mood"],
            str(preview["start_date"]),
            str(preview["end_date"]),
            str(preview["generated_on"]),
        )
    except Exception as exc:
        st.error(f"Could not create the PDF export: {exc}", icon=":material/error:")
    else:
        download_columns[1].download_button(
            "Download PDF",
            data=pdf_bytes,
            file_name=f"{file_stem}.pdf",
            mime="application/pdf",
            icon=":material/picture_as_pdf:",
            width="stretch",
        )

with st.expander("Previously generated reports"):
    reports = db.get_wellness_reports()
    if reports:
        for report in reports:
            st.caption(
                f"{report['start_date']} to {report['end_date']} · "
                f"generated {str(report['created_at'])[:10]} · report #{report['id']}"
            )
    else:
        st.caption("No reports have been generated yet.")

privacy_caption()
