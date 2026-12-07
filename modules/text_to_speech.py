"""Local text-to-speech.

Primary local engine: pyttsx3 (Windows SAPI5). Audio is synthesized to a WAV
file and returned as bytes so Streamlit can play it in-browser.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_RATE = 170
DEFAULT_VOLUME = 1.0


class TextToSpeechError(RuntimeError):
    pass


@dataclass(frozen=True)
class SynthesisResult:
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    engine: str = "pyttsx3-sapi"


def pyttsx3_available() -> bool:
    try:
        import pyttsx3  # noqa: F401
        return True
    except Exception:
        return False


def list_voices() -> list[dict[str, str]]:
    if not pyttsx3_available():
        return []
    try:
        import pyttsx3

        engine = pyttsx3.init()
        voices = []
        for v in engine.getProperty("voices") or []:
            voices.append({"id": str(v.id), "name": str(getattr(v, "name", v.id))})
        try:
            engine.stop()
        except Exception:
            pass
        return voices
    except Exception:
        return []


def synthesize_speech(
    text: str,
    *,
    rate: int = DEFAULT_RATE,
    volume: float = DEFAULT_VOLUME,
    voice_id: str | None = None,
) -> SynthesisResult:
    """Synthesize text to WAV bytes using local pyttsx3/SAPI."""
    clean = (text or "").strip()
    if not clean:
        raise TextToSpeechError("There is no text to speak.")
    if len(clean) > 4000:
        clean = clean[:4000].rsplit(" ", 1)[0] + "."
    if not pyttsx3_available():
        raise TextToSpeechError(
            "Local text-to-speech is not available because pyttsx3 is not installed."
        )

    tmp_path = None
    try:
        import pyttsx3

        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as handle:
            tmp_path = handle.name

        engine = pyttsx3.init()
        engine.setProperty("rate", int(rate))
        engine.setProperty("volume", max(0.0, min(1.0, float(volume))))
        if voice_id:
            try:
                engine.setProperty("voice", voice_id)
            except Exception:
                pass
        engine.save_to_file(clean, tmp_path)
        engine.runAndWait()
        try:
            engine.stop()
        except Exception:
            pass

        data = Path(tmp_path).read_bytes()
        if not data or len(data) < 100:
            raise TextToSpeechError("The speech engine did not produce audio.")
        return SynthesisResult(audio_bytes=data)
    except TextToSpeechError:
        raise
    except Exception as exc:
        raise TextToSpeechError(f"Text-to-speech failed: {exc}") from exc
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def tts_status() -> dict[str, Any]:
    voices = list_voices()
    return {
        "available": pyttsx3_available(),
        "engine": "pyttsx3 (Windows SAPI5)",
        "voices": voices,
        "note": (
            "Uses local Windows speech voices via pyttsx3/SAPI5. No cloud API."
            if pyttsx3_available()
            else "Install pyttsx3 to enable local text-to-speech."
        ),
    }
