"""Profile and preferences: user-confirmed personalization controls."""

from __future__ import annotations

import streamlit as st

from modules.profile import (
    COMMUNICATION_STYLES,
    ENCOURAGEMENT_STYLES,
    LANGUAGES,
    delete_profile,
    get_profile,
    profile_completion,
    save_profile,
)
from utils.app_state import get_database
from utils.ui import privacy_caption

db = get_database()
profile = get_profile(db) or {}

st.title("Your profile", icon=":material/person:")
st.caption(
    "Share only what you want. These preferences stay on this device and help the "
    "AI companion respond in a way that fits you."
)

completion = profile_completion(profile)
st.progress(completion / 100, text=f"Profile completeness: {completion}%")

if not profile.get("onboarding_complete"):
    st.info(
        "Welcome. A quick setup helps Mental Health Buddy personalise suggestions and tone. "
        "Everything here is optional and editable.",
        icon=":material/waving_hand:",
    )

def _list_to_text(values: object) -> str:
    if isinstance(values, list):
        return ", ".join(str(v) for v in values)
    return ""

with st.form("profile_form"):
    st.subheader("About you")
    c1, c2 = st.columns(2)
    with c1:
        display_name = st.text_input(
            "Preferred name",
            value=str(profile.get("display_name") or ""),
            max_chars=80,
            placeholder="How should the app address you?",
        )
        preferred_language = st.selectbox(
            "Preferred language",
            options=LANGUAGES,
            index=LANGUAGES.index(profile.get("preferred_language"))
            if profile.get("preferred_language") in LANGUAGES
            else 0,
            help="The AI will try to respond in this language when possible.",
        )
    with c2:
        communication_style = st.selectbox(
            "Preferred communication style",
            options=COMMUNICATION_STYLES,
            index=COMMUNICATION_STYLES.index(profile.get("communication_style"))
            if profile.get("communication_style") in COMMUNICATION_STYLES
            else 0,
        )
        encouragement_style = st.selectbox(
            "Preferred encouragement style",
            options=ENCOURAGEMENT_STYLES,
            index=ENCOURAGEMENT_STYLES.index(profile.get("encouragement_style"))
            if profile.get("encouragement_style") in ENCOURAGEMENT_STYLES
            else 0,
        )

    st.subheader("Preferences and goals")
    interests = st.text_area(
        "Interests (comma-separated)",
        value=_list_to_text(profile.get("interests")),
        placeholder="e.g. music, technology, art",
        height=80,
    )
    hobbies = st.text_area(
        "Hobbies (comma-separated)",
        value=_list_to_text(profile.get("hobbies")),
        placeholder="e.g. reading, walking, gaming",
        height=80,
    )
    favorite_activities = st.text_area(
        "Activities that usually help you (comma-separated)",
        value=_list_to_text(profile.get("favorite_activities")),
        placeholder="e.g. listening to music, going for a walk, journaling",
        height=80,
    )
    topics_enjoy = st.text_area(
        "Topics you enjoy discussing (comma-separated)",
        value=_list_to_text(profile.get("topics_enjoy")),
        placeholder="e.g. books, movies, personal growth",
        height=80,
    )
    goals = st.text_area(
        "Personal goals (comma-separated)",
        value=_list_to_text(profile.get("goals")),
        placeholder="e.g. sleep better, manage stress, build routine",
        height=80,
    )
    wellness_goals = st.text_area(
        "Wellness goals (comma-separated)",
        value=_list_to_text(profile.get("wellness_goals")),
        placeholder="e.g. feel calmer, track mood, reduce anxiety triggers",
        height=80,
    )
    dislikes = st.text_area(
        "Activities or topics to avoid (comma-separated)",
        value=_list_to_text(profile.get("dislikes")),
        placeholder="e.g. intense exercise suggestions, unsolicited advice",
        height=80,
    )
    bio = st.text_area(
        "Anything else you'd like the companion to know? (optional)",
        value=str(profile.get("bio") or ""),
        max_chars=500,
        placeholder="Keep it general. Avoid sensitive details you don't want stored locally.",
        height=100,
    )

    save = st.form_submit_button("Save profile", icon=":material/save:", width="stretch")

if save:
    try:
        save_profile(
            db,
            {
                "display_name": display_name,
                "preferred_language": preferred_language,
                "communication_style": communication_style,
                "encouragement_style": encouragement_style,
                "interests": interests,
                "hobbies": hobbies,
                "goals": goals,
                "favorite_activities": favorite_activities,
                "topics_enjoy": topics_enjoy,
                "wellness_goals": wellness_goals,
                "dislikes": dislikes,
                "bio": bio,
                "onboarding_complete": True,
            },
        )
    except ValueError as exc:
        st.error(str(exc), icon=":material/error:")
    else:
        st.success("Profile saved. The AI companion will use these preferences when relevant.", icon=":material/check:")
        st.rerun()

with st.expander("Delete profile", icon=":material/delete:"):
    st.warning("This removes your saved profile/preferences from this device. Memories and check-ins are not deleted.")
    if st.button("Delete profile", icon=":material/delete_forever:", type="secondary"):
        delete_profile(db)
        st.success("Profile deleted.")
        st.rerun()

privacy_caption()
