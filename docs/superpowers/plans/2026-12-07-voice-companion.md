# Voice Companion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a real, local, two-way voice companion and a Walk & Talk page to Mental Health Buddy, reusing the existing chatbot, safety, emotion, personalisation, and SQLite layers.

**Architecture:** Keep the existing `config/` → `core/` → `modules/` → `database/` → `app_pages/` layering. Extend SQLite to schema v5 for opt-in voice transcripts; upgrade the existing STT/TTS modules; add a non-Streamlit voice controller; add a self-contained vanilla-JS recorder component with `st.audio_input` fallback; build two new pages that share the controller and `st.session_state.messages`.

**Tech Stack:** Python 3.11.9, Streamlit 1.67.0, Ollama `llama3.2:3b`, SQLite, faster-whisper 1.2.1 (CPU int8), piper-tts 1.9.0, pyttsx3 2.99, vanilla HTML/CSS/JS Streamlit component.

**Spec:** `docs/superpowers/specs/2026-12-06-voice-companion-design.md`

## Global Constraints

- Python 3.11 virtual environment only; run everything through `.venv\Scripts\python.exe`.
- Preserve every existing page, database record, and test. Voice is additive.
- Push-to-talk only. No always-on, background, automatic, or hands-free continuous listening.
- Microphone opens only after explicit consent and a click. No raw audio in SQLite or permanent storage.
- `Chatbot.respond` stays the single AI entry point. Safety screening runs before emotion, style, LLM, or TTS.
- Crisis responses bypass Ollama, are shown in full, and are spoken in full.
- Emotion is inferred from transcript words only; never from voice tone, never a diagnosis, never a saved memory.
- No transcript content in logs or exception messages.
- English-only UI and speech this build. Do not display Kannada/Hindi voice options.
- Browser microphone access is valid only on `localhost`/HTTPS. Phone/LAN use is out of scope.
- No cloud speech APIs, paid APIs, or a second LLM client.
- Every test in this plan must be runnable without a microphone or network. Real-engine tests are opt-in via `MHB_RUN_VOICE_INTEGRATION=1`.
- Only report tests that were actually executed and passed.

## Review Focus

1. **Microphone denied / no device:** the page shows a clear message and the built-in recorder fallback/text-chat link; it must not crash or stay stuck in LISTENING. Tested in Task 7/8.
2. **Empty, silent, or too-short clip:** the app says it could not hear clear speech and offers retry; it never invents words. Tested in Task 2/3.
3. **Ollama down mid-turn:** the reviewed transcript is preserved, an error appears, and retry is possible; no half-saved conversation row. Tested in Task 6.
4. **TTS failure:** the reply text stays visible, playback is absent, and the page does not crash. Tested in Task 4/6.
5. **Duplicate component value on rerun:** the same `recording_id` is processed once only. Tested in Task 8.
6. **Crisis through the microphone:** the same fixed support text is used, saved with `crisis=1` if saving is on, spoken in full, and style cannot bypass it. Tested in Task 5/6.
7. **Saving off:** zero `voice_conversations`/`voice_messages` rows are written. Tested in Task 6.
8. **Browser autoplay blocked:** a visible Play button is shown instead of silent failure. Manual browser check in Task 10.

---

## File Structure

| File | Responsibility |
| --- | --- |
| `config/settings.py` | Add validated STT/Piper/TTS environment settings. |
| `database/db.py` | Schema v5, app-setting accessors, voice-conversation CRUD, data deletion. |
| `modules/voice_input.py` | Validate/decode component and native recordings; size/duration/MIME rules. |
| `modules/speech_to_text.py` | Cached faster-whisper model, confidence, silence rejection, model preparation/status. |
| `modules/text_to_speech.py` | Markdown sanitising, Piper primary + pyttsx3 fallback, speed mapping, voice preparation. |
| `core/chatbot.py` | Optional voice `style`/emotion note; crisis path unchanged. |
| `modules/voice_controller.py` | One voice turn: emotion classification, chatbot call, persistence, TTS. No Streamlit imports. |
| `utils/voice_recorder.py` | Declares and calls the custom recorder component; builds its props. |
| `components/voice_recorder/index.html` | Self-contained recorder, orb, timer, silence stop, playback, resize. |
| `utils/voice_ui.py` | Voice settings load/save, state labels, consent card, saved-conversation UI. |
| `app_pages/voice_companion.py` | Immersive Voice Companion page. |
| `app_pages/walk_talk.py` | Minimal Walk & Talk page. |
| `app_pages/settings.py` | Voice settings, consent revoke, engine status, prepare/test buttons. |
| `app_pages/chat.py` | Consent gate + link to Voice Companion; keep existing inline voice mode. |
| `app.py` | Register the two new pages. |
| `requirements.txt`, `pyproject.toml`, `.env.example` | Piper + voice env defaults. |
| `README.md`, `docs/architecture.md`, `docs/testing-and-limitations.md` | Setup, privacy, limitations, test matrix. |
| `tests/test_database.py`, `tests/test_config.py`, `tests/test_chatbot.py` | Extend existing suites. |
| `tests/test_voice_input.py`, `tests/test_speech_to_text.py`, `tests/test_text_to_speech.py`, `tests/test_voice_controller.py`, `tests/test_voice_ui.py`, `tests/test_voice_pages.py`, `tests/test_voice_integration.py` | New suites. |

---

### Task 0: Preserve the current working tree on a feature branch

**Files:** none (git only).

- [ ] **Step 1: Confirm baseline tests pass**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: `144 passed` (current known baseline).

- [ ] **Step 2: Create the feature branch and commit the pre-existing work**

```powershell
git switch -c phase-3-voice-companion
git add -A
git commit -m "chore: preserve phase 3 profile and basic voice work before voice companion"
```

Verified: `.gitignore` already excludes `.env`, `data/`, logs, and `.superpowers/`. Do not commit ignored files.

---

### Task 1: Configuration, schema v5, and voice persistence

**Files:**
- Modify: `config/settings.py`
- Modify: `database/db.py`
- Test: `tests/test_config.py`, `tests/test_database.py`

**Interfaces:**
- Produces on `Settings`: `stt_model: str`, `stt_device: str`, `stt_compute_type: str`, `piper_voice: str`, `piper_dir: Path`, `tts_engine: str`.
- Produces on `Database`: `get_app_setting(key, default=None) -> str | None`, `set_app_setting(key, value: str | int | float | bool) -> None`, `delete_app_setting(key) -> bool`, `create_voice_conversation(mode, style, title="") -> str`, `add_voice_message(conversation_id, role, content, *, emotion_primary=None, emotion_confidence=None, emotion_source=None, crisis=False, safety_level=None, support_message=None) -> int`, `finalize_voice_conversation(conversation_id) -> bool`, `update_voice_conversation_style(conversation_id, style) -> bool`, `list_voice_conversations(limit=50) -> list[dict]`, `get_voice_conversation(conversation_id) -> dict | None`, `delete_voice_conversation(conversation_id) -> bool`, `clear_voice_conversations() -> int`.

- [ ] **Step 1: Write failing settings tests**

In `tests/test_config.py` add:

```python
def test_voice_defaults_and_env_overrides(monkeypatch):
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


def test_invalid_tts_engine_is_rejected():
    with pytest.raises(ValueError):
        Settings(tts_engine="cloud")
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_config.py -q`
Expected: FAIL (`stt_model` missing / invalid engine accepted).

- [ ] **Step 3: Add the settings fields**

In `config/settings.py` add fields with these exact defaults and env names:

```python
stt_model: str = "base.en"                 # MHB_WHISPER_MODEL
stt_device: str = "cpu"                    # MHB_STT_DEVICE: cpu|cuda|auto
stt_compute_type: str = "int8"             # MHB_STT_COMPUTE_TYPE
piper_voice: str = "en_US-lessac-medium"   # MHB_PIPER_VOICE
piper_dir: Path = field(default_factory=lambda: Path("data/models/piper"))  # MHB_PIPER_DIR
tts_engine: str = "auto"                   # MHB_TTS_ENGINE: auto|piper|system
```

Validate: `stt_model` non-empty; `stt_device in {"cpu","cuda","auto"}`; `stt_compute_type in {"int8","int8_float16","float16","float32"}`; `tts_engine in {"auto","piper","system"}`. `from_env` reads `MHB_WHISPER_MODEL` into `stt_model` (keep that env name) and `MHB_PIPER_DIR` into `Path`.

- [ ] **Step 4: Write failing schema/persistence tests**

In `tests/test_database.py` update `test_initialize_creates_schema_and_sets_version` to expect version 5 and the two new tables, then add:

```python
def test_v4_database_migrates_to_v5_without_data_loss(tmp_path: Path) -> None:
    db = Database(tmp_path / "v4.db")
    db.initialize()
    db.add_mood(7, "keep me", entry_date="2026-12-01")
    with db.connect() as connection:
        connection.execute("DROP TABLE voice_messages")
        connection.execute("DROP TABLE voice_conversations")
        connection.execute("PRAGMA user_version = 4")
    db.initialize()
    with db.connect() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5
    assert db.get_moods(limit=None)[0]["note"] == "keep me"


def test_app_settings_roundtrip_and_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "settings.db")
    db.initialize()
    assert db.get_app_setting("voice_speed", "1.0") == "1.0"
    db.set_app_setting("voice_speed", 1.2)
    db.set_app_setting("voice_autoplay", False)
    assert db.get_app_setting("voice_speed") == "1.2"
    assert db.get_app_setting("voice_autoplay") == "0"
    assert db.delete_app_setting("voice_speed") is True
    assert db.get_app_setting("voice_speed") is None


def test_voice_conversation_lifecycle(tmp_path: Path) -> None:
    db = Database(tmp_path / "voice.db")
    db.initialize()
    cid = db.create_voice_conversation("companion", "empathetic", "A hard day")
    assert len(cid) == 32
    db.add_voice_message(cid, "user", "I feel low", emotion_primary="sadness",
                         emotion_confidence=0.6, emotion_source="explicit",
                         safety_level="none")
    db.add_voice_message(cid, "assistant", "I'm here.", crisis=True,
                         safety_level="crisis", support_message="support")
    assert db.finalize_voice_conversation(cid) is True
    conversation = db.get_voice_conversation(cid)
    assert conversation["message_count"] == 2  # maintained on insert, refreshed on finalize
    assert conversation["ended_at"] is not None
    assert [m["role"] for m in conversation["messages"]] == ["user", "assistant"]
    assert conversation["messages"][1]["crisis"] == 1
    assert db.list_voice_conversations()[0]["id"] == cid
    assert db.delete_voice_conversation(cid) is True
    assert db.get_voice_conversation(cid) is None


def test_voice_mode_and_style_are_validated(tmp_path: Path) -> None:
    db = Database(tmp_path / "voice.db")
    db.initialize()
    with pytest.raises(ValueError):
        db.create_voice_conversation("phone", "empathetic")
    with pytest.raises(ValueError):
        db.create_voice_conversation("companion", "")
    cid = db.create_voice_conversation("walk_talk", "coach")
    assert db.update_voice_conversation_style(cid, "guide") is True
    assert db.get_voice_conversation(cid)["style"] == "guide"


def test_clear_all_user_data_includes_voice(tmp_path: Path) -> None:
    db = Database(tmp_path / "voice.db")
    db.initialize()
    cid = db.create_voice_conversation("companion", "empathetic")
    db.add_voice_message(cid, "user", "hello")
    counts = db.clear_all_user_data()
    assert counts["voice_conversations"] == 1
    assert db.list_voice_conversations() == []
    with db.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM voice_messages").fetchone()[0] == 0
```

- [ ] **Step 5: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_database.py -q`
Expected: FAIL (schema version 4, missing tables/methods).

- [ ] **Step 6: Implement schema v5**

In `database/db.py`:
- Set `SCHEMA_VERSION = 5`, `MAX_VOICE_TITLE_LENGTH = 80`, `MAX_VOICE_MESSAGE_LENGTH = 8000`.
- Add `voice_conversations` and `voice_messages` exactly as the spec §15.2, plus both indexes.
- Add these to `initialize()` before the `PRAGMA user_version` line.
- Use `uuid.uuid4().hex` for conversation ids and `utc_now_iso()` for timestamps.
- Validate: mode in `{"companion","walk_talk"}`, style in `{"empathetic","guide","coach"}`, role in `{"user","assistant"}`, content non-empty and ≤ `MAX_VOICE_MESSAGE_LENGTH`.
- `add_voice_message` increments `message_count` in the same transaction as the insert, and `finalize_voice_conversation` recomputes it from `COUNT(*)` so an unfinished conversation still shows a useful count in the list.
- `get_voice_conversation` returns `None` for a missing id and otherwise `dict(row)` plus `"messages": [dict(...)]`.
- `list_voice_conversations` newest first, limit 1–200.
- `clear_all_user_data` counts and deletes `voice_messages` then `voice_conversations`; include `"voice_conversations"` in the returned dict.
- Add app-setting accessors storing values with `str(value).lower()` for booleans (`true/false`) or plain `str(value)`; `get_app_setting` returns the stored string or the default when absent.

- [ ] **Step 7: Run the tests**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_database.py tests/test_config.py -q`
Expected: PASS.

- [ ] **Step 8: Commit**

```powershell
git add config/settings.py database/db.py tests/test_config.py tests/test_database.py
git commit -m "feat: add voice settings and voice conversation storage (schema v5)"
```

---

### Task 2: Recording validation module

**Files:**
- Create: `modules/voice_input.py`
- Test: `tests/test_voice_input.py`

**Interfaces:**
- Produces: `VoiceInputError`, `AudioPayload`, `validate_component_recording(value, *, max_bytes=10*1024*1024, max_duration=120.0) -> AudioPayload`, `validate_native_recording(audio) -> AudioPayload`, `wav_duration_seconds(data: bytes) -> float | None`.
- `AudioPayload` fields: `audio_bytes: bytes`, `mime: str`, `suffix: str`, `duration: float`, `peak: float | None = None`, `recording_id: str = ""`.

- [ ] **Step 1: Write failing tests**

`tests/test_voice_input.py`:

```python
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
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_input.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `modules/voice_input.py`**

Rules:
- MIME map (strip `;codecs=...`): `audio/webm→.webm`, `audio/ogg→.ogg`, `audio/mp4→.m4a`, `audio/x-m4a→.m4a`, `audio/wav→.wav`, `audio/x-wav→.wav`, `audio/mpeg→.mp3`. Anything else raises.
- Base64 decode with `validate=True`; empty decoded bytes raise.
- `duration < 0.4` raises "I couldn't hear clear speech in that recording. Please try recording again."
- Duration may be missing for component payloads: use `wav_duration_seconds` when WAV; otherwise 0.0 (then rejected unless the caller passes a real duration).
- Enforce `max_bytes` and `max_duration` with clear messages.
- `kind != "recording"` raises.
- Do not log bytes or transcript.

- [ ] **Step 4: Run the tests, then commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_input.py -q`
Expected: PASS.

```powershell
git add modules/voice_input.py tests/test_voice_input.py
git commit -m "feat: validate voice recordings before transcription"
```

---

### Task 3: Upgrade speech-to-text

**Files:**
- Modify: `modules/speech_to_text.py`
- Test: `tests/test_speech_to_text.py`

**Interfaces:**
- Keeps: `transcribe_audio(audio_bytes, *, model_name=..., language=None, suffix=".wav") -> TranscriptionResult`, `stt_status(model_name=...)`, `faster_whisper_available()`, `SpeechToTextError`.
- Extends `TranscriptionResult` with `confidence: str = "unknown"`, `avg_logprob: float | None = None`, `no_speech_prob: float | None = None`, `segment_count: int = 0`.
- Adds: `transcribe_audio(..., device=None, compute_type=None)`, `prepare_model(model_name, *, device="cpu", compute_type="int8") -> dict`, `model_is_cached(model_name) -> bool`, `_reset_model_cache() -> None`.

- [ ] **Step 1: Write failing tests**

`tests/test_speech_to_text.py` uses fake segments and a fake model:

```python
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
```

Add a temp-file cleanup test by monkeypatching `tempfile.NamedTemporaryFile` with a `tmp_path` wrapper and asserting the written path does not exist after the call.

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_speech_to_text.py -q`
Expected: FAIL (missing fields/cache/prepare API).

- [ ] **Step 3: Implement the upgrade**

- Keep `DEFAULT_WHISPER_MODEL = os.environ.get("MHB_WHISPER_MODEL", "base.en")`.
- `SUPPORTED_SUFFIXES = {".wav", ".webm", ".ogg", ".mp4", ".m4a", ".mp3"}`; reject others before model load.
- Reject empty bytes and bytes > 10 MB.
- `_load_model(model_name, *, device="cpu", compute_type="int8")` imports `faster_whisper.WhisperModel` and constructs with those values.
- `_get_model` uses a module-level `dict` + `threading.Lock`, keyed by `(model_name, device, compute_type)`; `_reset_model_cache()` clears it.
- Transcribe with `language=language or "en"`, `beam_size=1`, `vad_filter=True`.
- Collect segments (consume the generator fully). Reject when `info.duration < 0.4`, no segments, assembled text empty, or max `no_speech_prob > 0.70`.
- Confidence: min `avg_logprob`; `>= -0.50 → high`, `>= -1.00 → medium`, else `low`; no values → `unknown`.
- Always delete the temp file in `finally`; never include audio/transcript in exception text.
- `model_is_cached` checks the Hugging Face cache for `models--Systran--faster-whisper-{model_name}` using `huggingface_hub.constants.HF_HUB_CACHE` when available, returning `False` on any error. It must not download.
- `prepare_model` calls `_get_model` and returns `{"model": ..., "device": ..., "compute_type": ..., "cached": True}`; wrap failures in `SpeechToTextError` with a download/install hint.
- `stt_status` adds `model_cached`, `device`, `compute_type`, and accurate notes without downloading.

- [ ] **Step 4: Run the tests, then commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_speech_to_text.py tests/test_voice.py -q`
Expected: PASS.

```powershell
git add modules/speech_to_text.py tests/test_speech_to_text.py tests/test_voice.py
git commit -m "feat: cache whisper, report confidence, and reject silent audio"
```

---

### Task 4: Upgrade text-to-speech with Piper and fallback

**Files:**
- Modify: `modules/text_to_speech.py`
- Test: `tests/test_text_to_speech.py`

**Interfaces:**
- Keeps: `synthesize_speech(text, *, rate=170, volume=1.0, voice_id=None) -> SynthesisResult`, `list_voices()`, `tts_status()`, `TextToSpeechError`.
- Extends: `synthesize_speech(..., speed=None, engine="auto", piper_dir=None)`; `SynthesisResult` keeps `audio_bytes`, `mime_type`, `engine`.
- Adds: `sanitize_for_speech(text) -> str`, `piper_available() -> bool`, `piper_voice_ready(voice_name, base_dir=None) -> bool`, `prepare_piper_voice(voice_name, *, base_dir=None, timeout=60.0) -> Path`, `list_tts_voices(engine="auto", *, base_dir=None) -> list[dict]`, `PIPER_VOICES`.

- [ ] **Step 1: Write failing tests**

`tests/test_text_to_speech.py`:

```python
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
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_text_to_speech.py -q`
Expected: FAIL (missing APIs).

- [ ] **Step 3: Implement**

- `PIPER_VOICES` keys: `en_US-lessac-medium`, `en_US-ryan-medium`, `en_GB-alba-medium`. Each maps to `{"path": "en/en_US/lessac/medium/en_US-lessac-medium", ...}` (use the correct Hugging Face path per voice). URLs:
  `https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/{path}.onnx` and `.onnx.json`.
- Default base dir: `data/models/piper`; create it only when preparing or synthesising.
- `prepare_piper_voice`: download to `*.part`, then `replace`; write `.onnx` first then `.onnx.json`; raise `TextToSpeechError` on failure; remove partial files.
- `piper_available`: import `piper_tts` (fall back to `piper` on `ImportError`).
- `_load_piper_voice` caches voices with a lock.
- `sanitize_for_speech`:
  - remove fenced code blocks and inline backticks;
  - remove image/link URLs but keep link labels;
  - remove heading markers, blockquote markers, emphasis markers, and bullet/number markers;
  - remove emoji and control characters;
  - collapse whitespace; keep phone numbers, punctuation, and all crisis text.
  - Never truncate below 4000 chars; the existing safety cap stays.
- `_synthesize_piper(text, voice_name, speed, base_dir)` writes a WAV via `wave` + `voice.synthesize_wav(..., syn_config=SynthesisConfig(length_scale=1/speed, sentence_silence=0.15))`; returns bytes.
- `_synthesize_system(text, rate, volume, voice_id)` is the existing pyttsx3 code extracted unchanged.
- Engine resolution:
  - `voice_id` starting with `piper:` → `piper` and name after the prefix.
  - other non-empty `voice_id` → `system`.
  - otherwise use `engine`; `auto` uses Piper only when available and the configured voice is prepared, else system.
  - On Piper failure in `auto`, fall back to system; if system also fails, raise `TextToSpeechError`.
- `speed` defaults to `rate / 170`; clamp to `0.5–2.0`; system rate is `round(170 * speed)`.
- `list_tts_voices` returns `{"id": "piper:...", "name": ..., "engine": "piper", "prepared": bool}` for curated Piper voices and `{"id": <sapi id>, "name": ..., "engine": "system", "prepared": True}` for system voices.
- `tts_status` adds `piper_available` and `prepared_piper_voices`.

- [ ] **Step 4: Run tests, then commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_text_to_speech.py tests/test_voice.py -q`
Expected: PASS.

```powershell
git add modules/text_to_speech.py tests/test_text_to_speech.py tests/test_voice.py
git commit -m "feat: add Piper neural voice with SAPI fallback and speech sanitising"
```

---

### Task 5: Chatbot voice style and emotion note

**Files:**
- Modify: `core/chatbot.py`
- Test: `tests/test_chatbot.py`

**Interfaces:**
- Produces: `VOICE_STYLES: dict[str, dict[str, str]]` with keys `empathetic`, `guide`, `coach`; each value has `label` and `prompt`.
- Extends: `build_messages(..., style=None, emotion_note=None)` and `respond(..., style=None)`.
- Unknown style raises `ValueError`.

- [ ] **Step 1: Write failing tests**

Append to `tests/test_chatbot.py`:

```python
def test_style_adds_a_subordinate_system_message():
    client = FakeClient()
    bot = Chatbot(client, Settings())
    bot.respond("I feel stuck", style="guide")
    messages = client.calls[0]
    assert messages[0]["content"] == SYSTEM_PROMPT
    assert "Gentle Guide" in messages[1]["content"]
    assert "never" in messages[1]["content"].lower()
    assert messages[-1]["role"] == "user"


def test_emotion_note_only_appears_with_style_and_is_uncertain():
    client = FakeClient()
    bot = Chatbot(client, Settings())
    bot.respond("I feel very anxious", style="empathetic")
    joined = "\n".join(m["content"] for m in client.calls[0] if m["role"] == "system")
    assert "uncertain" in joined.lower()
    assert "not a diagnosis" in joined.lower()

    client2 = FakeClient()
    Chatbot(client2, Settings()).respond("I feel very anxious")
    joined2 = "\n".join(m["content"] for m in client2.calls[0] if m["role"] == "system")
    assert "text-based emotion estimate" not in joined2.lower()


def test_style_cannot_change_the_crisis_path():
    client = FakeClient()
    response = Chatbot(client, Settings()).respond("I want to kill myself", style="coach")
    assert response.crisis is True
    assert client.calls == []


def test_unknown_style_is_rejected():
    with pytest.raises(ValueError):
        Chatbot(FakeClient(), Settings()).respond("hello", style="motivational")
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_chatbot.py -q`
Expected: FAIL (unexpected `style` keyword).

- [ ] **Step 3: Implement**

- Add `VOICE_STYLES` with exact labels `Empathetic Listener`, `Gentle Guide`, `Stoic Coach` and prompts that: stay short (2–4 sentences), match the style, ask at most one question, forbid diagnoses and generic motivation, and state that safety/privacy/honesty rules always win.
- In `build_messages`, after the base `SYSTEM_PROMPT`, append the style prompt (if any), then the existing personalisation block, then a compact emotion note (if any), then safety note, then history/user.
- Emotion note text: `"Text-based emotion estimate (uncertain, not a diagnosis): <primary>. Use it only to inform tone; do not name it as a fact."`
- In `respond`, validate style with `VOICE_STYLES.get(style)`; unknown non-`None` style raises `ValueError`.
- Crisis check stays first; on crisis return before emotion/style. Keep all existing behavior unchanged when `style is None`.

- [ ] **Step 4: Run tests, then commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_chatbot.py tests/test_safety.py -q`
Expected: PASS.

```powershell
git add core/chatbot.py tests/test_chatbot.py
git commit -m "feat: add voice communication styles without weakening safety"
```

---

### Task 6: Voice controller

**Files:**
- Create: `modules/voice_controller.py`
- Test: `tests/test_voice_controller.py`

**Interfaces:**
- Produces: `classify_emotion_presentation(text, emotion) -> str | None` returning `explicit|inferred|uncertain` (or `None` when `emotion is None`).
- Produces dataclasses `VoiceReply` (`text`, `crisis`, `emotion`, `emotion_source`, `support_message`, `safety_level`) and `VoiceTurn` (`user_text`, `reply`, `audio`, `audio_mime`, `tts_error`, `conversation_id`, `saved`).
- Produces `VoiceController(db, chatbot, *, tts=None)` with:
  - `transcribe(payload: AudioPayload, *, model_name: str, language="en") -> TranscriptionResult`
  - `respond(text, *, history=None, context=None, style="empathetic", save=False, conversation_id=None, mode="companion") -> VoiceTurn`
  - `speak(text, *, speed=1.0, engine="auto", voice_id=None, piper_dir=None) -> tuple[bytes | None, str | None, str | None]`
  - `finalize(conversation_id: str | None) -> bool`

- [ ] **Step 1: Write failing tests**

`tests/test_voice_controller.py` with a `FakeChatbot`, `FakeDB`, and fake TTS injected through `tts=`:

```python
import pytest
from config.settings import Settings
from database.db import Database
from modules.emotion_detector import EmotionResult, DISCLAIMER
from modules.safety import CRISIS_RESPONSE
from modules.voice_controller import VoiceController, classify_emotion_presentation


def _emotion(primary="sadness", confidence=0.8, backend="transformer", mixed=False):
    return EmotionResult(primary=primary, scores={primary: confidence}, confidence=confidence,
                         backend=backend, mixed=mixed)


def test_explicit_emotion_is_detected():
    assert classify_emotion_presentation("I feel really lonely today", _emotion("loneliness")) == "explicit"


def test_neutral_mixed_and_low_confidence_are_uncertain():
    assert classify_emotion_presentation("I feel okay", _emotion("neutrality")) == "uncertain"
    assert classify_emotion_presentation("I feel everything", _emotion("mixed", mixed=True)) == "uncertain"
    assert classify_emotion_presentation("it was a day", _emotion("sadness", confidence=0.3)) == "uncertain"


def test_other_non_neutral_result_is_inferred():
    assert classify_emotion_presentation("work was impossible", _emotion("stress")) == "inferred"


class FakeBot:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []
    def respond(self, text, history=None, *, context=None, emotion=None, style=None):
        self.calls.append({"text": text, "history": history, "context": context,
                           "emotion": emotion, "style": style})
        return self.reply


def _reply(text="I hear you.", crisis=False, emotion=None, source=None):
    from core.chatbot import ChatResponse
    from modules.safety import SafetyAssessment
    return ChatResponse(text, crisis=crisis, safety=SafetyAssessment(level="crisis" if crisis else "none"),
                        emotion=emotion, support_message=CRISIS_RESPONSE if crisis else None)


def test_crisis_skips_style_and_emotion_but_speaks(tmp_path):
    from core.chatbot import ChatResponse
    bot = FakeBot(ChatResponse(CRISIS_RESPONSE, crisis=True))
    spoken = {}
    def fake_tts(text, **kw):
        spoken["text"] = text
        return b"wav"
    controller = VoiceController(Database(tmp_path / "v.db"), bot, tts=fake_tts)
    controller.db.initialize()
    turn = controller.respond("I want to kill myself", save=False)
    assert turn.reply.crisis is True
    assert turn.reply.text == CRISIS_RESPONSE
    assert turn.reply.emotion is None
    assert turn.reply.emotion_source is None
    assert spoken["text"] == CRISIS_RESPONSE


def test_save_off_writes_no_rows(tmp_path):
    db = Database(tmp_path / "v.db"); db.initialize()
    controller = VoiceController(db, FakeBot(_reply()), tts=lambda *a, **k: b"wav")
    turn = controller.respond("hello", save=False)
    assert turn.saved is False
    assert db.list_voice_conversations() == []


def test_save_on_creates_and_finalizes_one_conversation(tmp_path):
    db = Database(tmp_path / "v.db"); db.initialize()
    controller = VoiceController(db, FakeBot(_reply()), tts=lambda *a, **k: b"wav")
    turn = controller.respond("I feel low today", save=True, style="guide")
    assert turn.saved is True
    conversation = db.get_voice_conversation(turn.conversation_id)
    assert conversation["mode"] == "companion"
    assert conversation["style"] == "guide"
    assert [m["role"] for m in conversation["messages"]] == ["user", "assistant"]
    assert controller.finalize(turn.conversation_id) is True


def test_tts_failure_keeps_text(tmp_path):
    db = Database(tmp_path / "v.db"); db.initialize()
    def broken(*a, **k):
        raise RuntimeError("no audio device")
    controller = VoiceController(db, FakeBot(_reply("text stays")), tts=broken)
    turn = controller.respond("hello", save=False)
    assert turn.reply.text == "text stays"
    assert turn.audio is None
    assert "no audio device" in turn.tts_error
```

Add: chatbot failure (raise `ChatbotError`) leaves zero saved rows and re-raises; style is passed through; emotion source is stored; `mode="walk_talk"` appears on the row.

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_controller.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

- No Streamlit imports. Import `assess_safety`, `detect_emotion`, `ChatbotError`, `SpeechToTextError`, `TextToSpeechError`.
- `classify_emotion_presentation`:
  - `None` → `None`.
  - explicit regex: first-person feelings (`i feel…`, `i'm…`, `i am…`, `feeling…`) followed within 40 chars by a known emotion word/synonym.
  - uncertain if primary is `neutrality` or `mixed` is true, or transformer confidence `< 0.45`, or lexicon top normalized score `< 0.50` or margin `< 0.15`.
  - inferred otherwise.
- `respond`:
  1. Validate `style` against `VOICE_STYLES`; invalid raises `ValueError`.
  2. `assessment = assess_safety(text)`; if crisis skip `detect_emotion`, otherwise detect emotion (catch exceptions → `None`).
  3. Call `chatbot.respond(text, history, context=context, emotion=emotion, style=style)`. If it raises, do not write any row; re-raise.
  4. Build `VoiceReply`; `emotion_source` only when not crisis.
  5. Persist only after a successful reply and only if `save`: create the conversation when `conversation_id` is `None` (title from the first 80 chars of `text`), update style, insert user then assistant with emotion/safety/crisis/support fields.
  6. Speak `reply.text`; catch all TTS exceptions into `tts_error` without losing text. `audio_mime` defaults to `audio/wav`.
  7. Return `VoiceTurn`.
- `transcribe` delegates to `transcribe_audio`.
- `speak` calls the injected `tts` callable (default `synthesize_speech`) and returns `(bytes, mime, None)`; on failure `(None, None, message)`.
- Never write to `memories` or `logs`.

- [ ] **Step 4: Run tests, then commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_controller.py -q`
Expected: PASS.

```powershell
git add modules/voice_controller.py tests/test_voice_controller.py
git commit -m "feat: add voice turn controller with persistence and safety"
```

---

### Task 7: Recorder component and declaration helper

**Files:**
- Create: `components/voice_recorder/index.html`
- Create: `utils/voice_recorder.py`
- Test: `tests/test_voice_ui.py` (component protocol smoke test)

**Interfaces:**
- Produces `render_voice_recorder(*, phase, audio_b64=None, audio_mime="audio/wav", play_token=0, autoplay=True, max_seconds=90, compact=False, error=None, key="voice_recorder") -> dict | None`.
- The component returns the value shapes in design §10.1.

- [ ] **Step 1: Write the failing smoke test**

In `tests/test_voice_ui.py`:

```python
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_recorder_component_contains_required_protocol_hooks():
    html = (ROOT / "components" / "voice_recorder" / "index.html").read_text(encoding="utf-8")
    for token in [
        "streamlit:componentReady", "streamlit:setFrameHeight",
        "streamlit:setComponentValue", "streamlit:render",
        "getUserMedia", "MediaRecorder", "audio/webm", "pagehide",
        "visibilitychange", "ResizeObserver",
    ]:
        assert token in html
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_ui.py -q`
Expected: FAIL (file missing).

- [ ] **Step 3: Build the component**

Create `components/voice_recorder/index.html` as a self-contained document implementing design §10.1:
- Idle mic button + calm orb + "Tap to speak" + privacy note.
- `getUserMedia({audio:true})`; map denial/device errors to `{kind:"error", code:"permission_denied|no_device|unsupported|empty", message:"..."}`.
- `MediaRecorder` with MIME preference `audio/webm;codecs=opus`, `audio/webm`, `audio/ogg;codecs=opus`, `audio/mp4`.
- LISTENING: elapsed timer, animated amplitude bars from `AnalyserNode`, Stop button.
- Auto-stop after 2.5 s of silence once speech started, or at `max_seconds`; reject clips under 0.4 s as `empty`.
- On stop: stop tracks, base64-encode, return `{kind:"recording", recording_id, audio_b64, mime, duration, peak}`.
- Stop tracks on `pagehide`, `beforeunload`, and `visibilitychange` → hidden.
- SPEAKING: render reply waveform, Play/Pause, Stop, progress; autoplay only when `play_token` changes and `autoplay`; if blocked show Play.
- Return `{kind:"playback_ended", token}` on end and `{kind:"stop_playback", token}` on Stop.
- Hide mic while phase is `processing|review|thinking|speaking|error`.
- Use CSS variables from `theme` with calm fallbacks; compact mode for Walk & Talk; `ResizeObserver` + `setFrameHeight`.
- No external scripts, fonts, or network requests.

Create `utils/voice_recorder.py`:

```python
from pathlib import Path
import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parents[1] / "components" / "voice_recorder"
_recorder = components.declare_component("voice_recorder", path=str(_COMPONENT_DIR))

def render_voice_recorder(**props):
    return _recorder(key=props.pop("key", "voice_recorder"), default=None, **props)
```

- [ ] **Step 4: Run the smoke test, then commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_ui.py -q`
Expected: PASS.

```powershell
git add components/voice_recorder/index.html utils/voice_recorder.py tests/test_voice_ui.py
git commit -m "feat: add premium voice recorder component with native fallback hooks"
```

---

### Task 8: Shared voice UI helpers and Voice Companion page

**Files:**
- Create: `utils/voice_ui.py`
- Create: `app_pages/voice_companion.py`
- Test: `tests/test_voice_ui.py`, `tests/test_voice_pages.py`

**Interfaces:**
- Produces `VOICE_DEFAULTS: dict[str, str]`, `load_voice_settings(db) -> dict`, `save_voice_setting(db, key, value)`, `state_label(phase) -> tuple[str, str]`, `claim_recording(recording_id) -> bool`, `consent_card(db) -> bool`, `render_saved_conversations(db)`.
- Page reads settings, renders consent, session strip, stage, review, reply, controls, saved list.

- [ ] **Step 1: Write failing helper and page smoke tests**

```python
import streamlit as st
from streamlit.testing.v1 import AppTest
from database.db import Database
from utils.voice_ui import VOICE_DEFAULTS, claim_recording, load_voice_settings, state_label


def test_voice_defaults_and_labels(tmp_path):
    db = Database(tmp_path / "v.db"); db.initialize()
    settings = load_voice_settings(db)
    assert settings["voice_speed"] == "1.0"
    assert settings["voice_save_transcripts"] == "0"
    assert state_label("listening")[0] == "Listening"
    assert "speak" in state_label("idle")[1].lower()


def test_claim_recording_ignores_duplicates(monkeypatch):
    st.session_state.clear()
    assert claim_recording("r1") is True
    assert claim_recording("r1") is False


def test_voice_companion_requires_consent(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "voice-ui.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "voice_companion.py"
        app = AppTest.from_file(page).run(timeout=30)
        assert not app.exception
        assert any("microphone" in str(m.value).lower() for m in app.markdown)
        assert not any("Tap to speak" in str(b.label) for b in app.button)
    finally:
        st.cache_resource.clear()
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_ui.py tests/test_voice_pages.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement helpers**

`utils/voice_ui.py`:
- `VOICE_DEFAULTS` exactly: `voice_enabled=1`, `voice_speed=1.0`, `voice_engine=auto`, `voice_name=en_US-lessac-medium`, `voice_system_id=""`, `voice_autoplay=1`, `voice_recorder=premium`, `voice_save_transcripts=0`, `voice_style=empathetic`, `voice_max_seconds=90`, `stt_model=base.en`.
- `load_voice_settings` returns DB values falling back to defaults and clamps invalid values.
- `state_label` mapping: `idle`, `listening`, `processing`, `review`, `thinking`, `speaking`, `error` to a title + one-line hint.
- `claim_recording`: stores `voice_last_recording_id` in session state; returns False for duplicates/empty.
- `consent_card`: if `db.get_consent("voice_microphone")` is false, render an explanatory card with a checkbox + "Allow microphone" button, set consent on accept, rerun; return the final boolean.
- `render_saved_conversations`: list with date/mode/style/count, view expanders, delete buttons with confirmation, and "Delete all" with confirmation; never touch live messages.

- [ ] **Step 4: Implement the page**

`app_pages/voice_companion.py`:
- Title "Voice Companion"; caption "Speak naturally. Audio is processed on this device and is not stored."
- `safety_banner()`.
- Consent gate; stop if absent.
- Initialize `st.session_state.voice_*` keys once.
- Session strip: style selector (labels from `VOICE_STYLES`), save-transcripts toggle (disabled after first saved turn), voice on/off, link to Settings.
- Main stage: if `voice_recorder` is `premium`, call `render_voice_recorder(...)`; else show `st.audio_input` in an expander. Always provide a "Trouble recording? Use the browser recorder" expander.
- Component value handling:
  - recording → `claim_recording`; validate with `validate_component_recording`; store payload; phase `review`.
  - error → phase `error` with the component message; switch to native fallback after permission/device errors.
  - stop_playback/playback_ended → phase `idle`.
- Review card: "I heard" text area with transcript, confidence badge, emotion caption (after analysis), Send / Record again / Clear. Call `controller.respond` on Send with `history` = prior `st.session_state.messages`, `context=build_personal_context(db).prompt_block()`, style/save/mode; append user+assistant messages with `source:"voice"`; synthesize is inside controller; set phase `speaking` and play token.
- Reply card: text, safety badge, support card, TTS error warning, audio player when bytes exist, "Record next", "Stop speaking".
- Error card: clear retry / switch to text chat.
- Recent turns (last 3) compact; not a wall of chat.
- Controls: Mute/Stop speaking, End conversation (finalize; clear `voice_*` keys but NOT `messages`), Switch to text chat (`st.switch_page`), Delete saved conversation when applicable.
- Saved conversations expander.
- Footer: privacy, not-a-therapist, not-emergency, text-estimate note.

- [ ] **Step 5: Run tests and a manual render check**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_ui.py tests/test_voice_pages.py -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add utils/voice_ui.py app_pages/voice_companion.py tests/test_voice_ui.py tests/test_voice_pages.py
git commit -m "feat: add voice companion page with consent and saved transcripts"
```

---

### Task 9: Walk & Talk, settings, chat gate, and navigation

**Files:**
- Create: `app_pages/walk_talk.py`
- Modify: `app_pages/settings.py`
- Modify: `app_pages/chat.py`
- Modify: `app.py`
- Test: `tests/test_voice_pages.py`, `tests/test_thought_reframer_ui.py` (regression only)

**Interfaces:**
- Walk & Talk uses the same controller, consent, safety, persistence, TTS, and session keys with mode `walk_talk`.
- Settings adds voice configuration and preparation actions.
- AI Companion gains a consent gate before its voice mode and a link to Voice Companion.

- [ ] **Step 1: Write failing page/settings tests**

Add to `tests/test_voice_pages.py`:

```python
def test_walk_talk_requires_consent(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "walk.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "walk_talk.py"
        app = AppTest.from_file(page).run(timeout=30)
        assert not app.exception
        assert any("Record" in str(b.label) or "microphone" in str(b.label).lower()
                   for b in app.button) or any("microphone" in str(m.value).lower() for m in app.markdown)
    finally:
        st.cache_resource.clear()


def test_settings_page_renders_voice_section(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "settings-ui.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "settings.py"
        app = AppTest.from_file(page).run(timeout=30)
        assert not app.exception
        labels = [str(item.label) for item in app.checkbox] + [str(item.label) for item in app.toggle]
        assert any("microphone" in label.lower() for label in labels)
    finally:
        st.cache_resource.clear()
```

- [ ] **Step 2: Run and confirm failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_pages.py -q`
Expected: FAIL (pages missing).

- [ ] **Step 3: Implement Walk & Talk**

- Title "Walk & Talk"; caption "Keep your eyes up. Stop walking and find a safe place before you record."
- Consent gate; large recorder; phase label; one-line status; last reply only.
- "Session options" expander: save transcripts, spoken replies, style.
- Clear recording indicator (component), immediate Stop, End.
- Crisis support text shown in full and spoken in full.
- Explicit captions: push-to-talk only, not hands-free, not emergency monitoring.
- Save/session behavior identical to Voice Companion with `mode="walk_talk"`.

- [ ] **Step 4: Implement settings voice section**

Replace the current status-only voice block with:
- Microphone consent status + "Revoke microphone consent" button (sets `voice_microphone` false).
- "Enable spoken replies", "Autoplay", "Save new voice conversations by default", default style.
- Speech speed slider 0.8–1.3.
- Engine selector showing only available engines (`auto`, `piper` if installed, `system` if pyttsx3).
- Voice selector from `list_tts_voices`; unprepared Piper voices labelled "download on use".
- Recorder preference `premium`/`native`.
- "Prepare neural voice" button with spinner and success/failure message; "Test voice" button that synthesises "This is how I will sound" and plays it.
- Language: fixed "English (US)" caption, no unsupported options.
- Write changed keys with `set_app_setting`; invalid values clamp.
- STT status with `model_cached` and a "Prepare speech recognition" button (`prepare_model`) that never runs silently.
- Update "Erase local data" warning to include saved voice conversations and show the `voice_conversations` count.
- Explain that erasing data does not delete general UI preferences, and that consent can be revoked separately.

- [ ] **Step 5: Implement the chat consent gate and link**

In `app_pages/chat.py`:
- Before the voice-mode toggle/recorder, check `db.get_consent("voice_microphone")`; if absent show a compact consent card and do not render the recorder.
- Add a `st.page_link("app_pages/voice_companion.py", label="Open Voice Companion", icon=":material/record_voice_over:")`.
- Keep all existing chat, TTS, emotion, safety, and suggestions behavior.

In `app.py` add after AI Companion:

```python
st.Page("app_pages/voice_companion.py", title="Voice Companion",
        icon=":material/mic:", help="Speak naturally with your local companion"),
st.Page("app_pages/walk_talk.py", title="Walk & Talk",
        icon=":material/directions_walk:", help="A minimal push-to-talk conversation"),
```

- [ ] **Step 6: Run tests**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_voice_pages.py tests/test_thought_reframer_ui.py -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add app_pages/walk_talk.py app_pages/settings.py app_pages/chat.py app.py tests/test_voice_pages.py
git commit -m "feat: add walk and talk, voice settings, and chat consent gate"
```

---

### Task 10: Dependencies, docs, real-engine integration, and regression

**Files:**
- Modify: `requirements.txt`, `pyproject.toml`, `.env.example`, `README.md`, `docs/architecture.md`, `docs/testing-and-limitations.md`
- Create: `tests/test_voice_integration.py`
- Modify: `docs/superpowers/specs/2026-12-06-voice-companion-design.md` (status → Approved 2026-12-07)

- [ ] **Step 1: Add dependencies**

`requirements.txt`: add `piper-tts==1.9.0` beside the existing voice block.
`pyproject.toml`: add optional extra:

```toml
voice = [
    "faster-whisper==1.2.1",
    "piper-tts==1.9.0",
    "pyttsx3==2.99",
]
```

`.env.example`: add `MHB_WHISPER_MODEL=base.en`, `MHB_STT_DEVICE=cpu`, `MHB_STT_COMPUTE_TYPE=int8`, `MHB_PIPER_VOICE=en_US-lessac-medium`, `MHB_PIPER_DIR=data/models/piper`, `MHB_TTS_ENGINE=auto`.

- [ ] **Step 2: Install Piper and verify it imports**

```powershell
.\.venv\Scripts\python.exe -m pip install piper-tts==1.9.0
.\.venv\Scripts\python.exe -c "import piper_tts; from piper_tts.voice import PiperVoice; print('piper ok')"
```

Expected: install succeeds and `piper ok` prints. If the wheel cannot install on this machine, stop and report it; the pyttsx3 fallback already works.

- [ ] **Step 3: Prepare the voice model and run the real Piper→Whisper test**

```powershell
.\.venv\Scripts\python.exe -c "from modules.text_to_speech import prepare_piper_voice; print(prepare_piper_voice('en_US-lessac-medium'))"
.\.venv\Scripts\python.exe -c "from modules.speech_to_text import prepare_model; print(prepare_model('base.en'))"
```

Create `tests/test_voice_integration.py` gated by `MHB_RUN_VOICE_INTEGRATION=1`:
- Piper synthesises "The quiet lake is calm today."; faster-whisper transcribes it; assert at least two of `{"quiet","lake","calm","today"}` appear.
- `Chatbot(...).respond("I had a long day.")` returns non-empty text and is not a crisis.
- Crisis input returns `CRISIS_RESPONSE` without Ollama.

Run:

```powershell
$env:MHB_RUN_VOICE_INTEGRATION="1"
.\.venv\Scripts\python.exe -m pytest tests/test_voice_integration.py -v
Remove-Item Env:MHB_RUN_VOICE_INTEGRATION
```

Expected: PASS, or a clearly reported environment limitation (model download/network). Do not mark as passed unless it ran.

- [ ] **Step 4: Update documentation**

README:
- Voice Companion + Walk & Talk overview.
- STT = faster-whisper `base.en` CPU int8; TTS = Piper `en_US-lessac-medium` with pyttsx3/SAPI fallback.
- Setup commands (install, prepare models, run app).
- Supported languages: English (US) only; explain why.
- Privacy: consent, no background recording, no audio storage, opt-in transcripts, deletion.
- Known limitations (push-to-talk only, localhost, CPU latency, first-use downloads, Piper GPL + voice licenses, microphone input uses the browser/OS default because per-device selection is not exposed by this component).
- Troubleshooting: mic permission, no device, Piper install/download failure, Ollama down, autoplay blocked.
- Startup command `.\.venv\Scripts\Activate.ps1; streamlit run app.py`.

`docs/architecture.md`: voice modules, schema v5 tables, controller boundary.
`docs/testing-and-limitations.md`: automated test matrix + the manual browser checklist from design §22.

- [ ] **Step 5: Full regression suite**

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: all tests pass. Record the actual count and duration.

- [ ] **Step 6: Streamlit startup smoke test**

Start the app in the background:

```powershell
.\.venv\Scripts\streamlit.exe run app.py --server.headless true --server.port 8501
```

Check `http://localhost:8501/_stcore/health` returns `ok`, then stop the process. Verify no import errors in the server output.

- [ ] **Step 7: Manual browser checklist (report each as done/not done)**

- Consent card blocks recording until accepted.
- Premium recorder: permission prompt, timer, bars, silence stop, stop button.
- Native fallback records.
- Transcript review/edit/retry.
- Reply display, autoplay, pause/stop/replay.
- Walk & Talk large mic and stop.
- Consent revoke blocks the mic.
- Save on/off; list/view/delete saved conversations; erase all data.
- Text chat, dashboard, mood, journal, wellness, insights, report, memories, profile still load.

- [ ] **Step 8: Commit**

```powershell
git add requirements.txt pyproject.toml .env.example README.md docs tests/test_voice_integration.py
git commit -m "docs: document voice setup, privacy, limitations, and verification"
```

---

## Self-Review Notes

- **Spec coverage:** Recording/fallback (§10), STT (§11), TTS (§12), chatbot style/emotion (§13–14), persistence/live context (§15), settings (§16), both pages (§17), privacy (§18), crisis (§19), performance (§20), errors (§21), tests (§22), docs/deps (§23), limitations (§24) each map to Tasks 1–10.
- **Deliberate implementation decision:** the spec's lexicon rule “2 cue hits with margin 1” is computed on raw cues that the detector does not expose; the controller uses the normalized score (`primary ≥ 0.50`, margin `≥ 0.15`) as the deterministic proxy and marks weaker evidence uncertain. This preserves the intent (do not overstate weak evidence) and is documented in the plan and docs.
- **Type consistency:** `AudioPayload` → `transcribe` → `TranscriptionResult`; `VoiceController.respond` returns `VoiceTurn` used by both pages; settings keys match between `VOICE_DEFAULTS`, the settings page, and both voice pages.
- **No placeholders:** every task ends with runnable tests or an explicit manual check that is reported honestly.
