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
    assert len(messages) == 5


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
