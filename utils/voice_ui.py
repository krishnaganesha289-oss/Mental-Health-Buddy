"""Shared helpers for the Voice Companion and Walk & Talk pages."""

from __future__ import annotations

from typing import Any

import streamlit as st

from database.db import Database

VOICE_DEFAULTS: dict[str, str] = {
    "voice_enabled": "1",
    "voice_speed": "1.0",
    "voice_engine": "auto",
    "voice_name": "en_US-lessac-medium",
    "voice_system_id": "",
    "voice_autoplay": "1",
    "voice_recorder": "premium",
    "voice_save_transcripts": "0",
    "voice_style": "empathetic",
    "voice_max_seconds": "90",
    "stt_model": "base.en",
}

_VOICE_STYLES = {"empathetic", "guide", "coach"}
_VOICE_ENGINES = {"auto", "piper", "system"}
_VOICE_RECORDERS = {"premium", "native"}
_STT_MODELS = {"tiny.en", "tiny", "base.en", "base", "small.en", "small"}


def _clamp_int(value: Any, *, default: int, minimum: int, maximum: int) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))


def _clamp_float(value: Any, *, default: float, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))


def _as_bool(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off", ""}:
            return False
    return default


def load_voice_settings(db: Database) -> dict[str, str]:
    """Load persisted voice settings with safe defaults and clamping."""
    settings = dict(VOICE_DEFAULTS)
    for key, default in VOICE_DEFAULTS.items():
        raw = db.get_app_setting(key, default)
        value = default if raw is None else str(raw)
        if key in {"voice_enabled", "voice_autoplay", "voice_save_transcripts"}:
            settings[key] = "1" if _as_bool(value, default=default == "1") else "0"
        elif key == "voice_speed":
            settings[key] = f"{_clamp_float(value, default=1.0, minimum=0.8, maximum=1.3):.1f}"
        elif key == "voice_engine":
            settings[key] = value if value in _VOICE_ENGINES else default
        elif key == "voice_recorder":
            settings[key] = value if value in _VOICE_RECORDERS else default
        elif key == "voice_style":
            settings[key] = value if value in _VOICE_STYLES else default
        elif key == "voice_max_seconds":
            settings[key] = str(_clamp_int(value, default=90, minimum=15, maximum=180))
        elif key == "stt_model":
            settings[key] = value if value in _STT_MODELS else default
        elif key == "voice_name":
            settings[key] = value or default
        elif key == "voice_system_id":
            settings[key] = value
        else:
            settings[key] = value
    return settings


def save_voice_setting(db: Database, key: str, value: Any) -> None:
    """Persist one voice setting key."""
    if key not in VOICE_DEFAULTS:
        raise ValueError(f"Unknown voice setting: {key}")
    db.set_app_setting(key, value)


def state_label(phase: str) -> tuple[str, str]:
    """Return a short label and hint for a voice interaction state."""
    labels = {
        "idle": ("Ready", "Tap the microphone and speak when you are ready."),
        "listening": ("Listening", "I am listening. Tap stop when you are finished."),
        "processing": ("Processing", "Turning your words into text on this device."),
        "review": ("Review", "Check the transcript, then send it or record again."),
        "thinking": ("Thinking", "Your companion is preparing a response."),
        "speaking": ("Speaking", "You can pause, stop, or record your next message."),
        "error": ("Something went wrong", "Try again, or switch to text chat."),
    }
    return labels.get((phase or "").lower(), labels["idle"])


def claim_recording(recording_id: str) -> bool:
    """Return True the first time a recording id is seen in this session."""
    rid = (recording_id or "").strip()
    if not rid:
        return False
    if st.session_state.get("voice_last_recording_id") == rid:
        return False
    st.session_state["voice_last_recording_id"] = rid
    return True


def _rerun() -> None:
    rerun = getattr(st, "rerun", None) or getattr(st, "experimental_rerun", None)
    if rerun is not None:
        rerun()


def consent_card(db: Database) -> bool:
    """Show the microphone consent gate and return whether consent is granted."""
    if db.get_consent("voice_microphone"):
        return True

    st.markdown("### Microphone permission")
    st.markdown(
        "Voice mode only listens after you press record. Audio is processed on "
        "this device to create a transcript and is not stored as a recording. "
        "If you choose to save transcripts, the text is saved locally on this "
        "device and you can delete it later."
    )
    st.caption(
        "Mental Health Buddy is a wellness companion, not a therapist or "
        "emergency service. If you are in immediate danger, contact local "
        "emergency services or a trusted person now."
    )
    agreed = st.checkbox(
        "I understand and want to enable microphone voice mode on this device.",
        key="voice_consent_checkbox",
    )
    if st.button("Allow microphone", type="primary", disabled=not agreed, key="voice_allow_microphone"):
        db.set_consent("voice_microphone", True)
        st.session_state["voice_consent_just_granted"] = True
        _rerun()
    st.info("You can keep using text chat without enabling the microphone.")
    return False


def render_saved_conversations(db: Database) -> None:
    """List and manage saved voice conversations."""
    conversations = db.list_voice_conversations(limit=50)
    if not conversations:
        st.caption("No saved voice conversations yet.")
        return

    confirm_all = st.checkbox(
        "I understand this will delete all saved voice conversations.",
        key="voice_delete_all_confirm",
    )
    if st.button("Delete all saved voice conversations", disabled=not confirm_all, key="voice_delete_all"):
        db.clear_voice_conversations()
        st.success("Saved voice conversations deleted.")
        _rerun()

    for item in conversations:
        cid = item["id"]
        title = item.get("title") or "Voice conversation"
        created = (item.get("created_at") or "")[:16].replace("T", " ")
        label = (
            f"{created} · {item.get('mode', 'companion')} · "
            f"{item.get('style', 'empathetic')} · {item.get('message_count', 0)} messages"
        )
        with st.expander(f"{title} — {label}", expanded=False):
            conversation = db.get_voice_conversation(cid)
            if not conversation:
                st.caption("This conversation is no longer available.")
                continue
            for message in conversation.get("messages", []):
                role = "You" if message.get("role") == "user" else "Companion"
                st.markdown(f"**{role}:** {message.get('content', '')}")
            confirm = st.checkbox(
                "Confirm delete",
                key=f"voice_delete_confirm_{cid}",
            )
            if st.button("Delete this conversation", key=f"voice_delete_{cid}", disabled=not confirm):
                db.delete_voice_conversation(cid)
                st.success("Conversation deleted.")
                _rerun()
