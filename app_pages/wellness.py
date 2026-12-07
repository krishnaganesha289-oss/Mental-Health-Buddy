"""Wellness toolkit: optional, evidence-informed self-care activities."""

from __future__ import annotations

import streamlit as st

from modules.analytics import today_summary
from modules.profile import get_profile
from modules.wellness import ACTIVITIES, CATEGORIES, WELLNESS_DISCLAIMER, activities_for_emotion
from utils.app_state import get_database
from utils.ui import safety_banner

db = get_database()
profile = get_profile(db) or {}
today = today_summary(db.get_moods(limit=30))
recent_emotion = (today.get("emotions") or [None])[0] if today else None

st.title("Wellness toolkit", icon=":material/self_improvement:")
st.caption(
    "Small, optional activities for everyday coping. Pick what feels useful and "
    "skip what does not."
)
st.info(WELLNESS_DISCLAIMER, icon=":material/info:")

# Personalised suggestions from profile
interests = [str(x).lower() for x in (profile.get('interests') or [])]
hobbies = [str(x).lower() for x in (profile.get('hobbies') or [])]
favorites = [str(x).lower() for x in (profile.get('favorite_activities') or [])]
all_prefs = set(interests + hobbies + favorites)
if all_prefs:
    suggestions = []
    if any(k in ' '.join(all_prefs) for k in ['music', 'song', 'sing']):
        suggestions.append('Listen to a calming song or playlist you enjoy for a few minutes.')
    if any(k in ' '.join(all_prefs) for k in ['read', 'book', 'reading']):
        suggestions.append('Read a few pages of something comforting or familiar.')
    if any(k in ' '.join(all_prefs) for k in ['walk', 'walking', 'run', 'exercise', 'yoga']):
        suggestions.append('Take a short walk or gentle movement break, if it feels right.')
    if any(k in ' '.join(all_prefs) for k in ['journal', 'write', 'writing']):
        suggestions.append('Write a short journal entry about what is on your mind.')
    if any(k in ' '.join(all_prefs) for k in ['meditat', 'mindful', 'breath']):
        suggestions.append('Try a short breathing or mindfulness exercise.')
    if any(k in ' '.join(all_prefs) for k in ['art', 'draw', 'paint', 'craft']):
        suggestions.append('Spend a few minutes with a creative activity you enjoy.')
    if any(k in ' '.join(all_prefs) for k in ['talk', 'friend', 'family', 'social']):
        suggestions.append('Reach out to someone you trust for a small check-in.')
    if suggestions:
        st.subheader('Based on your interests')
        st.caption('These suggestions are based on preferences you saved in your profile.')
        for s in suggestions[:4]:
            st.markdown(f'- {s}')


if recent_emotion:
    st.subheader("Suggested for your latest check-in")
    st.caption(
        f"Based on your most recent emotion tag ({recent_emotion}). These are "
        "suggestions, not instructions."
    )
    for activity in activities_for_emotion(str(recent_emotion)):
        with st.container(border=True):
            st.markdown(f"**{activity.title}**")
            st.caption(activity.purpose)
            st.caption(f"About {activity.duration_minutes} min · {activity.category}")

st.subheader("All activities")
for category in CATEGORIES:
    st.markdown(f"#### {category}")
    for activity in [item for item in ACTIVITIES if item.category == category]:
        with st.expander(f"{activity.title} · about {activity.duration_minutes} min"):
            st.write(activity.purpose)
            st.markdown("**Steps**")
            for index, step in enumerate(activity.steps, start=1):
                st.markdown(f"{index}. {step}")
            st.caption(f"Caution: {activity.caution}")

safety_banner()
