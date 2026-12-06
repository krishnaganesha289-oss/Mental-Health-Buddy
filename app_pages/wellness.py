"""Wellness toolkit: optional, evidence-informed self-care activities."""

from __future__ import annotations

import streamlit as st

from modules.analytics import today_summary
from modules.wellness import ACTIVITIES, CATEGORIES, WELLNESS_DISCLAIMER, activities_for_emotion
from utils.app_state import get_database
from utils.ui import safety_banner

db = get_database()
today = today_summary(db.get_moods(limit=30))
recent_emotion = (today.get("emotions") or [None])[0] if today else None

st.title("Wellness toolkit", icon=":material/self_improvement:")
st.caption(
    "Small, optional activities for everyday coping. Pick what feels useful and "
    "skip what does not."
)
st.info(WELLNESS_DISCLAIMER, icon=":material/info:")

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
