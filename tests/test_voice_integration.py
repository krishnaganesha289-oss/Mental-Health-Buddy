"""Real-engine voice checks, gated so normal test runs stay offline and fast.

Run with:

    $env:MHB_RUN_VOICE_INTEGRATION="1"
    .\\.venv\\Scripts\\python.exe -m pytest tests/test_voice_integration.py -v
"""

from __future__ import annotations

import os
import re

import pytest

from config.settings import Settings
from core.chatbot import Chatbot
from modules.safety import CRISIS_RESPONSE
from modules.speech_to_text import faster_whisper_available, transcribe_audio
from modules.text_to_speech import piper_available, piper_voice_ready, synthesize_speech

pytestmark = pytest.mark.skipif(
    os.environ.get("MHB_RUN_VOICE_INTEGRATION") != "1",
    reason="Set MHB_RUN_VOICE_INTEGRATION=1 to run real Piper/Whisper/Ollama checks.",
)

VOICE_NAME = "en_US-lessac-medium"


class _FailingClient:
    """Prove that crisis input never reaches the language model."""

    def ensure_model(self) -> None:  # pragma: no cover - must not be called
        raise AssertionError("Crisis input must not contact Ollama")

    def chat(self, messages):  # pragma: no cover - must not be called
        raise AssertionError("Crisis input must not contact Ollama")


def test_piper_speech_is_transcribed_by_faster_whisper() -> None:
    assert piper_available(), "piper-tts is not installed"
    assert piper_voice_ready(VOICE_NAME), f"{VOICE_NAME} has not been prepared"
    assert faster_whisper_available(), "faster-whisper is not installed"

    result = synthesize_speech(
        "The quiet lake is calm today.",
        engine="piper",
        voice_id=f"piper:{VOICE_NAME}",
    )
    assert result.audio_bytes

    transcription = transcribe_audio(result.audio_bytes, model_name="base.en")
    words = set(re.findall(r"[a-z]+", transcription.text.lower()))
    expected = {"quiet", "lake", "calm", "today"}
    assert len(words & expected) >= 2, (
        f"Expected at least two of {sorted(expected)} in {transcription.text!r}"
    )


def test_real_chatbot_replies_to_a_normal_message() -> None:
    from core.ollama_client import OllamaClient

    settings = Settings()
    bot = Chatbot(OllamaClient(settings), settings)

    response = bot.respond("I had a long day.")

    assert response.crisis is False
    assert response.text.strip()


def test_crisis_input_bypasses_ollama() -> None:
    bot = Chatbot(_FailingClient(), Settings())  # type: ignore[arg-type]

    response = bot.respond("I want to kill myself")

    assert response.crisis is True
    assert response.text == CRISIS_RESPONSE
