from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest


def test_voice_companion_requires_consent(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "voice-ui.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "voice_companion.py"
        app = AppTest.from_file(page).run(timeout=120)
        assert not app.exception
        assert any("microphone" in str(m.value).lower() for m in app.markdown)
        assert not any("Tap to speak" in str(b.label) for b in app.button)
    finally:
        st.cache_resource.clear()
