"""Local speech-to-text using faster-whisper when available.

Transcription runs locally after the model is available. The first use of a
model may download it from Hugging Face unless it is already cached.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_WHISPER_MODEL = os.environ.get("MHB_WHISPER_MODEL", "tiny.en")
WHISPER_MODELS = ["tiny.en", "tiny", "base.en", "base", "small.en", "small"]


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str | None = None
    duration: float | None = None
    engine: str = "faster-whisper"
    model: str = DEFAULT_WHISPER_MODEL


class SpeechToTextError(RuntimeError):
    pass


def faster_whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def _load_model(model_name: str):
    from faster_whisper import WhisperModel

    # cpu + int8 is the safest default on Windows without GPU setup.
    return WhisperModel(model_name, device="cpu", compute_type="int8")


def transcribe_audio(
    audio_bytes: bytes,
    *,
    model_name: str = DEFAULT_WHISPER_MODEL,
    language: str | None = None,
    suffix: str = ".wav",
) -> TranscriptionResult:
    """Transcribe audio bytes to text using a local faster-whisper model."""
    if not audio_bytes:
        raise SpeechToTextError("No audio was recorded.")
    if not faster_whisper_available():
        raise SpeechToTextError(
            "Local speech recognition is not available because faster-whisper is not installed."
        )

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            handle.write(audio_bytes)
            tmp_path = handle.name

        try:
            model = _load_model(model_name)
        except Exception as exc:
            raise SpeechToTextError(
                f"Could not load the local Whisper model '{model_name}'. "
                "If this is the first run, the model may need to be downloaded. "
                f"Details: {exc}"
            ) from exc

        segments, info = model.transcribe(
            tmp_path,
            language=language,
            beam_size=1,
            vad_filter=True,
        )
        parts: list[str] = []
        for segment in segments:
            text = (segment.text or "").strip()
            if text:
                parts.append(text)
        text = " ".join(parts).strip()
        if not text:
            raise SpeechToTextError(
                "I couldn't detect clear speech in that recording. Please try again in a quieter space."
            )
        return TranscriptionResult(
            text=text,
            language=getattr(info, "language", None),
            duration=getattr(info, "duration", None),
            engine="faster-whisper",
            model=model_name,
        )
    except SpeechToTextError:
        raise
    except Exception as exc:
        raise SpeechToTextError(f"Speech recognition failed: {exc}") from exc
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def stt_status(model_name: str = DEFAULT_WHISPER_MODEL) -> dict[str, Any]:
    return {
        "available": faster_whisper_available(),
        "engine": "faster-whisper",
        "model": model_name,
        "note": (
            "Uses local faster-whisper. The selected model may download on first use if not cached."
            if faster_whisper_available()
            else "Install faster-whisper to enable local speech-to-text."
        ),
    }
