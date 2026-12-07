import pytest

import modules.speech_to_text as stt


class FakeSegment:
    def __init__(self, text, avg_logprob=-0.3, no_speech_prob=0.05):
        self.text = text
        self.avg_logprob = avg_logprob
        self.no_speech_prob = no_speech_prob


class FakeInfo:
    def __init__(self, duration=2.0, language="en"):
        self.duration = duration
        self.language = language


class FakeModel:
    def __init__(self, segments=None, info=None, error=None):
        self.segments = segments if segments is not None else [FakeSegment(" hello there ")]
        self.info = info or FakeInfo()
        self.error = error
        self.calls = 0

    def transcribe(self, path, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return iter(self.segments), self.info


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(stt, "_load_model", lambda *a, **k: fake)
    stt._reset_model_cache()
    yield fake
    stt._reset_model_cache()


def test_transcribes_and_reports_confidence(model):
    result = stt.transcribe_audio(b"RIFF fake wav bytes", model_name="base.en", suffix=".wav")
    assert result.text == "hello there"
    assert result.confidence == "high"
    assert result.segment_count == 1
    assert result.avg_logprob == pytest.approx(-0.3)


def test_model_is_loaded_once(model):
    stt.transcribe_audio(b"abc", model_name="base.en")
    stt.transcribe_audio(b"abc", model_name="base.en")
    assert model.calls == 2
    assert stt._MODEL_CACHE  # one cached entry


@pytest.mark.parametrize("segments,info", [
    ([], FakeInfo()),
    ([FakeSegment("hi", no_speech_prob=0.95)], FakeInfo()),
    ([FakeSegment("hi")], FakeInfo(duration=0.2)),
])
def test_empty_silent_or_short_audio_is_rejected(model, segments, info):
    model.segments, model.info = segments, info
    with pytest.raises(stt.SpeechToTextError):
        stt.transcribe_audio(b"abc", model_name="base.en")


def test_low_confidence_is_returned_not_discarded(model):
    model.segments = [FakeSegment("mumbled words", avg_logprob=-1.4)]
    result = stt.transcribe_audio(b"abc", model_name="base.en")
    assert result.text == "mumbled words"
    assert result.confidence == "low"


def test_invalid_input_is_rejected_before_loading(monkeypatch):
    called = []
    monkeypatch.setattr(stt, "_load_model", lambda *a, **k: called.append(1))
    with pytest.raises(stt.SpeechToTextError):
        stt.transcribe_audio(b"", model_name="base.en")
    with pytest.raises(stt.SpeechToTextError):
        stt.transcribe_audio(b"abc", model_name="base.en", suffix=".exe")
    assert called == []


def test_temp_file_is_removed_after_transcription(model, monkeypatch, tmp_path):
    created = []

    def fake_named_tempfile(**kwargs):
        path = tmp_path / "clip.wav"
        created.append(path)
        return open(path, "wb")

    monkeypatch.setattr(stt.tempfile, "NamedTemporaryFile", fake_named_tempfile)

    stt.transcribe_audio(b"abc", model_name="base.en")

    assert created
    assert not created[0].exists()


def test_prepare_model_reports_ready(monkeypatch):
    monkeypatch.setattr(stt, "_get_model", lambda *a, **k: object())
    result = stt.prepare_model("base.en")
    assert result == {
        "model": "base.en",
        "device": "cpu",
        "compute_type": "int8",
        "cached": True,
    }


def test_model_is_cached_checks_the_cache_directory(monkeypatch, tmp_path):
    monkeypatch.setattr(stt, "_hf_cache_root", lambda: tmp_path)
    assert stt.model_is_cached("base.en") is False
    (tmp_path / "models--Systran--faster-whisper-base.en").mkdir()
    assert stt.model_is_cached("base.en") is True


def test_status_reports_cache_state_without_loading(monkeypatch, tmp_path):
    monkeypatch.setattr(stt, "_hf_cache_root", lambda: tmp_path)
    status = stt.stt_status("base.en")
    assert status["model_cached"] is False
    assert status["device"] == "cpu"
    assert status["compute_type"] == "int8"
