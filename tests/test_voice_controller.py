import pytest

from core.chatbot import ChatResponse, ChatbotError
from database.db import Database
from modules.emotion_detector import EmotionResult
from modules.safety import CRISIS_RESPONSE, SafetyAssessment
from modules.voice_controller import VoiceController, classify_emotion_presentation


@pytest.fixture(autouse=True)
def lexicon_backend(monkeypatch):
    monkeypatch.setenv("MHB_EMOTION_BACKEND", "lexicon")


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


def test_no_emotion_has_no_presentation():
    assert classify_emotion_presentation("hello", None) is None


class FakeBot:
    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def respond(self, text, history=None, *, context=None, emotion=None, style=None):
        self.calls.append({"text": text, "history": history, "context": context,
                           "emotion": emotion, "style": style})
        if self.error:
            raise self.error
        return self.reply


def _reply(text="I hear you.", crisis=False, emotion=None):
    return ChatResponse(
        text,
        crisis=crisis,
        safety=SafetyAssessment(level="crisis" if crisis else "none"),
        emotion=emotion,
        support_message=CRISIS_RESPONSE if crisis else None,
    )


def test_crisis_skips_style_and_emotion_but_speaks(tmp_path):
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
    assert bot.calls[0]["style"] is None
    assert spoken["text"] == CRISIS_RESPONSE


def test_save_off_writes_no_rows(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()
    controller = VoiceController(db, FakeBot(_reply()), tts=lambda *a, **k: b"wav")
    turn = controller.respond("hello", save=False)
    assert turn.saved is False
    assert db.list_voice_conversations() == []


def test_save_on_creates_and_finalizes_one_conversation(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()
    controller = VoiceController(db, FakeBot(_reply()), tts=lambda *a, **k: b"wav")
    turn = controller.respond("I feel low today", save=True, style="guide")
    assert turn.saved is True
    conversation = db.get_voice_conversation(turn.conversation_id)
    assert conversation["mode"] == "companion"
    assert conversation["style"] == "guide"
    assert [m["role"] for m in conversation["messages"]] == ["user", "assistant"]
    assert controller.finalize(turn.conversation_id) is True


def test_tts_failure_keeps_text(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()

    def broken(*a, **k):
        raise RuntimeError("no audio device")

    controller = VoiceController(db, FakeBot(_reply("text stays")), tts=broken)
    turn = controller.respond("hello", save=False)
    assert turn.reply.text == "text stays"
    assert turn.audio is None
    assert "no audio device" in turn.tts_error


def test_chatbot_failure_writes_no_rows_and_re_raises(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()
    controller = VoiceController(
        db, FakeBot(error=ChatbotError("Ollama is unavailable")), tts=lambda *a, **k: b"wav"
    )
    with pytest.raises(ChatbotError):
        controller.respond("hello", save=True)
    assert db.list_voice_conversations() == []


def test_style_and_emotion_source_are_stored(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()
    bot = FakeBot(_reply())
    controller = VoiceController(db, bot, tts=lambda *a, **k: b"wav")
    turn = controller.respond("I feel really lonely today", save=True, style="coach")
    assert bot.calls[0]["style"] == "coach"
    assert turn.reply.emotion is not None
    assert turn.reply.emotion_source in {"explicit", "inferred", "uncertain"}
    conversation = db.get_voice_conversation(turn.conversation_id)
    user = conversation["messages"][0]
    assert user["role"] == "user"
    assert user["emotion_source"] == turn.reply.emotion_source


def test_walk_talk_mode_is_stored(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()
    controller = VoiceController(db, FakeBot(_reply()), tts=lambda *a, **k: b"wav")
    turn = controller.respond("hello", save=True, mode="walk_talk")
    assert db.get_voice_conversation(turn.conversation_id)["mode"] == "walk_talk"


def test_unknown_style_is_rejected_before_saving(tmp_path):
    db = Database(tmp_path / "v.db")
    db.initialize()
    controller = VoiceController(db, FakeBot(_reply()), tts=lambda *a, **k: b"wav")
    with pytest.raises(ValueError):
        controller.respond("hello", save=True, style="motivational")
    assert db.list_voice_conversations() == []


def test_speak_accepts_synthesis_result_and_bytes(tmp_path):
    from modules.text_to_speech import SynthesisResult

    def broken(*a, **k):
        raise RuntimeError("tts unavailable")

    controller = VoiceController(
        Database(tmp_path / "v.db"), FakeBot(_reply()), tts=broken
    )
    audio, mime, error = controller.speak("hi")
    assert audio is None
    assert mime is None
    assert "tts unavailable" in error

    controller = VoiceController(
        Database(tmp_path / "v.db"),
        FakeBot(_reply()),
        tts=lambda *a, **k: SynthesisResult(b"wave", mime_type="audio/wav", engine="piper"),
    )
    audio, mime, error = controller.speak("hi")
    assert audio == b"wave"
    assert mime == "audio/wav"
    assert error is None
