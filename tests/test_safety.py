from __future__ import annotations

import pytest

from modules.safety import crisis_response, detect_crisis


@pytest.mark.parametrize(
    "text",
    [
        "I've been thinking about suicide.",
        "I want to kill myself.",
        "I don't want to live anymore.",
        "I been self-harming again.",
        "I'm planning to end my life tonight.",
        "Nothing matters, I want to hurt myself.",
    ],
)
def test_crisis_language_is_detected(text: str) -> None:
    assert detect_crisis(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "I had a difficult day at work.",
        "I feel anxious about my exam.",
        "I'm tired but hopeful.",
        "My thoughts keep racing at night.",
        "",
    ],
)
def test_ordinary_distress_is_not_blocked(text: str) -> None:
    assert detect_crisis(text) is False


def test_fixed_crisis_response_points_to_human_help() -> None:
    response = crisis_response()
    assert "988" in response
    assert "not an emergency service" in response
    assert "findahelpline.com" in response
