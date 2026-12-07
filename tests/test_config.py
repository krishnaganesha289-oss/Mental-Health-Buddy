from __future__ import annotations

import pytest

from config.settings import Settings


def test_default_settings_are_pinned_to_local_ollama() -> None:
    settings = Settings()
    assert settings.ollama_host == "http://localhost:11434"
    assert settings.ollama_model == "llama3.2:3b"
    assert settings.request_timeout == 120.0
    assert settings.max_history == 20
    assert settings.db_path.name == "mental_health_buddy.db"
    assert settings.emotion_backend == "auto"
    assert settings.emotion_model == "j-hartmann/emotion-english-distilroberta-base"


def test_from_env_reads_prefixed_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MHB_OLLAMA_HOST", "http://127.0.0.1:11435")
    monkeypatch.setenv("MHB_OLLAMA_MODEL", "llama3.2:1b")
    monkeypatch.setenv("MHB_REQUEST_TIMEOUT", "45.5")
    monkeypatch.setenv("MHB_DB_PATH", "data/custom.db")
    monkeypatch.setenv("MHB_MAX_HISTORY", "7")
    monkeypatch.setenv("MHB_EMOTION_BACKEND", "lexicon")
    monkeypatch.setenv("MHB_EMOTION_MODEL", "custom/emotion-model")

    settings = Settings.from_env()

    assert settings.ollama_host == "http://127.0.0.1:11435"
    assert settings.ollama_model == "llama3.2:1b"
    assert settings.request_timeout == 45.5
    assert settings.db_path.name == "custom.db"
    assert settings.max_history == 7
    assert settings.emotion_backend == "lexicon"
    assert settings.emotion_model == "custom/emotion-model"


def test_from_env_rejects_invalid_number(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MHB_REQUEST_TIMEOUT", "soon")
    with pytest.raises(ValueError, match="MHB_REQUEST_TIMEOUT"):
        Settings.from_env()


def test_validation_rejects_bad_values() -> None:
    with pytest.raises(ValueError, match="ollama_host"):
        Settings(ollama_host="   ")
    with pytest.raises(ValueError, match="request_timeout"):
        Settings(request_timeout=0)
    with pytest.raises(ValueError, match="max_history"):
        Settings(max_history=0)
    with pytest.raises(ValueError, match="emotion_backend"):
        Settings(emotion_backend="magic")


def test_voice_defaults_and_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MHB_WHISPER_MODEL", "small.en")
    monkeypatch.setenv("MHB_STT_DEVICE", "cpu")
    monkeypatch.setenv("MHB_STT_COMPUTE_TYPE", "int8")
    monkeypatch.setenv("MHB_PIPER_VOICE", "en_US-ryan-medium")
    monkeypatch.setenv("MHB_TTS_ENGINE", "auto")
    settings = Settings.from_env()
    assert settings.stt_model == "small.en"
    assert settings.stt_device == "cpu"
    assert settings.stt_compute_type == "int8"
    assert settings.piper_voice == "en_US-ryan-medium"
    assert settings.tts_engine == "auto"


def test_invalid_tts_engine_is_rejected() -> None:
    with pytest.raises(ValueError, match="tts_engine"):
        Settings(tts_engine="cloud")
