"""Local text-to-speech with Piper neural voices and a SAPI fallback.

Piper models are downloaded on demand into ``data/models/piper``. When Piper
is unavailable, or an auto-selected Piper voice fails, pyttsx3 (Windows
SAPI5) is used instead. No text leaves the device.
"""

from __future__ import annotations

import io
import os
import re
import tempfile
import threading
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import requests

DEFAULT_RATE = 170
DEFAULT_VOLUME = 1.0
DEFAULT_PIPER_VOICE = os.environ.get("MHB_PIPER_VOICE", "en_US-lessac-medium")
DEFAULT_PIPER_DIR = Path(os.environ.get("MHB_PIPER_DIR", "data/models/piper"))
MAX_SPEECH_CHARS = 4000
SPEECH_SPEED_MIN = 0.5
SPEECH_SPEED_MAX = 2.0
PIPER_MODEL_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/{path}.onnx"
)
PIPER_CONFIG_URL = PIPER_MODEL_URL + ".json"

PIPER_VOICES: dict[str, dict[str, str]] = {
    "en_US-lessac-medium": {
        "path": "en/en_US/lessac/medium/en_US-lessac-medium",
        "name": "Lessac (US English)",
    },
    "en_US-ryan-medium": {
        "path": "en/en_US/ryan/medium/en_US-ryan-medium",
        "name": "Ryan (US English)",
    },
    "en_GB-alba-medium": {
        "path": "en/en_GB/alba/medium/en_GB-alba-medium",
        "name": "Alba (British English)",
    },
}

_SYSTEM_ENGINE = "pyttsx3-sapi"
_PIPER_CACHE: dict[str, Any] = {}
_PIPER_LOCK = threading.Lock()

_FENCED_CODE = re.compile(r"```.*?```", re.DOTALL)
_HTML_TAG = re.compile(r"<[^>]+>")
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_BARE_URL = re.compile(r"https?://\S+", re.IGNORECASE)
_HEADING = re.compile(r"(?m)^\s{0,3}#{1,6}\s*")
_BLOCKQUOTE = re.compile(r"(?m)^\s*>\s?")
_BULLET = re.compile(r"(?m)^\s*[-*+]\s+")
_NUMBERED = re.compile(r"(?m)^\s*\d+[.)]\s+")
_EMPHASIS = re.compile(r"[*_~]+")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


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


def piper_available() -> bool:
    """Check for piper-tts without loading a voice model."""
    for module_name in ("piper_tts", "piper"):
        try:
            __import__(module_name)
            return True
        except Exception:
            continue
    return False


def _piper_base_dir(base_dir: str | Path | None = None) -> Path:
    return Path(base_dir) if base_dir is not None else DEFAULT_PIPER_DIR


def piper_voice_ready(
    voice_name: str = DEFAULT_PIPER_VOICE,
    base_dir: str | Path | None = None,
) -> bool:
    root = _piper_base_dir(base_dir)
    return (root / f"{voice_name}.onnx").is_file() and (
        root / f"{voice_name}.onnx.json"
    ).is_file()


def _download(url: str, target: Path, *, timeout: float) -> None:
    part = target.with_suffix(target.suffix + ".part")
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        content = response.content
        if not isinstance(content, (bytes, bytearray)) or not content:
            raise TextToSpeechError("The voice download was empty.")
        part.write_bytes(bytes(content))
        part.replace(target)
    except TextToSpeechError:
        part.unlink(missing_ok=True)
        raise
    except Exception as exc:
        part.unlink(missing_ok=True)
        raise TextToSpeechError(
            "Could not download the neural voice. Check your connection and try "
            f"again. Details: {exc}"
        ) from exc


def prepare_piper_voice(
    voice_name: str = DEFAULT_PIPER_VOICE,
    *,
    base_dir: str | Path | None = None,
    timeout: float = 60.0,
) -> Path:
    """Download one curated Piper voice and its config; return the model path."""
    if voice_name not in PIPER_VOICES:
        raise TextToSpeechError("That neural voice is not available.")
    root = _piper_base_dir(base_dir)
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise TextToSpeechError(
            f"Could not create the voice folder: {exc}"
        ) from exc
    model_path = root / f"{voice_name}.onnx"
    config_path = root / f"{voice_name}.onnx.json"
    path = PIPER_VOICES[voice_name]["path"]
    _download(PIPER_MODEL_URL.format(path=path), model_path, timeout=timeout)
    try:
        _download(
            PIPER_CONFIG_URL.format(path=path), config_path, timeout=timeout
        )
    except Exception:
        model_path.unlink(missing_ok=True)
        raise
    return model_path


def _make_synthesis_config(length_scale: float) -> Any:
    for module_name in ("piper_tts.config", "piper.config", "piper_tts", "piper"):
        try:
            module = __import__(module_name, fromlist=["SynthesisConfig"])
            config_class = getattr(module, "SynthesisConfig", None)
            if config_class is not None:
                return config_class(
                    length_scale=length_scale, sentence_silence=0.15
                )
        except Exception:
            continue
    return SimpleNamespace(
        length_scale=length_scale,
        sentence_silence=0.15,
        noise_scale=0.667,
        noise_w_scale=0.8,
        normalize_audio=True,
        volume=1.0,
    )


def _load_piper_voice(
    voice_name: str, base_dir: str | Path | None = None
) -> Any:
    root = _piper_base_dir(base_dir)
    model_path = root / f"{voice_name}.onnx"
    config_path = root / f"{voice_name}.onnx.json"
    key = str(model_path.resolve())
    with _PIPER_LOCK:
        cached = _PIPER_CACHE.get(key)
        if cached is None:
            try:
                from piper_tts.voice import PiperVoice
            except ImportError:
                from piper.voice import PiperVoice
            cached = PiperVoice.load(
                str(model_path), config_path=str(config_path)
            )
            _PIPER_CACHE[key] = cached
        return cached


def _synthesize_piper(
    text: str,
    voice_name: str = DEFAULT_PIPER_VOICE,
    *,
    speed: float = 1.0,
    base_dir: str | Path | None = None,
) -> bytes:
    if not piper_available():
        raise TextToSpeechError(
            "The neural voice engine is not installed. Prepare it in Voice "
            "settings after installing piper-tts."
        )
    if not piper_voice_ready(voice_name, base_dir):
        raise TextToSpeechError(
            "Prepare the neural voice in Voice settings before using it."
        )
    voice = _load_piper_voice(voice_name, base_dir)
    config = _make_synthesis_config(1.0 / max(SPEECH_SPEED_MIN, speed))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        voice.synthesize_wav(text, wav_file, syn_config=config)
    data = buffer.getvalue()
    if not data or len(data) < 100:
        raise TextToSpeechError("The neural voice did not produce audio.")
    return data


def sanitize_for_speech(text: str) -> str:
    """Remove Markdown and symbols that should not be read aloud.

    Plain prose, phone numbers, punctuation, and the full crisis text pass
    through unchanged.
    """
    if not isinstance(text, str) or not text.strip():
        return ""
    clean = _FENCED_CODE.sub(" ", text)
    clean = _HTML_TAG.sub(" ", clean)
    clean = _IMAGE.sub(r"\1", clean)
    clean = _LINK.sub(r"\1", clean)
    clean = _BARE_URL.sub(" ", clean)
    clean = _HEADING.sub("", clean)
    clean = _BLOCKQUOTE.sub("", clean)
    clean = _BULLET.sub("", clean)
    clean = _NUMBERED.sub("", clean)
    clean = _EMPHASIS.sub("", clean)
    clean = clean.replace("`", "")
    clean = "".join(
        " "
        if unicodedata.category(char) in {"So", "Cs", "Co", "Cn"}
        else char
        for char in clean
    )
    clean = _CONTROL.sub(" ", clean)
    return " ".join(clean.split()).strip()


def _truncate_for_speech(text: str) -> str:
    if len(text) <= MAX_SPEECH_CHARS:
        return text
    shortened = text[:MAX_SPEECH_CHARS].rsplit(" ", 1)[0].rstrip(".,;:")
    return shortened + "."


def _synthesize_system(
    text: str,
    *,
    rate: int = DEFAULT_RATE,
    volume: float = DEFAULT_VOLUME,
    voice_id: str | None = None,
) -> SynthesisResult:
    if not pyttsx3_available():
        raise TextToSpeechError(
            "Local text-to-speech is not available because pyttsx3 is not "
            "installed."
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
        engine.save_to_file(text, tmp_path)
        engine.runAndWait()
        try:
            engine.stop()
        except Exception:
            pass

        data = Path(tmp_path).read_bytes()
        if not data or len(data) < 100:
            raise TextToSpeechError("The speech engine did not produce audio.")
        return SynthesisResult(audio_bytes=data, engine=_SYSTEM_ENGINE)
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


def _resolve_engine(
    engine: str | None,
    voice_id: str | None,
    piper_dir: str | Path | None,
) -> tuple[str, str, bool]:
    if isinstance(voice_id, str) and voice_id.startswith("piper:"):
        name = voice_id.split(":", 1)[1].strip() or DEFAULT_PIPER_VOICE
        return "piper", name, True
    if voice_id:
        return "system", "", True
    engine = (engine or "auto").strip().lower()
    if engine not in {"auto", "piper", "system"}:
        raise TextToSpeechError("That speech engine is not supported.")
    if engine == "auto":
        if piper_available() and piper_voice_ready(
            DEFAULT_PIPER_VOICE, piper_dir
        ):
            return "piper", DEFAULT_PIPER_VOICE, False
        return "system", "", False
    return engine, DEFAULT_PIPER_VOICE, engine == "piper"


def synthesize_speech(
    text: str,
    *,
    rate: int = DEFAULT_RATE,
    volume: float = DEFAULT_VOLUME,
    voice_id: str | None = None,
    speed: float | None = None,
    engine: str = "auto",
    piper_dir: str | Path | None = None,
) -> SynthesisResult:
    """Synthesize text to WAV bytes using a local engine."""
    clean = _truncate_for_speech(sanitize_for_speech(text))
    if not clean:
        raise TextToSpeechError("There is no speakable text in that response.")

    if speed is None:
        speed = float(rate) / DEFAULT_RATE
    try:
        speed = float(speed)
    except (TypeError, ValueError):
        speed = 1.0
    speed = max(SPEECH_SPEED_MIN, min(SPEECH_SPEED_MAX, speed))
    system_rate = max(60, round(DEFAULT_RATE * speed))

    resolved, voice_name, explicit = _resolve_engine(engine, voice_id, piper_dir)
    if resolved == "piper":
        try:
            data = _synthesize_piper(
                clean,
                voice_name,
                speed=speed,
                base_dir=piper_dir,
            )
            return SynthesisResult(
                audio_bytes=data,
                mime_type="audio/wav",
                engine=f"piper:{voice_name}",
            )
        except Exception as exc:
            if explicit:
                if isinstance(exc, TextToSpeechError):
                    raise
                raise TextToSpeechError(
                    f"The neural voice could not speak that response: {exc}"
                ) from exc
            # Auto-selected Piper failed: fall through to the system voice.
            pass

    return _synthesize_system(
        clean,
        rate=system_rate,
        volume=volume,
        voice_id=voice_id if voice_id and not voice_id.startswith("piper:") else None,
    )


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


def list_tts_voices(
    engine: str = "auto", *, base_dir: str | Path | None = None
) -> list[dict[str, Any]]:
    engine = (engine or "auto").strip().lower()
    if engine not in {"auto", "piper", "system"}:
        raise TextToSpeechError("That speech engine is not supported.")
    voices: list[dict[str, Any]] = []
    if engine in {"auto", "piper"} and piper_available():
        for name, details in PIPER_VOICES.items():
            voices.append(
                {
                    "id": f"piper:{name}",
                    "name": details["name"],
                    "engine": "piper",
                    "prepared": piper_voice_ready(name, base_dir),
                }
            )
    if engine in {"auto", "system"}:
        for voice in list_voices():
            voices.append(
                {
                    "id": voice["id"],
                    "name": voice["name"],
                    "engine": "system",
                    "prepared": True,
                }
            )
    return voices


def tts_status() -> dict[str, Any]:
    piper = piper_available()
    system = pyttsx3_available()
    prepared = (
        [name for name in PIPER_VOICES if piper_voice_ready(name)]
        if piper
        else []
    )
    if piper and system:
        engine = "Piper neural voice + pyttsx3 (Windows SAPI5)"
        note = (
            "Uses a local Piper voice when prepared, with a local Windows "
            "speech fallback. No cloud API."
        )
    elif piper:
        engine = "Piper neural voice"
        note = "Uses a local Piper voice. No cloud API."
    elif system:
        engine = "pyttsx3 (Windows SAPI5)"
        note = "Uses local Windows speech voices via pyttsx3/SAPI5. No cloud API."
    else:
        engine = "unavailable"
        note = "Install pyttsx3 or piper-tts to enable local text-to-speech."
    return {
        "available": piper or system,
        "engine": engine,
        "voices": list_voices(),
        "piper_available": piper,
        "prepared_piper_voices": prepared,
        "note": note,
    }
