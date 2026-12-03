from __future__ import annotations

import pytest

from modules.wellness import (
    ACTIVITIES,
    CATEGORIES,
    WELLNESS_DISCLAIMER,
    activities_for_emotion,
    get_activity,
)


def test_activity_catalogue_is_complete_and_well_formed() -> None:
    assert len(ACTIVITIES) >= 8
    assert len({activity.id for activity in ACTIVITIES}) == len(ACTIVITIES)
    assert set(CATEGORIES) <= {activity.category for activity in ACTIVITIES}
    for activity in ACTIVITIES:
        assert activity.title
        assert activity.purpose.endswith(".")
        assert len(activity.steps) >= 3
        assert activity.duration_minutes > 0
        assert activity.caution


def test_catalogue_covers_requested_activity_types() -> None:
    categories = {activity.category for activity in ACTIVITIES}
    assert {
        "Breathing",
        "Grounding",
        "Journaling",
        "Gratitude",
        "Reframing",
        "Mindfulness",
        "Stress management",
    } <= categories


def test_anxiety_gets_calming_activities() -> None:
    activities = activities_for_emotion("anxiety")
    assert activities
    assert all(
        activity.category in {"Breathing", "Grounding", "Mindfulness"}
        for activity in activities
    )


def test_sadness_gets_reflective_activities() -> None:
    activities = activities_for_emotion("sadness")
    assert activities
    assert all(
        activity.category in {"Gratitude", "Journaling", "Grounding"}
        for activity in activities
    )


def test_unknown_emotion_returns_a_safe_default() -> None:
    activities = activities_for_emotion("something-new")
    assert activities
    assert len(activities) <= 4


def test_get_activity_and_disclaimer() -> None:
    activity = get_activity(ACTIVITIES[0].id)
    assert activity is ACTIVITIES[0]
    assert get_activity("missing") is None
    assert "not a treatment" in WELLNESS_DISCLAIMER
    assert "cure" not in WELLNESS_DISCLAIMER.lower()


def test_activity_suggestions_do_not_claim_cures() -> None:
    text = " ".join(
        f"{activity.purpose} {' '.join(activity.steps)}" for activity in ACTIVITIES
    ).lower()
    assert "cure" not in text
    assert "diagnose" not in text
