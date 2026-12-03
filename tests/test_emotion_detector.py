from __future__ import annotations

import pytest

from modules.emotion_detector import (
    ALL_EMOTIONS,
    DISCLAIMER,
    EMOTION_LABELS,
    EmotionResult,
    detect_emotion,
    emotion_backend_status,
)


def test_taxonomy_covers_requested_emotions() -> None:
    assert {
        "happiness",
        "sadness",
        "anxiety",
        "stress",
        "anger",
        "frustration",
        "loneliness",
        "fear",
        "neutrality",
    } <= set(EMOTION_LABELS)
    assert "mixed" in ALL_EMOTIONS


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I feel so happy and grateful today", "happiness"),
        ("I have been feeling really sad and tearful", "sadness"),
        ("I am anxious and my thoughts keep racing", "anxiety"),
        ("I am completely overwhelmed by work stress", "stress"),
        ("I am furious about what happened", "anger"),
        ("I feel stuck and nothing is working", "frustration"),
        ("I feel so lonely and isolated", "loneliness"),
        ("I am scared and feel unsafe", "fear"),
    ],
)
def test_lexicon_identifies_core_emotions(text: str, expected: str) -> None:
    result = detect_emotion(text, backend="lexicon")

    assert result.backend == "lexicon"
    assert result.primary == expected
    assert result.scores[expected] > 0
    assert result.confidence is None
    assert result.disclaimer == DISCLAIMER


def test_empty_or_flat_text_is_neutral() -> None:
    for text in ("", "   ", "I had a normal day, nothing much happened"):
        result = detect_emotion(text, backend="lexicon")
        assert result.primary == "neutrality"
        assert result.scores["neutrality"] >= 0.5
        assert result.confidence is None


def test_negation_prevents_false_positive_happiness() -> None:
    result = detect_emotion("I am not happy at all", backend="lexicon")
    assert result.primary != "happiness"
    assert result.scores.get("happiness", 0) == 0


def test_multiple_strong_signals_can_be_mixed() -> None:
    result = detect_emotion(
        "I am lonely and stressed and I feel stuck", backend="lexicon"
    )
    assert result.mixed is True
    assert result.primary == "mixed"
    assert result.scores["loneliness"] > 0
    assert result.scores["stress"] > 0


def test_lexicon_scores_are_normalised() -> None:
    result = detect_emotion("I am sad, anxious and lonely", backend="lexicon")
    assert 0.99 <= sum(result.scores.values()) <= 1.01
    assert all(0 <= value <= 1 for value in result.scores.values())


def test_transformer_pipeline_mapping_is_transparent() -> None:
    def fake_pipeline(text: str) -> list[dict[str, float | str]]:
        assert text == "I feel wonderful"
        return [
            {"label": "joy", "score": 0.7},
            {"label": "sadness", "score": 0.1},
            {"label": "fear", "score": 0.1},
            {"label": "neutral", "score": 0.1},
        ]

    result = detect_emotion(
        "I feel wonderful", backend="transformer", pipeline=fake_pipeline
    )

    assert result.backend == "transformer"
    assert result.primary == "happiness"
    assert result.confidence == pytest.approx(0.7, abs=0.05)
    assert set(result.scores) <= set(EMOTION_LABELS)


def test_transformer_neutral_mapping() -> None:
    def fake_pipeline(text: str) -> list[dict[str, float | str]]:
        return [{"label": "neutral", "score": 0.93}]

    result = detect_emotion("okay", backend="transformer", pipeline=fake_pipeline)
    assert result.primary == "neutrality"
    assert result.confidence == pytest.approx(0.93, abs=0.01)


def test_transformer_failure_falls_back_to_lexicon() -> None:
    def broken_pipeline(text: str) -> list[dict[str, float | str]]:
        raise RuntimeError("model unavailable")

    result = detect_emotion(
        "I am very anxious", backend="transformer", pipeline=broken_pipeline
    )
    assert result.backend == "lexicon"
    assert result.primary == "anxiety"
    assert result.confidence is None


def test_result_can_be_serialised_for_session_state() -> None:
    result = detect_emotion("I am a little sad", backend="lexicon")
    payload = result.as_dict()
    assert payload["primary"] == result.primary
    assert payload["disclaimer"] == DISCLAIMER
    assert isinstance(payload["scores"], dict)


def test_backend_status_is_informative() -> None:
    status = emotion_backend_status()
    assert status["model"]
    assert status["active_backend"] in {"lexicon", "transformer"}
    assert isinstance(status["transformers_available"], bool)
