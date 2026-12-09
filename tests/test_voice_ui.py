from pathlib import Path

import streamlit as st

from database.db import Database
from utils.voice_ui import VOICE_DEFAULTS, claim_recording, load_voice_settings, state_label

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
