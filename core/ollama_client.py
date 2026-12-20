"""Thin, testable wrapper around the local Ollama Python client."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import httpx
import ollama

from config.settings import Settings


class OllamaError(RuntimeError):
    """Base class for Ollama failures."""


class OllamaUnavailableError(OllamaError):
    """The local Ollama server could not be reached."""


class OllamaModelNotFoundError(OllamaError):
    """The configured model is not installed locally."""


class OllamaRequestError(OllamaError):
    """Ollama responded, but the request failed."""


class OllamaClient:
    """Connect to a local Ollama instance using the configured model."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = ollama.Client(
            host=settings.ollama_host,
            timeout=settings.request_timeout,
        )

    def list_model_names(self) -> list[str]:
        """Return installed model names, or raise a friendly connection error."""
        try:
            response = self._client.list()
        except (
            ConnectionError,
            TimeoutError,
            httpx.ConnectError,
            httpx.TimeoutException,
            ollama.ResponseError,
        ) as exc:
            raise OllamaUnavailableError(
                f"Could not reach Ollama at {self.settings.ollama_host}. "
                "Start Ollama and try again."
            ) from exc
        except Exception as exc:
            raise OllamaUnavailableError(
                f"Unexpected error contacting Ollama: {exc}"
            ) from exc

        names: list[str] = []
        for model in response.models:
            name = getattr(model, "model", None)
            if name is None and isinstance(model, Mapping):
                name = model.get("name") or model.get("model")
            if name:
                names.append(str(name))
        return names

    def is_available(self) -> bool:
        """Return whether the Ollama server answers a model listing request."""
        try:
            self.list_model_names()
        except OllamaUnavailableError:
            return False
        return True

    def ensure_model(self) -> None:
        """Fail early and clearly when the configured model is missing."""
        if self.settings.ollama_model not in self.list_model_names():
            raise OllamaModelNotFoundError(
                f"Model '{self.settings.ollama_model}' is not installed in Ollama. "
                f"Run: ollama pull {self.settings.ollama_model}"
            )

    def chat(self, messages: Sequence[Mapping[str, str]]) -> str:
        """Send a chat conversation and return the assistant's reply text."""
        try:
            response = self._client.chat(
                model=self.settings.ollama_model,
                messages=list(messages),
            )
        except (
            ConnectionError,
            TimeoutError,
            httpx.ConnectError,
            httpx.TimeoutException,
            ollama.ResponseError,
        ) as exc:
            raise OllamaUnavailableError(
                f"Could not reach Ollama at {self.settings.ollama_host}. "
                "Start Ollama and try again."
            ) from exc
        except Exception as exc:
            raise OllamaRequestError(f"Ollama request failed: {exc}") from exc
        return str(response.message.content).strip()
