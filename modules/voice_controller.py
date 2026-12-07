"""One complete voice turn: emotion, safety, AI reply, persistence, speech.

This module has no Streamlit dependency. It is the shared lifecycle used by the
Voice Companion and Walk & Talk pages, and it never bypasses the existing
chatbot's safety screening, personalisation, or Ollama integration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

from core.chatbot import (
    VOICE_STYLES,
    ChatResponse,
    ChatbotError,
)
from modules.emotion_detector import EmotionResult, detect_emotion
from modules.safety import SafetyAssessment, assess_safety
from modules.speech_to_text import TranscriptionResult, transcribe_audio
from modules.text_to_speech import synthesize_speech
from modules.voice_input import AudioPayload

TTS = Callable[..., Any]

_EMOTION_WORDS: dict[str, tuple[str, ...]] = {
    "happiness": (
        "happy", "happiness", "joy", "joyful", "grateful", "gratitude",
        "excited", "proud", "hopeful", "wonderful", "content", "peaceful",
        "calm", "love", "good", "great",
    ),
    "sadness": (
        "sad", "unhappy", "down", "low", "miserable", "heartbroken", "crying",
        "tearful", "grief", "grieving", "hopeless", "empty", "numb",
        "worthless", "lost",
    ),
    "anxiety": (
        "anxious", "anxiety", "worried", "worry", "nervous", "panic",
        "panicking", "uneasy", "racing thoughts", "overthinking", "on edge",
        "dread", "restless",
    ),
    "stress": (
        "stressed", "stress", "overwhelmed", "overwhelming", "pressure",
        "burnout", "burnt out", "too much", "workload", "deadline",
        "exhausted", "drained", "can't cope", "cannot cope",
    ),
    "anger": (
        "angry", "anger", "furious", "rage", "mad", "resentful", "hate",
    ),
    "frustration": (
        "frustrated", "frustration", "frustrating", "stuck", "annoyed",
        "irritated", "fed up", "nothing works", "blocked",
    ),
    "loneliness": (
        "lonely", "loneliness", "alone", "isolated", "no one", "nobody",
        "disconnected", "left out", "abandoned",
    ),
    "fear": (
        "afraid", "scared", "terrified", "frightened", "fearful", "unsafe",
        "threatened", "panicked",
    ),
    "neutrality": (
        "neutral", "okay", "fine", "alright", "normal", "nothing much",
        "same as usual", "average", "so-so",
    ),
}

_FIRST_PERSON_FEELING = re.compile(
    r"\b(?:i\s*(?:feel|felt|am|'m)|feeling)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class VoiceReply:
    text: str
    crisis: bool = False
    emotion: EmotionResult | None = None
    emotion_source: str | None = None
    support_message: str | None = None
    safety_level: str | None = None


@dataclass(frozen=True)
class VoiceTurn:
    user_text: str
    reply: VoiceReply
    audio: bytes | None = None
    audio_mime: str | None = None
    tts_error: str | None = None
    conversation_id: str | None = None
    saved: bool = False


def _matches_any(window: str, label: str) -> bool:
    for word in _EMOTION_WORDS.get(label, ()):
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", window, re.IGNORECASE):
            return True
    return False


def classify_emotion_presentation(
    text: str, emotion: EmotionResult | None
) -> str | None:
    """Describe how an emotion estimate is presented: explicit, inferred, or uncertain."""
    if emotion is None:
        return None

    primary = (emotion.primary or "").strip().lower()
    scores = {
        str(key).lower(): float(value)
        for key, value in (emotion.scores or {}).items()
        if isinstance(value, (int, float))
    }
    ranked = sorted(scores.values(), reverse=True)
    top = ranked[0] if ranked else 0.0
    margin = top - ranked[1] if len(ranked) > 1 else top

    if primary in {"neutrality", "mixed"} or emotion.mixed:
        return "uncertain"
    if emotion.confidence is not None and emotion.confidence < 0.45:
        return "uncertain"
    if emotion.confidence is None and (top < 0.50 or margin < 0.15):
        return "uncertain"

    if isinstance(text, str):
        marker = _FIRST_PERSON_FEELING.search(text)
        if marker:
            window = text[marker.start() : marker.start() + 40]
            if _matches_any(window, primary):
                return "explicit"
    return "inferred"


class VoiceController:
    """Run a voice turn through the existing companion and optional persistence."""

    def __init__(
        self,
        db: Any,
        chatbot: Any,
        *,
        tts: TTS | None = None,
        speech_options: Mapping[str, Any] | None = None,
    ) -> None:
        self.db = db
        self.chatbot = chatbot
        self._tts: TTS = tts or synthesize_speech
        self._speech_options = dict(speech_options or {})

    def transcribe(
        self,
        payload: AudioPayload,
        *,
        model_name: str,
        language: str = "en",
    ) -> TranscriptionResult:
        return transcribe_audio(
            payload.audio_bytes,
            model_name=model_name,
            language=language,
            suffix=payload.suffix,
        )

    def respond(
        self,
        text: str,
        *,
        history: Sequence[Mapping[str, str]] | None = None,
        context: str | None = None,
        style: str = "empathetic",
        save: bool = False,
        conversation_id: str | None = None,
        mode: str = "companion",
    ) -> VoiceTurn:
        message = text.strip() if isinstance(text, str) else ""
        if not message:
            raise ValueError("Please say something before sending.")
        if style not in VOICE_STYLES:
            raise ValueError(f"Unknown voice style: {style}")
        if mode not in {"companion", "walk_talk"}:
            raise ValueError(f"Unknown voice mode: {mode}")

        assessment = assess_safety(message)
        if assessment.is_crisis:
            emotion = None
            emotion_source = None
            response = self.chatbot.respond(
                message,
                history,
                context=context,
                emotion=None,
                style=None,
            )
        else:
            try:
                emotion = detect_emotion(message)
            except Exception:
                emotion = None
            emotion_source = classify_emotion_presentation(message, emotion)
            response = self.chatbot.respond(
                message,
                history,
                context=context,
                emotion=emotion,
                style=style,
            )

        if not isinstance(response, ChatResponse):
            raise ChatbotError("The companion returned an invalid reply.")
        reply_text = (response.text or "").strip()
        if not reply_text:
            raise ChatbotError("The companion returned an empty reply.")
        reply = VoiceReply(
            text=reply_text,
            crisis=bool(response.crisis),
            emotion=emotion,
            emotion_source=emotion_source if not response.crisis else None,
            support_message=response.support_message,
            safety_level=(
                response.safety.level if response.safety is not None else None
            ),
        )

        saved = False
        if save:
            conversation_id = self._persist(
                conversation_id,
                mode=mode,
                style=style,
                user_text=message,
                reply=reply,
                assessment=assessment,
            )
            saved = True

        audio, mime, tts_error = self.speak(reply.text, **self._speech_options)
        return VoiceTurn(
            user_text=message,
            reply=reply,
            audio=audio,
            audio_mime=mime,
            tts_error=tts_error,
            conversation_id=conversation_id,
            saved=saved,
        )

    def _persist(
        self,
        conversation_id: str | None,
        *,
        mode: str,
        style: str,
        user_text: str,
        reply: VoiceReply,
        assessment: SafetyAssessment,
    ) -> str:
        cid = conversation_id
        if not cid:
            cid = self.db.create_voice_conversation(
                mode, style, title=user_text[:80]
            )
        else:
            self.db.update_voice_conversation_style(cid, style)
        safety_level = reply.safety_level or assessment.level
        emotion = reply.emotion
        self.db.add_voice_message(
            cid,
            "user",
            user_text,
            emotion_primary=emotion.primary if emotion else None,
            emotion_confidence=emotion.confidence if emotion else None,
            emotion_source=reply.emotion_source,
            crisis=reply.crisis,
            safety_level=safety_level,
        )
        self.db.add_voice_message(
            cid,
            "assistant",
            reply.text,
            crisis=reply.crisis,
            safety_level=safety_level,
            support_message=reply.support_message,
        )
        return cid

    def speak(
        self,
        text: str,
        *,
        speed: float = 1.0,
        engine: str = "auto",
        voice_id: str | None = None,
        piper_dir: Any = None,
    ) -> tuple[bytes | None, str | None, str | None]:
        options: dict[str, Any] = {"speed": speed, "engine": engine}
        if voice_id is not None:
            options["voice_id"] = voice_id
        if piper_dir is not None:
            options["piper_dir"] = piper_dir
        try:
            result = self._tts(text, **options)
        except Exception as exc:
            return None, None, str(exc)
        if isinstance(result, (bytes, bytearray)):
            return bytes(result), "audio/wav", None
        audio = getattr(result, "audio_bytes", None)
        mime = getattr(result, "mime_type", None)
        if not audio:
            return None, None, "Speech synthesis returned no audio."
        return bytes(audio), str(mime or "audio/wav"), None

    def finalize(self, conversation_id: str | None) -> bool:
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            return False
        return bool(self.db.finalize_voice_conversation(conversation_id))
