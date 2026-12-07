from __future__ import annotations

import pytest

from config.settings import Settings
from core.chatbot import SYSTEM_PROMPT, Chatbot, ChatbotError
from core.ollama_client import (
    OllamaModelNotFoundError,
    OllamaRequestError,
    OllamaUnavailableError,
)
from modules.safety import CRISIS_RESPONSE


class FakeClient:
    def __init__(
        self,
        reply: str = "That sounds heavy. What part is hardest right now?",
        error: Exception | None = None,
    ) -> None:
        self.reply = reply
        self.error = error
        self.calls: list[list[dict[str, str]]] = []

    def ensure_model(self) -> None:
        if isinstance(self.error, OllamaModelNotFoundError):
            raise self.error

    def chat(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        if self.error and not isinstance(self.error, OllamaModelNotFoundError):
            raise self.error
        return self.reply


def test_crisis_input_never_calls_the_model() -> None:
    client = FakeClient()
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]

    response = bot.respond("I want to kill myself")

    assert response.crisis is True
    assert response.text == CRISIS_RESPONSE
    assert client.calls == []


def test_normal_reply_uses_system_prompt_and_recent_history() -> None:
    client = FakeClient(reply="  I hear that. Tell me more.  ")
    bot = Chatbot(client, Settings(max_history=2))  # type: ignore[arg-type]
    history = [
        {"role": "user", "content": "old"},
        {"role": "assistant", "content": "old reply"},
        {"role": "user", "content": "recent"},
        {"role": "assistant", "content": "recent reply"},
    ]

    response = bot.respond("  today was rough  ", history)

    assert response.crisis is False
    assert response.text == "I hear that. Tell me more."
    messages = client.calls[0]
    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert messages[1]["content"] == "recent"
    assert messages[-1] == {"role": "user", "content": "today was rough"}
    assert len(messages) == 4


@pytest.mark.parametrize(
    "error",
    [
        OllamaUnavailableError("Could not reach Ollama"),
        OllamaModelNotFoundError("Model missing"),
        OllamaRequestError("Ollama request failed"),
    ],
)
def test_ollama_errors_become_user_facing_chatbot_errors(error: Exception) -> None:
    bot = Chatbot(FakeClient(error=error), Settings())  # type: ignore[arg-type]
    with pytest.raises(ChatbotError):
        bot.respond("I feel low")


def test_empty_input_and_empty_reply_are_rejected() -> None:
    bot = Chatbot(FakeClient(), Settings())  # type: ignore[arg-type]
    with pytest.raises(ChatbotError, match="Please type a message"):
        bot.respond("   ")
    empty = Chatbot(FakeClient(reply=""), Settings())  # type: ignore[arg-type]
    with pytest.raises(ChatbotError, match="empty reply"):
        empty.respond("hello")


def test_normal_reply_includes_emotion_estimate_and_disclaimer() -> None:
    client = FakeClient(reply="That sounds painful. What has it been like today?")
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]

    response = bot.respond("I feel very sad and lonely")

    assert response.crisis is False
    assert response.emotion is not None
    assert response.emotion.primary in {"sadness", "loneliness", "mixed"}
    assert response.emotion.confidence is None
    assert response.emotion.backend == "lexicon"
    assert "not a psychological" in response.emotion.disclaimer


def test_concern_keeps_model_reply_and_adds_safety_note() -> None:
    client = FakeClient(reply="I'm glad you told me. Are you safe right now?")
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]

    response = bot.respond("My partner hits me and I am afraid to go home.")

    assert response.crisis is False
    assert response.safety is not None
    assert response.safety.level == "concern"
    assert response.text == "I'm glad you told me. Are you safe right now?"
    assert len(client.calls) == 1
    assert any(
        message["role"] == "system" and "Safety note" in message["content"]
        for message in client.calls[0]
    )


def test_approved_context_is_added_as_a_separate_system_message() -> None:
    client = FakeClient()
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]
    context = "Recent self-reported mood check-ins: average mood 5.0/10."

    bot.respond("hello", context=context)

    messages = client.calls[0]
    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert messages[1]["role"] == "system"
    assert "average mood 5.0/10" in messages[1]["content"]
    assert "not clinical" in messages[1]["content"].lower()


def test_crisis_skips_emotion_and_context_work() -> None:
    client = FakeClient()
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]

    response = bot.respond("I want to kill myself", context="some context")

    assert response.crisis is True
    assert response.emotion is None
    assert response.safety is not None and response.safety.level == "crisis"
    assert client.calls == []


def test_style_adds_a_subordinate_system_message():
    client = FakeClient()
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]
    bot.respond("I feel stuck", style="guide")
    messages = client.calls[0]
    assert messages[0]["content"] == SYSTEM_PROMPT
    assert "Gentle Guide" in messages[1]["content"]
    assert "never" in messages[1]["content"].lower()
    assert messages[-1]["role"] == "user"


def test_emotion_note_only_appears_with_style_and_is_uncertain():
    client = FakeClient()
    bot = Chatbot(client, Settings())  # type: ignore[arg-type]
    bot.respond("I feel very anxious", style="empathetic")
    joined = "\n".join(m["content"] for m in client.calls[0] if m["role"] == "system")
    assert "uncertain" in joined.lower()
    assert "not a diagnosis" in joined.lower()

    client2 = FakeClient()
    Chatbot(client2, Settings()).respond("I feel very anxious")  # type: ignore[arg-type]
    joined2 = "\n".join(m["content"] for m in client2.calls[0] if m["role"] == "system")
    assert "text-based emotion estimate" not in joined2.lower()


def test_style_cannot_change_the_crisis_path():
    client = FakeClient()
    response = Chatbot(client, Settings()).respond("I want to kill myself", style="coach")  # type: ignore[arg-type]
    assert response.crisis is True
    assert client.calls == []


def test_unknown_style_is_rejected():
    with pytest.raises(ValueError):
        Chatbot(FakeClient(), Settings()).respond("hello", style="motivational")  # type: ignore[arg-type]
