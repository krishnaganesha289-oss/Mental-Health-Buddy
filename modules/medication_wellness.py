"""Deterministic medication and wellness follow-up data helpers."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Iterable

from modules.analytics import daily_summary
from utils.helpers import validate_entry_date

if TYPE_CHECKING:
    from database.db import Database

REPORT_DISCLAIMER = (
    "This report contains information entered by the user. It is intended to "
    "support conversations with a healthcare professional and is not a medical "
    "diagnosis or treatment recommendation."
)

TIMELINE_CATEGORIES = (
    "Medication", "Dose change", "Dose check-in", "Symptom", "Mood", "Sleep", "Goal progress"
)


def build_unified_timeline(
    db: Database,
    start_date: str,
    end_date: str,
    categories: Iterable[str] = TIMELINE_CATEGORIES,
) -> list[dict[str, object]]:
    """Return user-recorded events in chronological order without inferred gaps."""
    start, end = validate_entry_date(start_date), validate_entry_date(end_date)
    if start > end:
        raise ValueError("Start date must be on or before end date")
    selected = set(categories)
    unknown = selected - set(TIMELINE_CATEGORIES)
    if unknown:
        raise ValueError(f"Unknown timeline category: {sorted(unknown)[0]}")
    events: list[dict[str, object]] = []

    def add(day: str, category: str, title: str, details: str, record_id: object) -> None:
        if category in selected and start <= day[:10] <= end:
            events.append({
                "date": day, "category": category, "title": title,
                "details": details, "record_id": record_id,
            })

    for medication in db.get_medications():
        if medication["started_on"]:
            add(
                str(medication["started_on"]), "Medication",
                f"Started {medication['name']}",
                f"Start date{' estimated' if medication['start_date_estimated'] else ''}; "
                f"status: {medication['status']}.",
                medication["id"],
            )
    for event in db.get_medication_events(since=start, until=end):
        effective_detail = (
            f"Effective date: {event['effective_on']}"
            + (" (estimated)" if event["date_estimated"] else "")
            if event["effective_on"]
            else f"Effective date unknown; recorded on {str(event['recorded_at'])[:10]}"
        )
        add(
            str(event["effective_on"] or str(event["recorded_at"])[:10]),
            "Dose change",
            f"{event['event_type'].replace('_', ' ').title()} · {event['medication_name']}"
            + (" · effective date unknown" if not event["effective_on"] else ""),
            f"{effective_detail}; {event['previous_dose'] or 'Not recorded'} → "
            f"{event['new_dose'] or 'Not recorded'}"
            + (f". {event['context']}" if event["context"] else ""),
            event["id"],
        )
    for checkin in db.get_medication_checkins(since=start, until=end):
        detail = f"Status: {str(checkin['status']).replace('_', ' ')}."
        if checkin["missed_reason"]:
            detail += f" Reason: {checkin['missed_reason']}."
        if checkin["notes"]:
            detail += f" Note: {checkin['notes']}"
        add(
            str(checkin["checked_at"])[:10], "Dose check-in",
            f"{checkin['medication_name']} check-in", detail, checkin["id"],
        )
    for symptom in db.get_symptom_entries(since=start, until=end):
        onset_detail = str(symptom["onset_on"] or "not recorded")
        if symptom["onset_on"] and symptom["onset_date_estimated"]:
            onset_detail += " (estimated)"
        detail = (
            f"Severity {symptom['severity']}/10; {symptom['change_over_time']}."
            f" Onset: {onset_detail}."
            + (f" Daily impact: {symptom['daily_impact']}" if symptom["daily_impact"] else "")
            + (f" Notes: {symptom['notes']}" if symptom["notes"] else "")
        )
        add(
            str(symptom["occurred_at"])[:10], "Symptom", str(symptom["symptom"]),
            detail, symptom["id"],
        )
    moods = db.get_moods(limit=None, since=start, until=end)
    for mood in moods:
        add(
            str(mood["entry_date"]), "Mood", f"Mood check-in · {mood['score']}/10",
            str(mood["note"] or "No note recorded."), mood["id"],
        )
        if mood["sleep_hours"] is not None or mood["sleep_quality"] is not None:
            add(
                str(mood["entry_date"]), "Sleep", "Sleep recorded",
                f"Hours: {mood['sleep_hours'] if mood['sleep_hours'] is not None else 'Not recorded'}; "
                f"quality: {mood['sleep_quality'] if mood['sleep_quality'] is not None else 'Not recorded'}.",
                mood["id"],
            )
    for update in db.get_wellness_goal_updates():
        add(
            str(update["recorded_at"])[:10], "Goal progress",
            str(update["goal_title"]), f"Status: {update['status']}."
            + (f" {update['progress_note']}" if update["progress_note"] else ""),
            update["id"],
        )
    return sorted(
        events,
        key=lambda item: (
            str(item["date"]), TIMELINE_CATEGORIES.index(str(item["category"])),
            int(item["record_id"]) if str(item["record_id"]).isdigit() else 0,
        ),
    )


def build_followup_report(
    db: Database,
    start_date: str,
    end_date: str,
    *,
    sections: Iterable[str],
    notes: str = "",
    journal_excerpts: Iterable[str] = (),
    generated_on: str | None = None,
) -> tuple[str, list[dict[str, object]]]:
    """Build the exact deterministic report content selected for preview/export."""
    start, end = validate_entry_date(start_date), validate_entry_date(end_date)
    if start > end:
        raise ValueError("Start date must be on or before end date")
    chosen = set(sections)
    allowed = {
        "Medication history", "Dose check-ins", "Symptoms and daily impact",
        "Mood and sleep", "Personal wellness goals", "Questions for my prescriber",
        "Additional notes", "Selected journal excerpts",
    }
    if chosen - allowed:
        raise ValueError("Unknown follow-up report section")
    lines = [
        "# Medication & Wellness Follow-up Report",
        f"Report date: {generated_on or date.today().isoformat()}",
        f"Reporting period: {start} to {end}",
        "",
        "This summary contains recorded observations. Dates and events are shown "
        "together without asserting cause or providing treatment recommendations.",
    ]
    if "Medication history" in chosen:
        lines.extend(["", "## Medication history"])
        medications = db.get_medications()
        if not medications:
            lines.append("No medication records were entered.")
        for item in medications:
            started = item["started_on"] or "Start date not recorded"
            if item["start_date_estimated"] and item["started_on"]:
                started += " (estimated)"
            lines.append(
                f"- {item['name']} · started: {started} · current entered dose: "
                f"{item['dose'] or 'not recorded'} {item['dose_unit']} · "
                f"frequency: {item['frequency'] or 'not recorded'} · status: {item['status']}."
            )
            if item["prescriber"]:
                lines.append(f"  - Prescriber entered: {item['prescriber']}")
            if item["notes"]:
                lines.append(f"  - Medication note: {item['notes']}")
            events = [
                event for event in db.get_medication_events(since=start, until=end)
                if event["medication_id"] == item["id"]
            ]
            for event in events:
                date_text = event["effective_on"] or "Date unknown"
                if event["date_estimated"] and event["effective_on"]:
                    date_text += " (estimated)"
                lines.append(
                    f"  - {date_text}: {event['previous_dose'] or 'Not recorded'} → "
                    f"{event['new_dose'] or 'Not recorded'}"
                    + (f"; {event['context']}" if event["context"] else "")
                    + f" [recorded {str(event['recorded_at'])[:10]}]."
                )
    if "Dose check-ins" in chosen:
        lines.extend(["", "## Dose check-ins"])
        checkins = db.get_medication_checkins(since=start, until=end)
        checked_medication_ids = {int(item["medication_id"]) for item in checkins}
        unrecorded_medications = [
            item["name"]
            for item in db.get_medications()
            if int(item["id"]) not in checked_medication_ids
            and (item["started_on"] is None or str(item["started_on"]) <= end)
        ]
        if unrecorded_medications:
            lines.append(
                "No check-in was recorded for "
                + ", ".join(unrecorded_medications)
                + " in this period; status is unknown, not a missed dose."
            )
        elif not checkins:
            lines.append("No medications or dose check-ins were recorded in this period.")
        if checkins:
            status_counts = {
                status: sum(1 for item in checkins if item["status"] == status)
                for status in ("taken", "missed", "not_applicable", "prefer_not_to_say")
            }
            lines.append(
                "Recorded check-ins: "
                + ", ".join(
                    f"{status.replace('_', ' ')} {count}"
                    for status, count in status_counts.items()
                    if count
                )
                + "."
            )
        for item in checkins:
            lines.append(
                f"- {item['checked_at']} · {item['medication_name']} · "
                f"{str(item['status']).replace('_', ' ')}"
                + (f" · reason: {item['missed_reason']}" if item["missed_reason"] else "")
                + (f" · note: {item['notes']}" if item["notes"] else "")
            )
    if "Symptoms and daily impact" in chosen:
        lines.extend(["", "## Symptoms and daily impact"])
        symptoms = db.get_symptom_entries(since=start, until=end)
        if not symptoms:
            lines.append("No symptom entries were recorded in this period.")
        for item in symptoms:
            onset = item["onset_on"] or "not recorded"
            if item["onset_date_estimated"] and item["onset_on"]:
                onset += " (estimated)"
            lines.append(
                f"- {item['occurred_at']} · {item['symptom']} · severity "
                f"{item['severity']}/10 · onset: {onset} · duration: "
                f"{item['duration'] or 'not recorded'} · frequency: "
                f"{item['frequency'] or 'not recorded'} · change: {item['change_over_time']}."
            )
            lines.append(f"  - How this affected my day: {item['daily_impact'] or 'Not recorded'}")
            if item["notes"]:
                lines.append(f"  - My notes: {item['notes']}")
    daily_mood: list[dict[str, object]] = []
    if "Mood and sleep" in chosen:
        lines.extend(["", "## Mood and sleep"])
        moods = db.get_moods(limit=None, since=start, until=end)
        summary = daily_summary(moods)
        daily_mood = [
            {"date": str(row["entry_date"]), "score": round(float(row["mood"]), 2)}
            for _, row in summary.iterrows()
        ]
        if not moods:
            lines.append("No mood or sleep check-ins were recorded in this period.")
        for item in moods:
            lines.append(
                f"- {item['entry_date']} · mood {item['score']}/10"
                + (f" · stress {item['stress_level']}/10" if item["stress_level"] is not None else "")
                + (f" · sleep {item['sleep_hours']} hours" if item["sleep_hours"] is not None else "")
                + (f" · sleep quality {item['sleep_quality']}/5" if item["sleep_quality"] is not None else "")
            )
    if "Personal wellness goals" in chosen:
        lines.extend(["", "## Personal wellness goals"])
        goals = db.get_wellness_goals()
        if not goals:
            lines.append("No personal goals were entered.")
        for goal in goals:
            lines.append(
                f"- {goal['title']} · status: {goal['status']}"
                + (f" · target: {goal['target_on']}" if goal["target_on"] else "")
                + (f" · {goal['progress_note']}" if goal["progress_note"] else "")
            )
    if "Questions for my prescriber" in chosen:
        lines.extend(["", "## Questions for my prescriber"])
        questions = db.get_prescriber_questions()
        if not questions:
            lines.append("No questions were added.")
        for question in questions:
            lines.append(
                f"- {'Priority · ' if question['pinned'] else ''}{question['question']} "
                f"({'answered' if question['answered'] else 'unanswered'})"
            )
    if "Additional notes" in chosen:
        lines.extend(["", "## Additional notes", notes.strip() or "No additional notes provided."])
    if "Selected journal excerpts" in chosen:
        lines.extend(["", "## Selected journal excerpts"])
        excerpts = [item.strip() for item in journal_excerpts if item.strip()]
        lines.extend(f"- {item}" for item in excerpts) if excerpts else lines.append(
            "No journal excerpts selected."
        )
    lines.extend(["", "---", REPORT_DISCLAIMER, ""])
    return "\n".join(lines), daily_mood
