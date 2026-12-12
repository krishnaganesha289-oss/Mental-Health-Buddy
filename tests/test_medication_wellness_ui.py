from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest

from database.db import Database


def test_medication_wellness_page_renders_empty_state(tmp_path, monkeypatch):
    monkeypatch.setenv("MHB_DB_PATH", str(tmp_path / "followup-ui.db"))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "medication_wellness.py"
        app = AppTest.from_file(page).run(timeout=120)
        assert not app.exception
        assert any("Medication & Wellness" in str(item.value) for item in app.title)
        assert any(
            "does not automatically receive" in str(item.value).lower()
            for item in app.info
        )
    finally:
        st.cache_resource.clear()


def test_mood_tracker_renders_opt_in_medication_checkin(tmp_path, monkeypatch):
    database_path = tmp_path / "followup-mood-ui.db"
    monkeypatch.setenv("MHB_DB_PATH", str(database_path))
    db = Database(database_path)
    db.initialize()
    db.add_medication("Example medication")
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "mood_tracker.py"
        app = AppTest.from_file(page).run(timeout=120)
        assert not app.exception
        assert any(
            "Medication check-in" in str(item.label)
            for item in app.expander
        )
        assert any(
            "does not automatically receive" in str(item.value).lower()
            for item in app.info
        )
        next(
            item for item in app.button
            if item.label == "Save medication check-in"
        ).click().run(timeout=120)
        assert not app.exception
        assert db.get_medication_checkins() == []
    finally:
        st.cache_resource.clear()


def test_daily_checkin_saves_only_an_explicit_status(tmp_path, monkeypatch):
    database_path = tmp_path / "followup-checkin-ui.db"
    monkeypatch.setenv("MHB_DB_PATH", str(database_path))
    db = Database(database_path)
    db.initialize()
    medication_id = db.add_medication("Example medication")
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "medication_wellness.py"
        app = AppTest.from_file(page).run(timeout=120)
        assert not app.exception
        assert db.get_medication_checkins() == []
        checkin = next(item for item in app.selectbox if item.label == "Check-in")
        checkin.select("Missed a dose").run(timeout=120)
        assert not app.exception
        next(
            item for item in app.button if item.label == "Save check-in"
        ).click().run(timeout=120)
        assert not app.exception
        saved = db.get_medication_checkins()
        assert len(saved) == 1
        assert saved[0]["medication_id"] == medication_id
        assert saved[0]["status"] == "missed"
        assert saved[0]["missed_reason"] == ""
    finally:
        st.cache_resource.clear()
