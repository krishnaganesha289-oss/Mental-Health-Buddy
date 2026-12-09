"""AI Companion: local conversation with optional voice interaction."""

from __future__ import annotations

from typing import Any

import streamlit as st

from core.chatbot import ChatbotError
from modules.emotion_detector import detect_emotion
from modules.personalization import build_personal_context
from modules.profile import get_profile
from modules.safety import assess_safety
from modules.speech_to_text import SpeechToTextError, faster_whisper_available, stt_status, transcribe_audio
from modules.text_to_speech import TextToSpeechError, list_voices, synthesize_speech, tts_status
from utils.app_state import get_chatbot, get_database, get_settings
from utils.ui import render_emotion, render_safety, safety_banner

SUGGESTIONS = (
    "I've had a heavy day and don't want to pretend I'm fine.",
    "I can't switch off my thoughts at night.",
    "Something small went well today and I want to notice it.",
)

settings = get_settings()
db = get_database()
context = build_personal_context(db)
profile = get_profile(db) or {}

st.title("AI Companion", icon=":material/chat:")
st.caption(
    "A private conversation with a local AI wellness companion. It is not a "
    "therapist, cannot diagnose you, and is not an emergency service."
)

safety_banner()

# --- status/context row ---
parts = []
if context.profile_summary:
    parts.append("your profile preferences")
if context.mood_summary:
    parts.append("recent mood summary")
if context.memory_summary:
    parts.append("your approved memories")
if parts:
    st.caption(f"Personalisation in use: {', '.join(parts)}. Journal text and raw chat are never used.")
else:
    st.caption("Personalisation: this conversation only. Add preferences in Profile or approved memories in Memories.")

# --- voice controls ---
voice_consent = db.get_consent("voice_microphone")
with st.expander("Voice settings", icon=":material/record_voice_over:"):
    st.session_state.setdefault("tts_enabled", False)
    st.session_state.setdefault("tts_rate", 170)
    st.session_state.setdefault("tts_voice_id", "")
    st.session_state.setdefault("voice_mode", False)
    st.session_state.setdefault("whisper_model", "tiny.en")

    c1, c2 = st.columns(2)
    with c1:
        st.toggle("Read replies aloud automatically", key="tts_enabled", help="Uses local text-to-speech on this device.")
        if voice_consent:
            st.toggle("Voice conversation mode", key="voice_mode", help="Show microphone input for speech-to-text.")
    with c2:
        st.selectbox("Speech-to-text model", ["tiny.en", "tiny", "base.en", "base", "small.en"], key="whisper_model",
                     help="Smaller models are faster. First use may download the model if not cached.")
        st.slider("Speech rate", min_value=120, max_value=220, key="tts_rate")

    voices = list_voices()
    if voices:
        voice_options = {"System default": ""} | {v["name"]: v["id"] for v in voices}
        labels = list(voice_options.keys())
        current = st.session_state.get("tts_voice_id", "")
        default_index = 0
        for i, label in enumerate(labels):
            if voice_options[label] == current:
                default_index = i
                break
        chosen = st.selectbox("Voice", labels, index=default_index)
        st.session_state["tts_voice_id"] = voice_options[chosen]

    if not voice_consent:
        st.markdown("**Microphone permission**")
        st.info(
            "Voice conversation mode is off because microphone consent has not "
            "been granted on this device. Recording only starts when you press "
            "record, and audio is processed locally for transcription without "
            "being stored.",
            icon=":material/mic_off:",
        )
        agreed = st.checkbox(
            "I understand and want to enable microphone voice mode on this device.",
            key="chat_voice_consent",
        )
        if st.button(
            "Allow microphone",
            type="primary",
            disabled=not agreed,
            key="chat_allow_microphone",
        ):
            db.set_consent("voice_microphone", True)
            st.rerun()
        st.caption("You can keep using text chat without enabling the microphone.")

    stt = stt_status(st.session_state.get("whisper_model", "tiny.en"))
    tts = tts_status()
    st.caption(f"STT: {'available' if stt['available'] else 'not available'} ({stt['engine']}, model {stt['model']}). {stt['note']}")
    st.caption(f"TTS: {'available' if tts['available'] else 'not available'} ({tts['engine']}). {tts['note']}")

st.page_link(
    "app_pages/voice_companion.py",
    label="Open Voice Companion",
    icon=":material/record_voice_over:",
)


def _append_assistant_message(reply) -> dict[str, Any]:
    support = None if reply.crisis else reply.support_message
    msg = {
        "role": "assistant",
        "content": reply.text,
        "emotion": reply.emotion.as_dict() if reply.emotion else None,
        "crisis": reply.crisis,
        "support_message": support,
        "safety_level": reply.safety.level if reply.safety else None,
    }
    st.session_state.messages.append(msg)
    return msg


def _generate_reply(prompt_text: str) -> None:
    assessment = assess_safety(prompt_text)
    emotion = None
    if not assessment.is_crisis:
        try:
            emotion = detect_emotion(prompt_text, backend=settings.emotion_backend, model_name=settings.emotion_model)
        except Exception:
            emotion = None

    user_message: dict[str, Any] = {
        "role": "user",
        "content": prompt_text,
        "emotion": emotion.as_dict() if emotion else None,
        "safety_level": assessment.level,
    }
    st.session_state.messages.append(user_message)
    st.session_state["last_user_prompt"] = prompt_text

    history = [
        {"role": str(turn.get("role", "")), "content": str(turn.get("content", ""))}
        for turn in st.session_state.messages[:-1]
    ]
    with st.spinner("Thinking locally..."):
        try:
            reply = get_chatbot().respond(
                prompt_text,
                history=history,
                context=context.prompt_block(),
                emotion=emotion,
            )
        except ChatbotError as exc:
            st.session_state.messages.pop()
            st.session_state["last_chat_error"] = str(exc)
            st.error(str(exc), icon=":material/error:")
            return
        else:
            msg = _append_assistant_message(reply)
            st.session_state["last_chat_error"] = None
            st.session_state["last_assistant_text"] = reply.text
            # store TTS audio for playback after rerun (best-effort)
            if st.session_state.get("tts_enabled") and reply.text:
                try:
                    result = synthesize_speech(
                        reply.text,
                        rate=int(st.session_state.get("tts_rate", 170)),
                        voice_id=st.session_state.get("tts_voice_id") or None,
                    )
                    st.session_state["pending_tts_audio"] = result.audio_bytes
                    st.session_state["pending_tts_mime"] = result.mime_type
                except TextToSpeechError as tts_exc:
                    st.session_state["pending_tts_error"] = str(tts_exc)


# --- header actions ---
cols = st.columns([1, 1, 2])
with cols[0]:
    if st.button("Clear conversation", icon=":material/delete:", key="clear_chat", width="stretch"):
        st.session_state.messages = []
        st.session_state.pop("suggestion_pills", None)
        st.session_state.pop("last_chat_error", None)
        st.session_state.pop("last_user_prompt", None)
        st.session_state.pop("pending_transcript", None)
        st.rerun()
with cols[1]:
    if st.session_state.get("last_chat_error") and st.session_state.get("last_user_prompt"):
        if st.button("Retry last message", icon=":material/refresh:", width="stretch"):
            prompt_retry = st.session_state.pop("last_user_prompt")
            st.session_state.pop("last_chat_error", None)
            _generate_reply(prompt_retry)
            st.rerun()

# --- pending TTS playback (from auto-read) ---
if st.session_state.get("pending_tts_audio"):
    st.audio(st.session_state.pop("pending_tts_audio"), format=st.session_state.pop("pending_tts_mime", "audio/wav"), autoplay=True)
if st.session_state.get("pending_tts_error"):
    st.warning(f"Could not read the reply aloud: {st.session_state.pop('pending_tts_error')}", icon=":material/volume_off:")

# --- messages ---
for idx, message in enumerate(st.session_state.messages):
    with st.chat_message(str(message.get("role", "assistant"))):
        st.write(str(message.get("content", "")))
        render_emotion(message.get("emotion"))
        render_safety(message.get("safety_level"))
        if message.get("support_message") and not message.get("crisis"):
            st.info(str(message["support_message"]), icon=":material/diversity:", title="Support resources")
        # manual TTS for assistant messages
        if message.get("role") == "assistant" and str(message.get("content", "")).strip():
            if st.button("Read aloud", key=f"tts_{idx}", icon=":material/volume_up:"):
                try:
                    result = synthesize_speech(
                        str(message["content"]),
                        rate=int(st.session_state.get("tts_rate", 170)),
                        voice_id=st.session_state.get("tts_voice_id") or None,
                    )
                    st.audio(result.audio_bytes, format=result.mime_type, autoplay=True)
                except TextToSpeechError as exc:
                    st.warning(f"Could not read this aloud: {exc}", icon=":material/volume_off:")

# --- voice input ---
prompt: str | None = None
if st.session_state.get("voice_mode") and voice_consent:
    st.markdown("#### Voice input")
    audio = st.audio_input("Record a message", key="voice_audio")
    if audio is not None:
        audio_bytes = audio.getvalue()
        st.caption(f"Recorded audio: {len(audio_bytes) / 1024:.1f} KB")
        if st.button("Transcribe recording", icon=":material/transcribe:", key="transcribe_btn"):
            with st.spinner("Transcribing locally..."):
                try:
                    result = transcribe_audio(
                        audio_bytes,
                        model_name=st.session_state.get("whisper_model", "tiny.en"),
                    )
                    st.session_state["pending_transcript"] = result.text
                    st.success("Transcription ready. You can edit it before sending.", icon=":material/check:")
                except SpeechToTextError as exc:
                    st.error(str(exc), icon=":material/error:")
    transcript = st.text_area(
        "Transcribed message (edit before sending)",
        value=st.session_state.get("pending_transcript", ""),
        key="transcript_edit",
        height=100,
        placeholder="Your transcribed speech will appear here.",
    )
    send_cols = st.columns([1, 1, 2])
    with send_cols[0]:
        if st.button("Send transcribed message", icon=":material/send:", width="stretch", disabled=not transcript.strip()):
            prompt = transcript.strip()
            st.session_state["pending_transcript"] = ""
    with send_cols[1]:
        if st.button("Clear transcript", icon=":material/close:", width="stretch"):
            st.session_state["pending_transcript"] = ""
            st.rerun()

# --- text input / suggestions ---
suggestion_slot = st.empty()
if not st.session_state.messages and not (
    st.session_state.get("voice_mode") and voice_consent
):
    with suggestion_slot:
        selected = st.pills(
            "Need a starting point?",
            SUGGESTIONS,
            key="suggestion_pills",
            label_visibility="collapsed",
            width="stretch",
            wrap=True,
        )
    if selected:
        prompt = selected

typed = st.chat_input("Tell me what's on your mind...", key="chat_prompt")
if typed:
    prompt = typed

if prompt:
    suggestion_slot.empty()
    _generate_reply(prompt)
    st.rerun()

if st.session_state.get("last_chat_error"):
    st.warning("The last message could not be answered. You can use Retry last message above.", icon=":material/info:")

st.caption(
    "Chat stays in this browser session and uses Ollama on this device. "
    "Emotion labels are text-based estimates, not a reading of your mental state. "
    "Voice recordings are processed locally for transcription and are not stored by default."
)
