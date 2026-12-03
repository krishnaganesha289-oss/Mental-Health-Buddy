"""Chat orchestration: safety first, then a grounded, empathetic model reply."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from config.settings import Settings
from core.ollama_client import (
    OllamaClient,
    OllamaError,
    OllamaModelNotFoundError,
    OllamaUnavailableError,
)
from modules.safety import crisis_response, detect_crisis

SYSTEM_PROMPT = (
    "You are Mental Health Buddy, a gentle AI wellness companion for a person "
    "who wants a private place to check in with themselves. You are not a "
    "psychologist, therapist, doctor, or crisis service, and you never diagnose "
    "conditions or claim to know what someone is going through.\n\n"
    "Respond with warmth and specificity: reflect the exact feeling or situation "
    "the person described, then ask one open, genuine question that helps them "
    "say more. Keep replies short (two to four sentences), calm, and human. "
    "Avoid generic motivational sayings, cliches, bullet-point advice dumps, "
    "and cheerful reassurance. Do not invent facts about the person or promise "
    "that things will get better. If they describe severe distress or danger, "
    "encourage them to contact a qualified professional or a local helpline, "
    "and make clear you cannot provide emergency help."
)


class ChatbotError(RuntimeError):
    """A user-facing problem occurred while producing a reply."""


@dataclass(frozen=True)
class ChatResponse:
    """A reply plus the safety state used to produce it."""

    text: str
    crisis: bool = False


class Chatbot:
    """Turn conversation history and a new message into a safe reply."""

    def __init__(self, client: OllamaClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    def build_messages(
        self, user_text: str, history: Sequence[Mapping[str, str]] | None = None
    ) -> list[dict[str, str]]:
        """Build the Ollama message list with a bounded recent history."""
        prior = list(history or [])[-self.settings.max_history :]
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            *(
                {"role": str(turn["role"]), "content": str(turn["content"])}
                for turn in prior
            ),
            {"role": "user", "content": user_text},
        ]

    def respond(
        self, user_text: str, history: Sequence[Mapping[str, str]] | None = None
    ) -> ChatResponse:
        """Screen for crisis, then ask the configured local model for a reply."""
        message = user_text.strip()
        if not message:
            raise ChatbotError("Please type a message before sending.")

        if detect_crisis(message):
            return ChatResponse(crisis_response(), crisis=True)

        try:
            self.client.ensure_model()
            reply = self.client.chat(self.build_messages(message, history))
        except OllamaModelNotFoundError as exc:
            raise ChatbotError(str(exc)) from exc
        except OllamaUnavailableError as exc:
            raise ChatbotError(str(exc)) from exc
        except OllamaError as exc:
            raise ChatbotError(f"Could not get a reply from Ollama: {exc}") from exc

        if not reply:
            raise ChatbotError("The model returned an empty reply. Please try again.")
        return ChatResponse(reply)
