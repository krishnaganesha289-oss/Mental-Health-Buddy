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


def test_walk_talk_requires_consent(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "walk.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "walk_talk.py"
        app = AppTest.from_file(page).run(timeout=120)
        assert not app.exception
        assert any(
            "Record" in str(b.label) or "microphone" in str(b.label).lower()
            for b in app.button
        ) or any("microphone" in str(m.value).lower() for m in app.markdown)
    finally:
        st.cache_resource.clear()


def test_settings_page_renders_voice_section(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "settings-ui.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "settings.py"
        app = AppTest.from_file(page).run(timeout=120)
        assert not app.exception
        labels = [str(item.label) for item in app.checkbox] + [
            str(item.label) for item in app.toggle
        ]
        assert any("microphone" in label.lower() for label in labels)
    finally:
        st.cache_resource.clear()
