"""Turn browser or native recorder values into validated audio payloads.

This module deliberately has no Streamlit, speech-model, or database imports.
It is the boundary that rejects empty, tiny, oversized, silent-in-duration, or
unsupported recordings before any transcription model is loaded.
"""

from __future__ import annotations

import base64
import binascii
import io
import wave
from dataclasses import dataclass
from typing import Any

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_AUDIO_SECONDS = 120.0
MIN_AUDIO_BYTES = 256
MIN_AUDIO_SECONDS = 0.4

_MIME_SUFFIXES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mpeg": ".mp3",
}
_SUFFIX_MIMES = {
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
}


class VoiceInputError(ValueError):
    """A recording that cannot be used for transcription."""


@dataclass(frozen=True)
class AudioPayload:
    """Validated audio held in memory for exactly one transcription."""

    audio_bytes: bytes
    mime: str
    suffix: str
    duration: float
    peak: float | None = None
    recording_id: str = ""


def wav_duration_seconds(data: bytes) -> float | None:
    """Read a WAV duration without decoding audio; return None when unknown."""
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            frames = wav.getnframes()
            rate = wav.getframerate()
            if frames <= 0 or rate <= 0:
                return None
            return frames / float(rate)
    except (wave.Error, EOFError, OSError, ZeroDivisionError):
        return None


def _normalise_mime(value: Any) -> str:
    if not isinstance(value, str):
        raise VoiceInputError("The recording did not include an audio format.")
    mime = value.split(";", 1)[0].strip().lower()
    if not mime:
        raise VoiceInputError("The recording did not include an audio format.")
    if mime not in _MIME_SUFFIXES:
        raise VoiceInputError(
            "That recording format is not supported. Please try again."
        )
    return mime


def _duration(value: Any, data: bytes, suffix: str) -> float:
    if value is None or value == "":
        duration = wav_duration_seconds(data) if suffix == ".wav" else 0.0
    else:
        try:
            duration = float(value)
        except (TypeError, ValueError) as exc:
            raise VoiceInputError("The recording duration was not valid.") from exc
        if duration < 0:
            raise VoiceInputError("The recording duration was not valid.")
        if duration == 0.0 and suffix == ".wav":
            duration = wav_duration_seconds(data) or 0.0
    return duration


def _validate(
    data: bytes,
    mime: str,
    duration: float,
    *,
    max_bytes: int,
    max_duration: float,
    recording_id: str,
    peak: float | None,
) -> AudioPayload:
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise VoiceInputError(
            "I couldn't hear anything in that recording. Please try again."
        )
    data = bytes(data)
    if len(data) > max_bytes:
        raise VoiceInputError("That recording is too large. Please keep it shorter.")
    if len(data) < MIN_AUDIO_BYTES:
        raise VoiceInputError(
            "I couldn't hear clear speech in that recording. Please try again."
        )
    if duration < MIN_AUDIO_SECONDS:
        raise VoiceInputError(
            "I couldn't hear clear speech in that recording. Please try again."
        )
    if duration > max_duration:
        raise VoiceInputError("That recording is too long. Please try a shorter one.")
    normalised_mime = _normalise_mime(mime)
    suffix = _MIME_SUFFIXES[normalised_mime]
    return AudioPayload(
        audio_bytes=data,
        mime=normalised_mime,
        suffix=suffix,
        duration=float(duration),
        peak=peak,
        recording_id=recording_id if isinstance(recording_id, str) else "",
    )


def validate_component_recording(
    value: Any,
    *,
    max_bytes: int = MAX_AUDIO_BYTES,
    max_duration: float = MAX_AUDIO_SECONDS,
) -> AudioPayload:
    """Decode the recorder component's value, or raise ``VoiceInputError``."""
    if not isinstance(value, dict):
        raise VoiceInputError("The recorder did not return a recording.")
    if value.get("kind") != "recording":
        raise VoiceInputError("The recorder did not return a recording.")

    encoded = value.get("audio_b64")
    if not isinstance(encoded, str) or not encoded.strip():
        raise VoiceInputError(
            "I couldn't hear anything in that recording. Please try again."
        )
    try:
        data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise VoiceInputError(
            "That recording could not be read. Please try again."
        ) from exc

    suffix = _MIME_SUFFIXES.get(
        str(value.get("mime", "")).split(";", 1)[0].strip().lower(), ""
    )
    duration = _duration(value.get("duration"), data, suffix)
    peak_value = value.get("peak")
    try:
        peak = float(peak_value) if peak_value is not None else None
    except (TypeError, ValueError):
        peak = None
    if peak is not None:
        peak = min(1.0, max(0.0, peak))

    return _validate(
        data,
        str(value.get("mime", "")),
        duration,
        max_bytes=max_bytes,
        max_duration=max_duration,
        recording_id=str(value.get("recording_id", "") or ""),
        peak=peak,
    )


def validate_native_recording(
    audio: Any,
    *,
    max_bytes: int = MAX_AUDIO_BYTES,
    max_duration: float = MAX_AUDIO_SECONDS,
) -> AudioPayload:
    """Validate a file-like object from ``st.audio_input``."""
    if audio is None:
        raise VoiceInputError(
            "I couldn't hear anything in that recording. Please try again."
        )
    if hasattr(audio, "getvalue"):
        data = audio.getvalue()
    elif hasattr(audio, "read"):
        data = audio.read()
    else:
        raise VoiceInputError("The recorder did not return a recording.")
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise VoiceInputError(
            "I couldn't hear anything in that recording. Please try again."
        )

    mime_value = getattr(audio, "type", None)
    if not isinstance(mime_value, str) or not mime_value.strip():
        name = str(getattr(audio, "name", "") or "").lower()
        suffix = next((s for s in _SUFFIX_MIMES if name.endswith(s)), "")
        mime_value = _SUFFIX_MIMES.get(suffix, "")
    mime = _normalise_mime(mime_value)
    suffix = _MIME_SUFFIXES[mime]
    duration = wav_duration_seconds(bytes(data)) if suffix == ".wav" else 0.0
    return _validate(
        bytes(data),
        mime,
        duration,
        max_bytes=max_bytes,
        max_duration=max_duration,
        recording_id=str(getattr(audio, "name", "") or ""),
        peak=None,
    )
