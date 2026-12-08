"""Pandas/Plotly-ready analytics over mood check-ins.

All calculations are descriptive. Observations describe the user's own entries
and never claim causation or diagnosis.
"""

from __future__ import annotations

import math
import calendar
from collections import Counter
from datetime import date, timedelta
from typing import Iterable, Mapping

import pandas as pd

from modules.emotion_detector import ALL_EMOTIONS
from utils.helpers import validate_entry_date

OBSERVATION_DISCLAIMER = (
    "These observations describe your own check-in data; they do not establish "
    "medical causation or a diagnosis."
)

FRAME_COLUMNS = [
    "id",
    "entry_date",
    "mood",
    "stress",
    "sleep_hours",
    "sleep_quality",
    "emotions",
    "note",
    "created_at",
]


def checkin_frame(entries: Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Convert stored check-ins into a typed, date-sorted frame."""
    rows = []
    for entry in entries:
        rows.append(
            {
                "id": entry.get("id"),
                "entry_date": entry.get("entry_date"),
                "mood": entry.get("score"),
                "stress": entry.get("stress_level"),
                "sleep_hours": entry.get("sleep_hours"),
                "sleep_quality": entry.get("sleep_quality"),
                "emotions": list(entry.get("emotions") or []),
                "note": entry.get("note") or "",
                "created_at": entry.get("created_at"),
            }
        )
    if not rows:
        return pd.DataFrame(columns=FRAME_COLUMNS)

    frame = pd.DataFrame(rows)
    frame["entry_date"] = pd.to_datetime(frame["entry_date"], errors="coerce")
    frame = frame.dropna(subset=["entry_date"])
    for column in ("mood", "stress", "sleep_hours", "sleep_quality"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(["entry_date", "id"]).reset_index(drop=True)


def daily_summary(entries: Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Average each metric per day."""
    frame = checkin_frame(entries)
    columns = [
        "entry_date",
        "mood",
        "stress",
        "sleep_hours",
        "sleep_quality",
        "checkins",
    ]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    summary = (
        frame.groupby("entry_date", as_index=False)
        .agg(
            mood=("mood", "mean"),
            stress=("stress", "mean"),
            sleep_hours=("sleep_hours", "mean"),
            sleep_quality=("sleep_quality", "mean"),
            checkins=("id", "count"),
        )
        .sort_values("entry_date")
    )
    summary["entry_date"] = summary["entry_date"].dt.strftime("%Y-%m-%d")
    return summary[columns].reset_index(drop=True)


def _period_summary(
    entries: Iterable[Mapping[str, object]], period: str, label: str
) -> pd.DataFrame:
    frame = checkin_frame(entries)
    columns = [label, "mood", "stress", "sleep_hours", "checkins"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    frame[label] = frame["entry_date"].dt.to_period(period).dt.start_time
    summary = (
        frame.groupby(label, as_index=False)
        .agg(
            mood=("mood", "mean"),
            stress=("stress", "mean"),
            sleep_hours=("sleep_hours", "mean"),
            checkins=("id", "count"),
        )
        .sort_values(label)
    )
    summary[label] = summary[label].dt.strftime("%Y-%m-%d")
    return summary[columns].reset_index(drop=True)


def weekly_summary(entries: Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Average metrics per ISO week (labelled by week start)."""
    return _period_summary(entries, "W", "week")


def monthly_summary(entries: Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Average metrics per calendar month."""
    return _period_summary(entries, "M", "month")


def mood_band_summary(
    entries: Iterable[Mapping[str, object]], period: str = "D"
) -> pd.DataFrame:
    """Count recorded mood scores in transparent low, middle, and high bands."""
    frame = checkin_frame(entries)
    columns = ["period", "difficult", "neutral", "positive"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    if period not in {"D", "W", "M"}:
        raise ValueError("period must be 'D', 'W', or 'M'")
    frame["period"] = frame["entry_date"].dt.to_period(period).dt.start_time
    frame["band"] = pd.cut(
        frame["mood"],
        bins=[0, 3, 6, 10],
        labels=["difficult", "neutral", "positive"],
        include_lowest=True,
    )
    summary = (
        frame.groupby(["period", "band"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(columns=["difficult", "neutral", "positive"], fill_value=0)
        .reset_index()
        .rename_axis(None, axis=1)
    )
    summary["period"] = summary["period"].dt.strftime("%Y-%m-%d")
    return summary[columns]


def mood_calendar_month(
    entries: Iterable[Mapping[str, object]], year: int, month: int
) -> pd.DataFrame:
    """Return a Monday-first calendar grid, leaving unrecorded days empty."""
    if month < 1 or month > 12:
        raise ValueError("month must be between 1 and 12")
    if year < 1:
        raise ValueError("year must be positive")

    daily = daily_summary(entries)
    values = {
        row["entry_date"]: (float(row["mood"]), int(row["checkins"]))
        for _, row in daily.iterrows()
        if str(row["entry_date"]).startswith(f"{year:04d}-{month:02d}-")
    }
    rows: list[dict[str, object]] = []
    for week_index, week in enumerate(calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)):
        for weekday, day in enumerate(week):
            entry_date = date(year, month, day).isoformat() if day else None
            mood, checkins = values.get(entry_date, (None, 0))
            rows.append(
                {
                    "week": week_index + 1,
                    "weekday": weekday,
                    "day": day or None,
                    "entry_date": entry_date,
                    "mood": mood,
                    "checkins": checkins,
                }
            )
    return pd.DataFrame(rows)


def emotion_distribution(entries: Iterable[Mapping[str, object]]) -> dict[str, int]:
    """Count emotion tags across check-ins, most frequent first."""
    counts: Counter[str] = Counter()
    supported = set(ALL_EMOTIONS)
    for entry in entries:
        raw_tags = entry.get("emotions") or []
        tags = [raw_tags] if isinstance(raw_tags, str) else raw_tags
        counts.update(
            tag.strip().lower()
            for tag in tags
            if isinstance(tag, str) and tag.strip().lower() in supported
        )
    return dict(counts.most_common())


def stress_trend(entries: Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Daily average stress, omitting days without a stress rating."""
    summary = daily_summary(entries)
    columns = ["entry_date", "stress"]
    if summary.empty:
        return pd.DataFrame(columns=columns)
    trend = summary.dropna(subset=["stress"])[columns]
    return trend.reset_index(drop=True)


def sleep_mood_correlation(
    entries: Iterable[Mapping[str, object]],
) -> float | None:
    """Pearson correlation for sleep hours vs mood, or None with <3 pairs."""
    frame = checkin_frame(entries).dropna(subset=["sleep_hours", "mood"])
    if len(frame) < 3:
        return None
    value = frame["sleep_hours"].corr(frame["mood"])
    if value is None or math.isnan(float(value)):
        return None
    return round(float(value), 3)


def _average(values: Iterable[float]) -> float | None:
    clean = [float(value) for value in values]
    return sum(clean) / len(clean) if clean else None


def _entries_between(
    entries: list[Mapping[str, object]], start: date, end: date
) -> list[Mapping[str, object]]:
    selected = []
    for entry in entries:
        try:
            entry_date = date.fromisoformat(str(entry.get("entry_date")))
        except ValueError:
            continue
        if start <= entry_date <= end:
            selected.append(entry)
    return selected


def observations(
    entries: Iterable[Mapping[str, object]], today: str | date | None = None
) -> list[str]:
    """Return short, personalised, non-clinical observations."""
    items = list(entries)
    if not items:
        return [
            "No check-ins yet — add your first check-in to start seeing patterns.",
            OBSERVATION_DISCLAIMER,
        ]

    if len(items) < 3:
        return [
            f"Only a few check-ins so far ({len(items)}). Patterns become more useful "
            "after about a week of daily entries.",
            OBSERVATION_DISCLAIMER,
        ]

    notes: list[str] = []
    average_mood = _average(float(entry["score"]) for entry in items)
    if average_mood is not None:
        notes.append(
            f"Your average mood is {average_mood:.1f}/10 across {len(items)} check-ins."
        )

    stress = _average(
        float(entry["stress_level"])
        for entry in items
        if entry.get("stress_level") is not None
    )
    if stress is not None:
        if stress >= 7:
            notes.append(
                f"Stress has been high (average {stress:.1f}/10). A short grounding "
                "or breathing exercise may be worth trying."
            )
        else:
            notes.append(f"Stress has averaged {stress:.1f}/10.")

    sleep = _average(
        float(entry["sleep_hours"])
        for entry in items
        if entry.get("sleep_hours") is not None
    )
    if sleep is not None:
        if sleep < 6.5:
            notes.append(
                f"Sleep has averaged {sleep:.1f}h; shorter sleep often overlaps with "
                "lower mood, though one does not prove the other."
            )
        else:
            notes.append(
                f"Sleep has averaged {sleep:.1f}h. Here is how it lines up with mood."
            )

    distribution = emotion_distribution(items)
    if distribution:
        tag, count = next(iter(distribution.items()))
        notes.append(f"The most frequent emotion tag is “{tag}” ({count} times).")

    correlation = sleep_mood_correlation(items)
    if correlation is not None and abs(correlation) >= 0.4:
        direction = "together" if correlation > 0 else "in opposite directions"
        notes.append(
            f"Sleep and mood have tended to move {direction} in your entries "
            f"(r = {correlation:.2f}); this is a pattern, not proof of cause."
        )

    streak = checkin_streak(items, today=today)
    if streak >= 2:
        notes.append(f"You have checked in {streak} days in a row.")

    notes.append(OBSERVATION_DISCLAIMER)
    return notes


def checkin_streak(
    entries: Iterable[Mapping[str, object]], today: str | date | None = None
) -> int:
    """Count consecutive check-in days ending today or yesterday."""
    dates = sorted(
        {
            date.fromisoformat(str(entry.get("entry_date")))
            for entry in entries
            if entry.get("entry_date")
        },
        reverse=True,
    )
    if not dates:
        return 0
    end = date.fromisoformat(validate_entry_date(today))
    if (end - dates[0]).days > 1:
        return 0
    streak = 1
    expected = dates[0] - timedelta(days=1)
    for value in dates[1:]:
        if value == expected:
            streak += 1
            expected -= timedelta(days=1)
        else:
            break
    return streak


def today_summary(
    entries: Iterable[Mapping[str, object]], today: str | date | None = None
) -> Mapping[str, object] | None:
    """Return the entry for a given date (defaults to today)."""
    target = validate_entry_date(today)
    for entry in entries:
        if str(entry.get("entry_date")) == target:
            return entry
    return None


def filter_by_range(
    entries: Iterable[Mapping[str, object]],
    days: int | None,
    today: str | date | None = None,
) -> list[Mapping[str, object]]:
    """Return entries in the last ``days`` days, or all when days is None."""
    items = list(entries)
    if days is None:
        return items
    if days < 1:
        raise ValueError("days must be at least one")
    end = date.fromisoformat(validate_entry_date(today))
    start = end - timedelta(days=days - 1)
    return _entries_between(items, start, end)


def journal_activity(entries: Iterable[Mapping[str, object]]) -> dict[str, object]:
    """Summarise journal activity without exposing entry text."""
    items = list(entries)
    dates = sorted(
        {
            str(entry.get("entry_date"))
            for entry in items
            if entry.get("entry_date")
        }
    )
    return {
        "entries": len(items),
        "days": len(dates),
        "last_date": dates[-1] if dates else None,
    }


def mood_statistics(entries: Iterable[Mapping[str, object]]) -> dict[str, float | int]:
    """Compact headline statistics for dashboard cards."""
    items = list(entries)
    moods = [float(entry["score"]) for entry in items if entry.get("score") is not None]
    stresses = [
        float(entry["stress_level"])
        for entry in items
        if entry.get("stress_level") is not None
    ]
    sleeps = [
        float(entry["sleep_hours"])
        for entry in items
        if entry.get("sleep_hours") is not None
    ]
    return {
        "count": len(items),
        "average_mood": round(sum(moods) / len(moods), 2) if moods else 0.0,
        "average_stress": round(sum(stresses) / len(stresses), 2) if stresses else 0.0,
        "average_sleep": round(sum(sleeps) / len(sleeps), 2) if sleeps else 0.0,
    }


def weekly_summary_facts(
    entries: Iterable[Mapping[str, object]], start: str, end: str
) -> dict[str, object]:
    """Build factual, aggregate-only input for an optional local AI summary."""
    parsed_start = date.fromisoformat(validate_entry_date(start))
    parsed_end = date.fromisoformat(validate_entry_date(end))
    if parsed_start > parsed_end:
        raise ValueError("Start date must be on or before end date")
    items = _entries_between(list(entries), parsed_start, parsed_end)
    frame = checkin_frame(items)
    mood_values = frame["mood"].dropna()
    stress_values = frame["stress"].dropna()
    sleep_values = frame["sleep_hours"].dropna()
    return {
        "date_range": {"start": start, "end": end},
        "checkins": len(items),
        "daily_mood_averages": [
            {"date": str(row["entry_date"]), "mood_average": round(float(row["mood"]), 2)}
            for _, row in daily_summary(items).iterrows()
        ],
        "average_mood": round(float(mood_values.mean()), 2) if not mood_values.empty else None,
        "stress_observations": int(stress_values.count()),
        "average_stress": round(float(stress_values.mean()), 2) if not stress_values.empty else None,
        "sleep_observations": int(sleep_values.count()),
        "average_sleep_hours": round(float(sleep_values.mean()), 2) if not sleep_values.empty else None,
        "emotion_counts": emotion_distribution(items),
    }
