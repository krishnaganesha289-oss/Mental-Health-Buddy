from __future__ import annotations

from pathlib import Path

import pytest

from core.ollama_client import OllamaUnavailableError
from database.db import Database
from modules.thought_reframer import (
    THOUGHT_REFRAMER_SYSTEM_PROMPT,
    generate_alternative_perspective,
)


class FakeClient:
    def __init__(self, response: str = "This was difficult, and the outcome is uncertain.") -> None:
        self.response = response
        self.messages = None

    def chat(self, messages):
        self.messages = messages
        return self.response


def test_exercise_create_edit_retrieve_delete_and_validation(tmp_path: Path) -> None:
    db = Database(tmp_path / "thoughts.db")
    db.initialize()
    exercise_id = db.add_thought_reframing(
        "A meeting ended",
        "Everyone thinks I did badly",
        "anxiety",
        8,
        "I stumbled over one answer",
        "No one said that, and the meeting continued",
        ["catastrophizing", "overgeneralisation"],
        "One moment felt awkward; I do not know what everyone thought.",
        "somewhat",
        "I can ask for feedback if needed.",
    )

    exercise = db.get_thought_reframing(exercise_id)
    assert exercise is not None
    assert exercise["situation"] == "A meeting ended"
    assert exercise["emotion_intensity"] == 8
    assert exercise["thinking_patterns"] == ["catastrophizing", "overgeneralisation"]
    assert exercise["reflection_useful"] == "somewhat"
    assert db.get_thought_reframing_exercises()[0]["id"] == exercise_id

    assert db.update_thought_reframing(
        exercise_id,
        "A difficult conversation",
        "I handled every part badly",
        "sadness",
        5,
        "I forgot one point",
        "I listened and clarified",
        ["all-or-nothing thinking"],
        "One part was hard; other parts went as intended.",
        "yes",
        "I will pause before deciding what it meant.",
    )
    updated = db.get_thought_reframing(exercise_id)
    assert updated is not None
    assert updated["automatic_thought"] == "I handled every part badly"
    assert updated["reflection_useful"] == "yes"
    assert db.delete_thought_reframing(exercise_id)
    assert db.get_thought_reframing(exercise_id) is None
    assert not db.delete_thought_reframing(exercise_id)

    with pytest.raises(ValueError, match="intensity"):
        db.add_thought_reframing(
            "Situation",
            "Thought",
            "anxiety",
            11,
            "",
            "",
            [],
            "Alternative",
        )


def test_each_database_instance_isolated(tmp_path: Path) -> None:
    first = Database(tmp_path / "first.db")
    second = Database(tmp_path / "second.db")
    first.initialize()
    second.initialize()
    first.add_thought_reframing(
        "Private situation",
        "Private thought",
        "sadness",
        4,
        "",
        "",
        [],
        "A balanced thought.",
    )
    assert len(first.get_thought_reframing_exercises()) == 1
    assert second.get_thought_reframing_exercises() == []


def test_prompt_is_balanced_and_empty_model_reply_is_reported() -> None:
    client = FakeClient()
    result = generate_alternative_perspective(
        client,
        {
            "situation": "A difficult conversation",
            "automatic_thought": "I ruined everything",
            "emotion": "anxiety",
            "emotion_intensity": 8,
            "evidence_for": "I raised my voice",
            "evidence_against": "We agreed to speak tomorrow",
        },
    )
    assert result == client.response
    assert client.messages[0]["content"] == THOUGHT_REFRAMER_SYSTEM_PROMPT
    assert "Do not force" in client.messages[0]["content"]
    assert "I raised my voice" in client.messages[1]["content"]

    with pytest.raises(ValueError, match="empty perspective"):
        generate_alternative_perspective(FakeClient("  "), {})


def test_ollama_unavailable_is_not_silently_replaced() -> None:
    class UnavailableClient:
        def chat(self, messages):
            raise OllamaUnavailableError("Ollama is stopped")

    with pytest.raises(OllamaUnavailableError, match="stopped"):
        generate_alternative_perspective(UnavailableClient(), {})
