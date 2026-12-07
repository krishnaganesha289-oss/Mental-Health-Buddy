from pathlib import Path

from database.db import Database
from modules.personalization import build_personal_context
from modules.profile import delete_profile, get_profile, profile_completion, profile_context, save_profile


def test_profile_save_get_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()

    assert get_profile(db) is None
    saved = save_profile(db, {
        "display_name": "Alex",
        "preferred_language": "English",
        "communication_style": "Calm and direct",
        "encouragement_style": "Warm and practical",
        "interests": "music, reading",
        "hobbies": ["walking"],
        "goals": ["sleep better"],
        "favorite_activities": ["listening to music"],
        "topics_enjoy": ["technology"],
        "wellness_goals": ["feel calmer"],
        "dislikes": ["intense exercise"],
        "bio": "I like quiet routines.",
        "onboarding_complete": True,
    })
    assert saved["display_name"] == "Alex"
    assert saved["interests"] == ["music", "reading"]
    assert saved["onboarding_complete"] is True

    loaded = get_profile(db)
    assert loaded is not None
    assert loaded["hobbies"] == ["walking"]
    assert profile_completion(loaded) > 50

    ctx = profile_context(loaded)
    assert ctx is not None
    assert "Preferred name: Alex" in ctx
    assert "music" in ctx.lower()
    assert "intense exercise" in ctx.lower()

    assert delete_profile(db) is True
    assert get_profile(db) is None


def test_personal_context_includes_profile(tmp_path: Path) -> None:
    db = Database(tmp_path / "mood.db")
    db.initialize()
    save_profile(db, {"display_name": "Sam", "interests": ["music"], "onboarding_complete": True})
    context = build_personal_context(db)
    assert context.profile_summary is not None
    assert "Sam" in (context.prompt_block() or "")
