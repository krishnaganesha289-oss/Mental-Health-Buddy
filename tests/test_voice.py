from modules.speech_to_text import faster_whisper_available, stt_status
from modules.text_to_speech import list_voices, tts_status


def test_stt_status_shape() -> None:
    status = stt_status()
    assert status["engine"] == "faster-whisper"
    assert "available" in status
    assert isinstance(status["note"], str)


def test_tts_status_shape() -> None:
    status = tts_status()
    assert "available" in status
    assert "engine" in status
    assert isinstance(status["voices"], list)
    assert isinstance(status["note"], str)


def test_voice_availability_functions_return_bool() -> None:
    assert isinstance(faster_whisper_available(), bool)
    # pyttsx3/voices may vary, but should not crash
    voices = list_voices()
    assert isinstance(voices, list)
