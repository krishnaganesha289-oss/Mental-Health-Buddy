"""User profile and preference management.

Stores only user-confirmed information locally. The profile is used to
personalize AI responses and wellness suggestions without inventing facts.
"""

from __future__ import annotations

from typing import Any

from database.db import Database

COMMUNICATION_STYLES = [
    "Gentle and supportive",
    "Warm and friendly",
    "Calm and direct",
    "Practical and solution-focused",
    "Reflective and thoughtful",
]

ENCOURAGEMENT_STYLES = [
    "Warm and practical",
    "Soft and reassuring",
    "Motivating but gentle",
    "Straightforward and honest",
    "Minimal encouragement",
]

LANGUAGES = ["English", "Hindi", "Spanish", "French", "Arabic", "Other"]

PROFILE_FIELDS = [
    "display_name",
    "preferred_language",
    "communication_style",
    "encouragement_style",
    "interests",
    "hobbies",
    "goals",
    "favorite_activities",
    "topics_enjoy",
    "wellness_goals",
    "dislikes",
    "bio",
    "onboarding_complete",
]


def get_profile(db: Database) -> dict[str, Any] | None:
    return db.get_user_profile()


def save_profile(db: Database, profile: dict[str, Any]) -> dict[str, Any]:
    return db.upsert_user_profile(profile)


def delete_profile(db: Database) -> bool:
    return db.delete_user_profile()


def profile_context(profile: dict[str, Any] | None) -> str | None:
    """Build a compact, prompt-ready summary from confirmed profile fields."""
    if not profile:
        return None

    name = str(profile.get("display_name") or "").strip()
    parts: list[str] = []
    if name:
        parts.append(f"Preferred name: {name}")

    style = str(profile.get("communication_style") or "").strip()
    if style:
        parts.append(f"Preferred communication style: {style}")

    encouragement = str(profile.get("encouragement_style") or "").strip()
    if encouragement:
        parts.append(f"Preferred encouragement style: {encouragement}")

    language = str(profile.get("preferred_language") or "").strip()
    if language and language.lower() != "english":
        parts.append(f"Preferred language: {language}")

    def add_list(label: str, key: str, limit: int = 6) -> None:
        values = profile.get(key) or []
        if isinstance(values, list) and values:
            clean = [str(v).strip() for v in values if str(v).strip()]
            if clean:
                parts.append(f"{label}: {', '.join(clean[:limit])}")

    add_list("Interests", "interests")
    add_list("Hobbies", "hobbies")
    add_list("Goals", "goals")
    add_list("Favorite activities", "favorite_activities")
    add_list("Topics they enjoy", "topics_enjoy")
    add_list("Wellness goals", "wellness_goals")
    add_list("Activities/topics to avoid", "dislikes")

    bio = str(profile.get("bio") or "").strip()
    if bio:
        parts.append(f"User note (self-reported): {bio[:240]}")

    if not parts:
        return None

    return (
        "User-confirmed profile/preferences (use only when relevant; do not repeat unnecessarily; "
        "do not invent missing details):\n- " + "\n- ".join(parts)
    )


def profile_completion(profile: dict[str, Any] | None) -> int:
    """Rough completion percentage for UI."""
    if not profile:
        return 0
    checks = [
        bool(str(profile.get("display_name") or "").strip()),
        bool(profile.get("interests")),
        bool(profile.get("hobbies")),
        bool(profile.get("goals")),
        bool(profile.get("favorite_activities")),
        bool(profile.get("topics_enjoy")),
        bool(profile.get("wellness_goals")),
        bool(str(profile.get("communication_style") or "").strip()),
    ]
    done = sum(1 for c in checks if c)
    return int(round((done / len(checks)) * 100))
