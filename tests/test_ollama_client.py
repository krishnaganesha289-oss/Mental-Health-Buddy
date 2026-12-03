from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from config.settings import Settings
from core.ollama_client import (
    OllamaClient,
    OllamaModelNotFoundError,
    OllamaRequestError,
    OllamaUnavailableError,
)


class FakeModelList:
    def __init__(self, names: list[str]) -> None:
        self.models = [SimpleNamespace(model=name) for name in names]


class FakeChatResponse:
    def __init__(self, content: str) -> None:
        self.message = SimpleNamespace(content=content)


class FakeOllama:
    def __init__(self, names: list[str] | None = None, reply: str = "hello") -> None:
        self.names = names if names is not None else ["llama3.2:3b"]
        self.reply = reply
        self.chat_calls: list[dict] = []
        self.list_error: Exception | None = None
        self.chat_error: Exception | None = None

    def list(self) -> FakeModelList:
        if self.list_error:
            raise self.list_error
        return FakeModelList(self.names)

    def chat(self, **kwargs: object) -> FakeChatResponse:
        self.chat_calls.append(kwargs)
        if self.chat_error:
            raise self.chat_error
        return FakeChatResponse(self.reply)


def make_client(fake: FakeOllama) -> OllamaClient:
    client = object.__new__(OllamaClient)
    client.settings = Settings()
    client._client = fake
    return client


def test_lists_models_and_detects_missing_model() -> None:
    fake = FakeOllama(names=["llama3.2:3b", "qwen2.5:0.5b"])
    client = make_client(fake)

    assert client.list_model_names() == ["llama3.2:3b", "qwen2.5:0.5b"]
    assert client.is_available() is True
    client.ensure_model()

    missing = make_client(FakeOllama(names=["other:latest"]))
    with pytest.raises(OllamaModelNotFoundError, match="ollama pull"):
        missing.ensure_model()


def test_chat_strips_reply_and_passes_model() -> None:
    fake = FakeOllama(reply="  I hear you.  ")
    client = make_client(fake)

    assert client.chat([{"role": "user", "content": "hi"}]) == "I hear you."
    assert fake.chat_calls[0]["model"] == "llama3.2:3b"


def test_connection_errors_are_mapped_to_friendly_errors() -> None:
    fake = FakeOllama()
    fake.list_error = httpx.ConnectError("refused")
    fake.chat_error = httpx.TimeoutException("timeout")
    client = make_client(fake)

    assert client.is_available() is False
    with pytest.raises(OllamaUnavailableError, match="Could not reach Ollama"):
        client.list_model_names()
    with pytest.raises(OllamaUnavailableError):
        client.chat([{"role": "user", "content": "hi"}])


def test_unexpected_chat_errors_are_wrapped() -> None:
    fake = FakeOllama()
    fake.chat_error = RuntimeError("odd failure")
    with pytest.raises(OllamaRequestError, match="Ollama request failed"):
        make_client(fake).chat([{"role": "user", "content": "hi"}])
