"""Local speech-to-text using faster-whisper when available.

Transcription runs locally after the model is available. The first use of a
model may download it from Hugging Face unless it is already cached. Models are
loaded lazily, cached in-process, and never loaded for invalid input.
"""

from __future__ import annotations

import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_WHISPER_MODEL = os.environ.get("MHB_WHISPER_MODEL", "base.en")
WHISPER_MODELS = ["tiny.en", "tiny", "base.en", "base", "small.en", "small"]
SUPPORTED_SUFFIXES = {".wav", ".webm", ".ogg", ".mp4", ".m4a", ".mp3"}
MAX_AUDIO_BYTES = 10 * 1024 * 1024
MIN_AUDIO_SECONDS = 0.4
MAX_NO_SPEECH_PROBABILITY = 0.70

_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}
_MODEL_LOCK = threading.Lock()


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str | None = None
    duration: float | None = None
    engine: str = "faster-whisper"
    model: str = DEFAULT_WHISPER_MODEL
    confidence: str = "unknown"
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    segment_count: int = 0


class SpeechToTextError(RuntimeError):
    pass


def faster_whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def _load_model(
    model_name: str, *, device: str = "cpu", compute_type: str = "int8"
):
    from faster_whisper import WhisperModel

    return WhisperModel(model_name, device=device, compute_type=compute_type)


def _get_model(
    model_name: str, *, device: str = "cpu", compute_type: str = "int8"
):
    key = (model_name, device, compute_type)
    with _MODEL_LOCK:
        cached = _MODEL_CACHE.get(key)
        if cached is None:
            cached = _load_model(
                model_name, device=device, compute_type=compute_type
            )
            _MODEL_CACHE[key] = cached
        return cached


def _reset_model_cache() -> None:
    with _MODEL_LOCK:
        _MODEL_CACHE.clear()


def _hf_cache_root() -> Path:
    try:
        from huggingface_hub.constants import HF_HUB_CACHE

        return Path(HF_HUB_CACHE)
    except Exception:
        fallback = os.environ.get("HF_HOME")
        if fallback:
            return Path(fallback) / "hub"
        return Path.home() / ".cache" / "huggingface" / "hub"


def model_is_cached(model_name: str) -> bool:
    """Return whether faster-whisper's model folder already exists locally."""
    name = model_name.strip() if isinstance(model_name, str) else ""
    if not name:
        return False
    try:
        repo = name if "/" in name else f"Systran/faster-whisper-{name}"
        folder = _hf_cache_root() / f"models--{repo.replace('/', '--')}"
        return folder.is_dir()
    except Exception:
        return False


def _confidence(avg_logprob: float | None) -> str:
    if avg_logprob is None:
        return "unknown"
    if avg_logprob >= -0.50:
        return "high"
    if avg_logprob >= -1.00:
        return "medium"
    return "low"


def prepare_model(
    model_name: str = DEFAULT_WHISPER_MODEL,
    *,
    device: str = "cpu",
    compute_type: str = "int8",
) -> dict[str, Any]:
    """Load (and if needed download) a Whisper model once, on demand."""
    name = model_name.strip() if isinstance(model_name, str) else ""
    if not name:
        raise SpeechToTextError("A speech recognition model name is required.")
    if not faster_whisper_available():
        raise SpeechToTextError(
            "Local speech recognition is not available because faster-whisper "
            "is not installed."
        )
    try:
        _get_model(name, device=device, compute_type=compute_type)
    except Exception as exc:
        raise SpeechToTextError(
            "Could not prepare the local Whisper model. If this is the first "
            "run, check your connection and let the download finish. "
            f"Details: {exc}"
        ) from exc
    return {
        "model": name,
        "device": device,
        "compute_type": compute_type,
        "cached": True,
    }


def transcribe_audio(
    audio_bytes: bytes,
    *,
    model_name: str = DEFAULT_WHISPER_MODEL,
    language: str | None = None,
    suffix: str = ".wav",
    device: str | None = None,
    compute_type: str | None = None,
) -> TranscriptionResult:
    """Transcribe audio bytes to text using a local faster-whisper model."""
    if not isinstance(audio_bytes, (bytes, bytearray)) or not audio_bytes:
        raise SpeechToTextError("No audio was recorded.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise SpeechToTextError("That recording is too large to transcribe.")
    safe_suffix = (suffix or ".wav").lower()
    if safe_suffix not in SUPPORTED_SUFFIXES:
        raise SpeechToTextError(
            "That audio format is not supported for transcription."
        )
    name = model_name.strip() if isinstance(model_name, str) else ""
    if not name:
        raise SpeechToTextError("A speech recognition model name is required.")
    if not faster_whisper_available():
        raise SpeechToTextError(
            "Local speech recognition is not available because faster-whisper "
            "is not installed."
        )

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=safe_suffix
        ) as handle:
            handle.write(bytes(audio_bytes))
            tmp_path = handle.name

        try:
            model = _get_model(
                name,
                device=device or "cpu",
                compute_type=compute_type or "int8",
            )
        except Exception as exc:
            raise SpeechToTextError(
                f"Could not load the local Whisper model '{name}'. "
                "If this is the first run, the model may need to be downloaded. "
                f"Details: {exc}"
            ) from exc

        segments, info = model.transcribe(
            tmp_path,
            language=language or "en",
            beam_size=1,
            vad_filter=True,
        )
        parts: list[str] = []
        avg_logprobs: list[float] = []
        no_speech_probs: list[float] = []
        segment_count = 0
        for segment in segments:
            segment_count += 1
            text = (getattr(segment, "text", "") or "").strip()
            if text:
                parts.append(text)
            value = getattr(segment, "avg_logprob", None)
            if isinstance(value, (int, float)):
                avg_logprobs.append(float(value))
            speechless = getattr(segment, "no_speech_prob", None)
            if isinstance(speechless, (int, float)):
                no_speech_probs.append(float(speechless))

        duration = getattr(info, "duration", None)
        if isinstance(duration, (int, float)) and duration < MIN_AUDIO_SECONDS:
            raise SpeechToTextError(
                "I couldn't hear clear speech in that recording. Please try again."
            )
        if segment_count == 0:
            raise SpeechToTextError(
                "I couldn't detect clear speech in that recording. Please try "
                "again in a quieter space."
            )
        text = " ".join(parts).strip()
        if not text:
            raise SpeechToTextError(
                "I couldn't detect clear speech in that recording. Please try "
                "again in a quieter space."
            )
        max_no_speech = max(no_speech_probs) if no_speech_probs else None
        if (
            max_no_speech is not None
            and max_no_speech > MAX_NO_SPEECH_PROBABILITY
        ):
            raise SpeechToTextError(
                "I couldn't detect clear speech in that recording. Please try "
                "again in a quieter space."
            )

        avg_logprob = min(avg_logprobs) if avg_logprobs else None
        return TranscriptionResult(
            text=text,
            language=getattr(info, "language", None),
            duration=float(duration) if isinstance(duration, (int, float)) else None,
            engine="faster-whisper",
            model=name,
            confidence=_confidence(avg_logprob),
            avg_logprob=avg_logprob,
            no_speech_prob=max_no_speech,
            segment_count=segment_count,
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
    available = faster_whisper_available()
    cached = model_is_cached(model_name)
    if not available:
        note = "Install faster-whisper to enable local speech-to-text."
    elif cached:
        note = "The selected local speech model is ready on this device."
    else:
        note = (
            "Uses local faster-whisper. The selected model downloads on first "
            "use unless you prepare it now."
        )
    return {
        "available": available,
        "engine": "faster-whisper",
        "model": model_name,
        "model_cached": cached,
        "device": "cpu",
        "compute_type": "int8",
        "note": note,
    }
