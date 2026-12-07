import pytest

import modules.text_to_speech as tts

CRISIS_TEXT = (
    "Please reach out now. India: 112 or AASRA 022 2754 6669 (24/7). "
    "US/Canada: 988. findahelpline.com. This app cannot contact emergency services."
)


def test_sanitizer_strips_markdown_but_keeps_words_and_numbers():
    text = "## Heading\n**Breathe** slowly. [AASRA](https://aasra.info) 022 2754 6669\n- one\n- two\n```code```"
    clean = tts.sanitize_for_speech(text)
    assert "**" not in clean and "##" not in clean and "](" not in clean
    assert "Breathe slowly" in clean
    assert "022 2754 6669" in clean
    assert "AASRA" in clean


def test_crisis_text_is_not_truncated():
    assert tts.sanitize_for_speech(CRISIS_TEXT) == CRISIS_TEXT


def test_speed_maps_to_piper_length_scale(monkeypatch, tmp_path):
    captured = {}
    class FakeVoice:
        def synthesize_wav(self, text, wav_file, syn_config=None, **kwargs):
            captured["length_scale"] = syn_config.length_scale
            wav_file.setframerate(22050); wav_file.setsampwidth(2); wav_file.setnchannels(1)
            wav_file.writeframes(b"\x00\x00" * 100)
    monkeypatch.setattr(tts, "piper_available", lambda: True)
    monkeypatch.setattr(tts, "piper_voice_ready", lambda *a, **k: True)
    monkeypatch.setattr(tts, "_load_piper_voice", lambda *a, **k: FakeVoice())
    result = tts.synthesize_speech("hello", engine="piper", voice_id="piper:en_US-lessac-medium", speed=1.25)
    assert result.engine == "piper:en_US-lessac-medium"
    assert result.mime_type == "audio/wav"
    assert captured["length_scale"] == pytest.approx(0.8)


def test_system_voice_id_forces_system_engine(monkeypatch):
    called = {}
    monkeypatch.setattr(tts, "piper_available", lambda: True)
    monkeypatch.setattr(tts, "_synthesize_system", lambda *a, **k: called.setdefault("system", tts.SynthesisResult(b"wav", engine="pyttsx3-sapi")))
    result = tts.synthesize_speech("hello", voice_id="HKEY_LOCAL_MACHINE\\Voice", engine="auto")
    assert result.engine == "pyttsx3-sapi"
    assert "system" in called


def test_missing_piper_voice_raises_with_preparation_hint(monkeypatch):
    monkeypatch.setattr(tts, "piper_available", lambda: True)
    monkeypatch.setattr(tts, "piper_voice_ready", lambda *a, **k: False)
    with pytest.raises(tts.TextToSpeechError, match="Prepare"):
        tts.synthesize_speech("hello", engine="piper")


def test_auto_piper_failure_falls_back_to_system(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("onnx boom")
    monkeypatch.setattr(tts, "piper_available", lambda: True)
    monkeypatch.setattr(tts, "piper_voice_ready", lambda *a, **k: True)
    monkeypatch.setattr(tts, "_synthesize_piper", broken)
    monkeypatch.setattr(tts, "_synthesize_system", lambda *a, **k: tts.SynthesisResult(b"wav", engine="pyttsx3-sapi"))
    assert tts.synthesize_speech("hello", engine="auto").engine == "pyttsx3-sapi"


def test_prepare_piper_voice_writes_both_files(monkeypatch, tmp_path):
    class FakeResponse:
        content = b"model-bytes"
        def raise_for_status(self): pass
    monkeypatch.setattr(tts.requests, "get", lambda *a, **k: FakeResponse())
    path = tts.prepare_piper_voice("en_US-lessac-medium", base_dir=tmp_path)
    assert path.exists() and path.read_bytes() == b"model-bytes"
    assert (tmp_path / "en_US-lessac-medium.onnx.json").exists()


def test_piper_voice_ready_requires_both_files(tmp_path):
    voice = tts.PIPER_VOICES["en_US-lessac-medium"]
    assert tts.piper_voice_ready("en_US-lessac-medium", base_dir=tmp_path) is False
    (tmp_path / "en_US-lessac-medium.onnx").write_bytes(b"model")
    assert tts.piper_voice_ready("en_US-lessac-medium", base_dir=tmp_path) is False
    (tmp_path / "en_US-lessac-medium.onnx.json").write_text("{}", encoding="utf-8")
    assert tts.piper_voice_ready("en_US-lessac-medium", base_dir=tmp_path) is True


def test_empty_or_blank_text_is_rejected():
    with pytest.raises(tts.TextToSpeechError):
        tts.synthesize_speech("   ")
    with pytest.raises(tts.TextToSpeechError):
        tts.synthesize_speech("```only code```")


def test_explicit_system_engine_skips_piper(monkeypatch):
    monkeypatch.setattr(tts, "_synthesize_system", lambda *a, **k: tts.SynthesisResult(b"wav", engine="pyttsx3-sapi"))
    assert tts.synthesize_speech("hello", engine="system").engine == "pyttsx3-sapi"


def test_list_tts_voices_marks_piper_prepared_state(monkeypatch, tmp_path):
    monkeypatch.setattr(tts, "piper_available", lambda: True)
    monkeypatch.setattr(tts, "piper_voice_ready", lambda name, base_dir=None: name == "en_US-ryan-medium")
    monkeypatch.setattr(tts, "list_voices", lambda: [{"id": "sapi-1", "name": "Test Voice"}])
    voices = tts.list_tts_voices(base_dir=tmp_path)
    ids = {voice["id"]: voice for voice in voices}
    assert ids["piper:en_US-ryan-medium"]["prepared"] is True
    assert ids["piper:en_US-lessac-medium"]["prepared"] is False
    assert ids["sapi-1"]["engine"] == "system"
