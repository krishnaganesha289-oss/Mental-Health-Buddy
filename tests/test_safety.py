from __future__ import annotations

import pytest

from modules.safety import (
    CONCERN_RESPONSE,
    CRISIS_RESPONSE,
    assess_safety,
    concern_response,
    crisis_response,
    detect_crisis,
    safety_response,
)


@pytest.mark.parametrize(
    "text",
    [
        "I've been thinking about suicide.",
        "I want to kill myself.",
        "I don't want to live anymore.",
        "I been self-harming again.",
        "I'm planning to end my life tonight.",
        "Nothing matters, I want to hurt myself.",
        "I have a plan to overdose tonight.",
        "Everyone would be better off dead.",
    ],
)
def test_crisis_language_is_detected(text: str) -> None:
    assert detect_crisis(text) is True
    assessment = assess_safety(text)
    assert assessment.level == "crisis"
    assert assessment.is_crisis is True


@pytest.mark.parametrize(
    "text",
    [
        "I had a difficult day at work.",
        "I feel anxious about my exam.",
        "I'm tired but hopeful.",
        "My thoughts keep racing at night.",
        "I'm dying to see you.",
        "I killed it at work today.",
        "My phone is killing me.",
        "I feel sad and a bit lonely.",
        "",
    ],
)
def test_ordinary_distress_is_not_blocked(text: str) -> None:
    assert detect_crisis(text) is False
    assert assess_safety(text).level in {"none", "concern"}


def test_abuse_and_threats_raise_a_concern_without_claiming_crisis() -> None:
    assessment = assess_safety("My partner hits me and I am afraid to go home.")
    assert assessment.level == "concern"
    assert "abuse" in assessment.categories
    assert assessment.is_crisis is False


def test_indirect_distress_raises_a_concern() -> None:
    assessment = assess_safety("I feel like everyone would be better off without me.")
    assert assessment.level == "concern"
    assert "indirect_distress" in assessment.categories


def test_severe_distress_raises_a_concern() -> None:
    assessment = assess_safety("I am falling apart and I can't stop crying.")
    assert assessment.level == "concern"
    assert "severe_distress" in assessment.categories


def test_immediate_danger_is_crisis() -> None:
    assessment = assess_safety("He threatened to kill me and is outside right now.")
    assert assessment.level == "crisis"
    assert "immediate_danger" in assessment.categories


def test_fixed_crisis_response_points_to_human_help() -> None:
    response = crisis_response()
    assert response == CRISIS_RESPONSE
    assert "988" in response
    assert "not an emergency service" in response
    assert "findahelpline.com" in response
    assert "022 2754 6669" in response
    assert "112" in response


def test_concern_response_is_supportive_and_has_resources() -> None:
    response = concern_response()
    assert response == CONCERN_RESPONSE
    assert "findahelpline.com" in response
    assert "022 2754 6669" in response
    assert "112" in response
    assert "not a diagnosis" not in response.lower()


def test_safety_response_maps_levels() -> None:
    assert safety_response(assess_safety("hello")) is None
    assert safety_response(assess_safety("My partner hits me.")) == CONCERN_RESPONSE
    assert safety_response(assess_safety("I want to kill myself.")) == CRISIS_RESPONSE
