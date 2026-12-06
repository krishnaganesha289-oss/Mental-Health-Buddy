"""Small shared UI helpers for a calm, consistent Streamlit interface."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import streamlit as st

from modules.emotion_detector import EmotionResult

SAFETY_BANNER = (
    "If you are in immediate danger or may hurt yourself, call your local emergency "
    "number. India: 112 (national emergency) or AASRA 022 2754 6669 (24/7). "
    "US/Canada: 988. Elsewhere: findahelpline.com. This app is not an emergency service."
)

PRIVACY_CAPTION = (
    "Your entries stay in the local SQLite file on this device. Nothing is sent to a "
    "third-party service."
)

_BADGES = {
    "crisis": ("Crisis support", "red", ":material/emergency:"),
    "concern": ("Extra support", "orange", ":material/volunteer_activism:"),
    "none": ("No safety signal", "blue", ":material/check_circle:"),
}


def render_emotion(value: EmotionResult | Mapping[str, Any] | None) -> None:
    """Show an emotion estimate without presenting it as a diagnosis."""
    if value is None:
        return
    data = value.as_dict() if isinstance(value, EmotionResult) else dict(value)
    primary = str(data.get("primary") or "").replace("_", " ").title() or "Unclear"
    parts = [f"Estimated tone: {primary}"]
    if data.get("mixed"):
        parts.append("mixed signals")
    confidence = data.get("confidence")
    backend = str(data.get("backend") or "lexicon")
    if confidence is not None and backend == "transformer":
        parts.append(f"model confidence {float(confidence):.0%}")
    else:
        parts.append("language cues only")
    st.caption(" · ".join(parts) + ". Text estimate, not a diagnosis.")


def render_safety(level: str | None) -> None:
    """Show a compact safety-signal badge when a message needs support."""
    if not level or level == "none":
        return
    label, color, icon = _BADGES.get(level, _BADGES["concern"])
    st.badge(label, color=color, icon=icon)


def safety_banner() -> None:
    """Display verified crisis-support information."""
    st.info(SAFETY_BANNER, icon=":material/shield:", title="Safety first")


def privacy_caption() -> None:
    st.caption(PRIVACY_CAPTION)
