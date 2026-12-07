from __future__ import annotations

from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest

from database.db import Database


def test_manual_alternative_saves_submitted_guided_answers(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "thought-ui.db"
    monkeypatch.setenv("MHB_DB_PATH", str(db_path))
    st.cache_resource.clear()
    try:
        page = Path(__file__).resolve().parents[1] / "app_pages" / "thought_reframer.py"
        app = AppTest.from_file(page).run(timeout=30)
        app.text_area(key="thought_situation_new_0").set_value(
            "A meeting felt difficult."
        )
        app.text_area(key="thought_auto_new_0").set_value(
            "I did badly in every part."
        )
        app.text_input(key="thought_emotion_new_0").set_value("anxiety")
        next(
            item for item in app.button if item.label == "Continue without AI"
        ).click().run(timeout=30)
        app.text_area(key="thought_alternative_new_0").set_value(
            "One answer was hard; other parts may have gone differently."
        )
        app.selectbox(key="thought_usefulness_new_0").set_value("Somewhat")
        app.text_area(key="thought_reflection_new_0").set_value(
            "I can ask for specific feedback."
        )
        next(item for item in app.button if item.label == "Save exercise").click().run(
            timeout=30
        )

        saved = Database(db_path).get_thought_reframing_exercises()
        assert len(saved) == 1
        assert saved[0]["situation"] == "A meeting felt difficult."
        assert saved[0]["automatic_thought"] == "I did badly in every part."
        assert saved[0]["alternative_perspective"].startswith("One answer was hard")
        assert saved[0]["reflection_useful"] == "somewhat"
        assert not app.exception
    finally:
        st.cache_resource.clear()
