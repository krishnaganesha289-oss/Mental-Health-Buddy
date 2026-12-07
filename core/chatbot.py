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
from modules.emotion_detector import EmotionResult, detect_emotion
from modules.safety import (
    SafetyAssessment,
    assess_safety,
    crisis_response,
    safety_response,
)

SYSTEM_PROMPT = (
    "You are Mental Health Buddy, a gentle AI wellness companion for a person "
    "who wants a private place to check in with themselves. You are not a "
    "psychologist, therapist, doctor, or crisis service, and you never diagnose "
    "conditions or claim to know what someone is going through.\n\n"
    "Respond with warmth and specificity: reflect the exact feeling or situation "
    "the person described, then ask one open, genuine question that helps them "
    "say more. Keep replies short (two to four sentences), calm, and human. "
    "Avoid generic motivational sayings, cliches, bullet-point advice dumps, "
    "and cheerful reassurance. Do not force positivity or imply that distress "
    "should be quickly fixed. Do not invent facts about the person or promise "
    "that things will get better. If they describe severe distress or danger, "
    "encourage them to contact a qualified professional or a local helpline, "
    "and make clear you cannot provide emergency help.\n\n"
    "You may receive user-confirmed preferences (name, interests, goals, style), "
    "a text-only feeling estimate, recent mood check-in summaries, and "
    "user-approved memories. Treat these as uncertain or user-reported signals, "
    "never as facts or a diagnosis. Use preferences only when relevant (for example, "
    "suggest a calming activity that fits their interests) and never repeat them "
    "mechanically. Never invent preferences or sensitive personal attributes. "
    "Respect the user's preferred communication style and language when provided."
)


VOICE_STYLES: dict[str, dict[str, str]] = {
    "empathetic": {
        "label": "Empathetic Listener",
        "prompt": (
            "Voice style: Empathetic Listener. Be patient, warm, and "
            "validating. Reflect the feeling in their words, then ask at most "
            "one gentle question. Keep replies two to four sentences. Never "
            "diagnose, never pretend to have human feelings or experiences, "
            "and never use generic motivational lines. Safety, privacy, and "
            "honesty rules always win over this style."
        ),
    },
    "guide": {
        "label": "Gentle Guide",
        "prompt": (
            "Voice style: Gentle Guide. Be calm, structured, and practical. "
            "Offer one small, optional next step and ask at most one question. "
            "Keep replies two to four sentences. Never diagnose, never "
            "lecture, and never use generic motivational lines. Safety, "
            "privacy, and honesty rules always win over this style."
        ),
    },
    "coach": {
        "label": "Stoic Coach",
        "prompt": (
            "Voice style: Stoic Coach. Be direct, realistic, and constructive "
            "without harshness. Name what is within their control and suggest "
            "one concrete next step. Keep replies two to four sentences. Never "
            "diagnose, never dismiss distress, and never use generic "
            "motivational lines. Safety, privacy, and honesty rules always win "
            "over this style."
        ),
    },
}


class ChatbotError(RuntimeError):
    """A user-facing problem occurred while producing a reply."""


@dataclass(frozen=True)
class ChatResponse:
    """A reply plus the safety and emotion state used to produce it."""

    text: str
    crisis: bool = False
    safety: SafetyAssessment | None = None
    emotion: EmotionResult | None = None
    support_message: str | None = None


class Chatbot:
    """Turn conversation history and a new message into a safe reply."""

    def __init__(self, client: OllamaClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    def build_messages(
        self,
        user_text: str,
        history: Sequence[Mapping[str, str]] | None = None,
        *,
        context: str | None = None,
        safety_note: str | None = None,
        style: str | None = None,
        emotion_note: str | None = None,
    ) -> list[dict[str, str]]:
        """Build the Ollama message list with bounded history and context."""
        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        if style is not None:
            selected = VOICE_STYLES.get(style)
            if selected is None:
                raise ValueError(f"Unknown voice style: {style}")
            messages.append({"role": "system", "content": selected["prompt"]})
        approved = (context or "").strip()
        if approved:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "User-approved personalisation context. Use it only to "
                        "inform continuity and tone; do not recite it, overstate "
                        "it, or treat it as a diagnosis. It may contain confirmed "
                        "profile preferences, aggregate mood signals, and (only if "
                        "the user consented) saved memories - never private journal "
                        "text. These are self-reported signals, not clinical data.\n\n"
                        + approved
                    ),
                }
            )
        note = (emotion_note or "").strip()
        if note:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "Text-based emotion estimate (uncertain, not a "
                        f"diagnosis): {note}. Use it only to inform tone; do "
                        "not name it as a fact."
                    ),
                }
            )
        if safety_note:
            messages.append({"role": "system", "content": safety_note})
        prior = list(history or [])[-self.settings.max_history :]
        messages.extend(
            {"role": str(turn["role"]), "content": str(turn["content"])}
            for turn in prior
        )
        messages.append({"role": "user", "content": user_text})
        return messages

    def respond(
        self,
        user_text: str,
        history: Sequence[Mapping[str, str]] | None = None,
        *,
        context: str | None = None,
        emotion: EmotionResult | None = None,
        style: str | None = None,
    ) -> ChatResponse:
        """Screen for crisis, then ask the configured local model for a reply."""
        message = user_text.strip()
        if not message:
            raise ChatbotError("Please type a message before sending.")

        assessment = assess_safety(message)
        if assessment.is_crisis:
            return ChatResponse(
                crisis_response(),
                crisis=True,
                safety=assessment,
                support_message=crisis_response(),
            )

        if style is not None and style not in VOICE_STYLES:
            raise ValueError(f"Unknown voice style: {style}")

        if emotion is None:
            try:
                emotion = detect_emotion(
                    message,
                    backend=self.settings.emotion_backend,
                    model_name=self.settings.emotion_model,
                )
            except Exception:
                emotion = None

        try:
            self.client.ensure_model()
            reply = self.client.chat(
                self.build_messages(
                    message,
                    history,
                    context=context,
                    safety_note=assessment.safety_note or None,
                    style=style,
                    emotion_note=(
                        emotion.primary if style is not None and emotion else None
                    ),
                )
            )
        except OllamaModelNotFoundError as exc:
            raise ChatbotError(str(exc)) from exc
        except OllamaUnavailableError as exc:
            raise ChatbotError(str(exc)) from exc
        except OllamaError as exc:
            raise ChatbotError(f"Could not get a reply from Ollama: {exc}") from exc

        if not reply or not reply.strip():
            raise ChatbotError("The model returned an empty reply. Please try again.")
        return ChatResponse(
            reply.strip(),
            safety=assessment,
            emotion=emotion,
            support_message=safety_response(assessment),
        )
