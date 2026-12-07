import base64
import io
import wave

import pytest

from modules.voice_input import (
    AudioPayload, VoiceInputError, validate_component_recording,
    validate_native_recording, wav_duration_seconds,
)


def _payload(**overrides):
    values = {
        "kind": "recording",
        "recording_id": "r-1",
        "audio_b64": base64.b64encode(b"x" * 2000).decode(),
        "mime": "audio/webm;codecs=opus",
        "duration": 2.5,
        "peak": 0.4,
    }
    values.update(overrides)
    return values


def test_valid_component_recording_is_decoded():
    payload = validate_component_recording(_payload())
    assert isinstance(payload, AudioPayload)
    assert payload.audio_bytes == b"x" * 2000
    assert payload.suffix == ".webm"
    assert payload.recording_id == "r-1"


@pytest.mark.parametrize("overrides", [
    {"audio_b64": ""},
    {"audio_b64": "not base64 !!!"},
    {"duration": 0.2},
    {"mime": "application/pdf"},
    {"audio_b64": base64.b64encode(b"x" * 20).decode(), "duration": 2.0},
])
def test_invalid_component_payloads_are_rejected(overrides):
    with pytest.raises(VoiceInputError):
        validate_component_recording(_payload(**overrides))


def test_oversized_recording_is_rejected():
    big = base64.b64encode(b"x" * 1024).decode()
    with pytest.raises(VoiceInputError):
        validate_component_recording(_payload(audio_b64=big), max_bytes=512)


def test_native_wav_is_accepted_and_duration_read():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 16000)
    data = buffer.getvalue()

    payload = validate_native_recording(_FakeUpload(data, "audio/wav"))

    assert payload.suffix == ".wav"
    assert payload.duration == pytest.approx(1.0, abs=0.01)
    assert wav_duration_seconds(data) == pytest.approx(1.0, abs=0.01)


class _FakeUpload:
    def __init__(self, data: bytes, mime: str) -> None:
        self._data = data
        self.type = mime
        self.name = "recording.wav"

    def getvalue(self) -> bytes:
        return self._data
