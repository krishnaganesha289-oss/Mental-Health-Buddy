"""Environment-driven configuration for Mental Health Buddy.

All settings can be overridden with environment variables prefixed ``MHB_``.
No credentials or private data are stored here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV_PREFIX = "MHB_"


def _env(name: str, default: str) -> str:
    return os.environ.get(f"{ENV_PREFIX}{name}", default)


@dataclass(frozen=True)
class Settings:
    """Runtime configuration, validated at construction time."""

    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    request_timeout: float = 120.0
    db_path: Path = field(default_factory=lambda: Path("data/mental_health_buddy.db"))
    max_history: int = 20
    emotion_backend: str = "auto"
    emotion_model: str = "j-hartmann/emotion-english-distilroberta-base"
    stt_model: str = "base.en"
    stt_device: str = "cpu"
    stt_compute_type: str = "int8"
    piper_voice: str = "en_US-lessac-medium"
    piper_dir: Path = field(default_factory=lambda: Path("data/models/piper"))
    tts_engine: str = "auto"

    def __post_init__(self) -> None:
        if not self.ollama_host.strip():
            raise ValueError("ollama_host must not be empty")
        if not self.ollama_model.strip():
            raise ValueError("ollama_model must not be empty")
        if self.request_timeout <= 0:
            raise ValueError("request_timeout must be greater than zero")
        if self.max_history < 1:
            raise ValueError("max_history must be at least one")
        if self.emotion_backend not in {"auto", "lexicon", "transformer"}:
            raise ValueError(
                "emotion_backend must be one of: auto, lexicon, transformer"
            )
        if not self.emotion_model.strip():
            raise ValueError("emotion_model must not be empty")
        if not self.stt_model.strip():
            raise ValueError("stt_model must not be empty")
        if self.stt_device not in {"cpu", "cuda", "auto"}:
            raise ValueError("stt_device must be one of: cpu, cuda, auto")
        if self.stt_compute_type not in {
            "int8",
            "int8_float16",
            "float16",
            "float32",
        }:
            raise ValueError(
                "stt_compute_type must be one of: int8, int8_float16, "
                "float16, float32"
            )
        if not self.piper_voice.strip():
            raise ValueError("piper_voice must not be empty")
        if self.tts_engine not in {"auto", "piper", "system"}:
            raise ValueError("tts_engine must be one of: auto, piper, system")

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from ``MHB_*`` environment variables."""

        def number(name: str, default: str, cast: type) -> object:
            raw = _env(name, default)
            try:
                return cast(raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{ENV_PREFIX}{name} must be a valid {cast.__name__}, got {raw!r}"
                ) from exc

        return cls(
            ollama_host=_env("OLLAMA_HOST", "http://localhost:11434"),
            ollama_model=_env("OLLAMA_MODEL", "llama3.2:3b"),
            request_timeout=float(number("REQUEST_TIMEOUT", "120.0", float)),  # type: ignore[arg-type]
            db_path=Path(str(_env("DB_PATH", "data/mental_health_buddy.db"))).expanduser(),
            max_history=int(number("MAX_HISTORY", "20", int)),  # type: ignore[arg-type]
            emotion_backend=_env("EMOTION_BACKEND", "auto"),
            emotion_model=_env(
                "EMOTION_MODEL", "j-hartmann/emotion-english-distilroberta-base"
            ),
            stt_model=_env("WHISPER_MODEL", "base.en"),
            stt_device=_env("STT_DEVICE", "cpu"),
            stt_compute_type=_env("STT_COMPUTE_TYPE", "int8"),
            piper_voice=_env("PIPER_VOICE", "en_US-lessac-medium"),
            piper_dir=Path(str(_env("PIPER_DIR", "data/models/piper"))).expanduser(),
            tts_engine=_env("TTS_ENGINE", "auto"),
        )
