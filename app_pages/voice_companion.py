"""Immersive local voice companion page."""

from __future__ import annotations

import streamlit as st

from config.settings import Settings
from core.chatbot import VOICE_STYLES, Chatbot, ChatbotError
from core.ollama_client import OllamaClient
from database.db import Database
from modules.personalization import build_personal_context
from modules.speech_to_text import SpeechToTextError
from modules.text_to_speech import piper_voice_ready
from modules.voice_controller import VoiceController
from modules.voice_input import VoiceInputError, validate_component_recording, validate_native_recording
from utils.app_state import get_database, get_settings
from utils.ui import render_safety, safety_banner
from utils.voice_recorder import render_voice_recorder
from utils.voice_ui import (
    claim_recording,
    consent_card,
    load_voice_settings,
    render_saved_conversations,
    save_voice_setting,
    state_label,
)


def _rerun() -> None:
    rerun = getattr(st, "rerun", None) or getattr(st, "experimental_rerun", None)
    if rerun is not None:
        rerun()


def _init_voice_state() -> None:
    defaults = {
        "voice_phase": "idle",
        "voice_pending_payload": None,
        "voice_pending_transcript": "",
        "voice_pending_confidence": "unknown",
        "voice_pending_emotion": None,
        "voice_pending_emotion_source": None,
        "voice_last_turn": None,
        "voice_conversation_id": None,
        "voice_play_token": 0,
        "voice_error": "",
        "voice_recorder_mode": None,
        "voice_save_confirmed": False,
        "voice_last_recording_id": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
    st.session_state.setdefault("messages", [])


def _get_voice_controller(settings: Settings, db: Database) -> VoiceController:
    engine = st.session_state.get("voice_engine", settings.tts_engine)
    voice_name = st.session_state.get("voice_name", settings.piper_voice)
    system_id = st.session_state.get("voice_system_id") or ""
    if engine == "system":
        voice_id = system_id or None
    elif engine == "piper":
        voice_id = f"piper:{voice_name}"
    else:
        voice_id = (
            f"piper:{voice_name}"
            if piper_voice_ready(voice_name, settings.piper_dir)
            else None
        )
    return VoiceController(
        db,
        Chatbot(OllamaClient(settings), settings),
        speech_options={
            "speed": float(st.session_state.get("voice_speed", "1.0") or 1.0),
            "engine": engine,
            "voice_id": voice_id,
            "piper_dir": settings.piper_dir,
        },
    )


def _set_phase(phase: str, *, error: str = "") -> None:
    st.session_state["voice_phase"] = phase
    st.session_state["voice_error"] = error


def _clear_pending() -> None:
    st.session_state["voice_pending_payload"] = None
    st.session_state["voice_pending_transcript"] = ""
    st.session_state["voice_pending_confidence"] = "unknown"
    st.session_state["voice_pending_emotion"] = None
    st.session_state["voice_pending_emotion_source"] = None


def _end_conversation(db: Database) -> None:
    conversation_id = st.session_state.get("voice_conversation_id")
    if conversation_id:
        try:
            db.finalize_voice_conversation(str(conversation_id))
        except Exception:
            pass
    for key in list(st.session_state.keys()):
        if key.startswith("voice_"):
            del st.session_state[key]
    _init_voice_state()
    _set_phase("idle")


def _render_saved_conversation_delete(db: Database) -> None:
    cid = st.session_state.get("voice_conversation_id")
    if not cid:
        return
    confirm = st.checkbox("Confirm delete current saved voice conversation", key="voice_delete_current_confirm")
    if st.button("Delete saved conversation", key="voice_delete_current", disabled=not confirm):
        db.delete_voice_conversation(str(cid))
        st.session_state["voice_conversation_id"] = None
        st.session_state["voice_save_confirmed"] = False
        st.success("Saved voice conversation deleted.")
        _rerun()


def _render_error_controls() -> None:
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Try again", key="voice_retry", use_container_width=True):
            _set_phase("idle")
            _clear_pending()
            _rerun()
    with col2:
        if st.button("Switch to text chat", key="voice_error_to_chat", use_container_width=True):
            st.switch_page("app_pages/chat.py")


def _transcribe_payload(controller: VoiceController, payload, *, stt_model: str) -> None:
    try:
        result = controller.transcribe(payload, model_name=stt_model, language="en")
    except (SpeechToTextError, VoiceInputError) as exc:
        _set_phase("error", error=str(exc))
        _clear_pending()
        return
    except Exception as exc:
        _set_phase("error", error=f"Speech recognition failed: {exc}")
        _clear_pending()
        return

    st.session_state["voice_pending_payload"] = payload
    st.session_state["voice_pending_transcript"] = result.text
    st.session_state["voice_pending_confidence"] = result.confidence
    st.session_state["voice_pending_emotion"] = None
    st.session_state["voice_pending_emotion_source"] = None
    _set_phase("review")


def _handle_component_value(value: dict, *, controller: VoiceController, settings: Settings) -> None:
    kind = value.get("kind")
    if kind == "recording":
        if not claim_recording(str(value.get("recording_id", ""))):
            return
        try:
            payload = validate_component_recording(
                value,
                max_bytes=10 * 1024 * 1024,
                max_duration=float(st.session_state.get("voice_max_seconds", 90)),
            )
        except VoiceInputError as exc:
            _set_phase("error", error=str(exc))
            _clear_pending()
            _rerun()
            return
        _transcribe_payload(controller, payload, stt_model=st.session_state.get("stt_model", settings.stt_model))
        _rerun()
        return

    if kind == "error":
        code = str(value.get("code", ""))
        message = str(value.get("message", "The microphone did not work."))
        _set_phase("error", error=message)
        if code in {"permission_denied", "no_device", "unsupported"}:
            st.session_state["voice_recorder_mode"] = "native"
        _rerun()
        return

    if kind in {"stop_playback", "playback_ended"}:
        if st.session_state.get("voice_phase") == "speaking":
            _set_phase("idle")
            _rerun()


def _handle_native_audio(audio, *, controller: VoiceController, settings: Settings) -> None:
    if audio is None:
        return
    marker = f"native:{getattr(audio, 'name', '')}:{len(audio.getvalue())}"
    if not claim_recording(marker):
        return
    try:
        payload = validate_native_recording(
            audio,
            max_bytes=10 * 1024 * 1024,
            max_duration=float(st.session_state.get("voice_max_seconds", 90)),
        )
    except VoiceInputError as exc:
        _set_phase("error", error=str(exc))
        _clear_pending()
        _rerun()
        return
    _transcribe_payload(controller, payload, stt_model=st.session_state.get("stt_model", settings.stt_model))
    _rerun()


st.title("Voice Companion")
st.caption("Speak naturally. Audio is processed on this device and is not stored.")
safety_banner()

settings = get_settings()
db = get_database()
_init_voice_state()
voice_settings = load_voice_settings(db)
for key, value in voice_settings.items():
    st.session_state.setdefault(key, value)

if not consent_card(db):
    st.stop()

controller = _get_voice_controller(settings, db)
phase = st.session_state.get("voice_phase", "idle")
label, hint = state_label(phase)

with st.container(border=True):
    cols = st.columns([1.2, 1, 1, 1])
    with cols[0]:
        style_labels = {key: value["label"] for key, value in VOICE_STYLES.items()}
        current_style = st.session_state.get("voice_style", "empathetic")
        selected_style = st.selectbox(
            "Communication style",
            options=list(style_labels.keys()),
            format_func=lambda key: style_labels[key],
            index=list(style_labels.keys()).index(current_style) if current_style in style_labels else 0,
            key="voice_style_select",
        )
        if selected_style != st.session_state.get("voice_style"):
            st.session_state["voice_style"] = selected_style
            save_voice_setting(db, "voice_style", selected_style)
    with cols[1]:
        save_default = st.session_state.get("voice_save_transcripts", "0") == "1"
        can_toggle_save = not st.session_state.get("voice_save_confirmed")
        save_choice = st.toggle(
            "Save transcripts",
            value=save_default,
            disabled=not can_toggle_save,
            help="When on, new voice transcripts are saved locally on this device.",
            key="voice_save_toggle",
        )
        if can_toggle_save:
            save_voice_setting(db, "voice_save_transcripts", "1" if save_choice else "0")
            st.session_state["voice_save_transcripts"] = "1" if save_choice else "0"
    with cols[2]:
        voice_on = st.toggle(
            "Spoken replies",
            value=st.session_state.get("voice_enabled", "1") == "1",
            key="voice_enabled_toggle",
        )
        save_voice_setting(db, "voice_enabled", "1" if voice_on else "0")
        st.session_state["voice_enabled"] = "1" if voice_on else "0"
    with cols[3]:
        st.page_link("app_pages/settings.py", label="Voice settings", icon=":material/settings:")

st.markdown(f"### {label}")
st.caption(hint)

stage = st.container(border=True)
with stage:
    recorder_mode = st.session_state.get("voice_recorder_mode") or st.session_state.get("voice_recorder", "premium")
    show_premium = recorder_mode == "premium"
    audio_b64 = None
    audio_mime = "audio/wav"
    last_turn = st.session_state.get("voice_last_turn")
    if isinstance(last_turn, dict) and last_turn.get("audio"):
        import base64

        audio_b64 = base64.b64encode(last_turn["audio"]).decode("ascii")
        audio_mime = last_turn.get("audio_mime") or "audio/wav"

    if show_premium:
        component_value = render_voice_recorder(
            phase=phase,
            audio_b64=audio_b64,
            audio_mime=audio_mime,
            play_token=st.session_state.get("voice_play_token", 0),
            autoplay=st.session_state.get("voice_autoplay", "1") == "1" and st.session_state.get("voice_enabled", "1") == "1",
            max_seconds=int(st.session_state.get("voice_max_seconds", "90") or 90),
            compact=False,
            error=st.session_state.get("voice_error", ""),
            key="voice_companion_recorder",
        )
        if isinstance(component_value, dict):
            _handle_component_value(component_value, controller=controller, settings=settings)
            phase = st.session_state.get("voice_phase", "idle")
            label, hint = state_label(phase)
    else:
        st.caption("Using the built-in browser recorder.")

    with st.expander("Trouble recording? Use the browser recorder", expanded=recorder_mode == "native"):
        native_audio = st.audio_input("Record a message", key="voice_native_input")
        if native_audio is not None:
            _handle_native_audio(native_audio, controller=controller, settings=settings)
            phase = st.session_state.get("voice_phase", "idle")

if st.session_state.get("voice_error"):
    st.error(st.session_state["voice_error"])

pending_transcript = st.session_state.get("voice_pending_transcript", "")
if phase == "review" and pending_transcript:
    st.subheader("I heard")
    edited = st.text_area(
        "Review and edit before sending",
        value=pending_transcript,
        key="voice_transcript_edit",
        height=110,
    )
    confidence = st.session_state.get("voice_pending_confidence", "unknown")
    st.caption(f"Transcript confidence: {confidence}. You can edit this before sending.")
    c1, c2, c3 = st.columns(3)
    with c1:
        send = st.button("Send", type="primary", use_container_width=True, key="voice_send")
    with c2:
        record_again = st.button("Record again", use_container_width=True, key="voice_record_again")
    with c3:
        clear = st.button("Clear", use_container_width=True, key="voice_clear")
    if record_again:
        _clear_pending()
        _set_phase("idle")
        _rerun()
    if clear:
        _clear_pending()
        _set_phase("idle")
        _rerun()
    if send:
        text = (edited or "").strip()
        if not text:
            st.warning("Please enter or record a message before sending.")
        else:
            _set_phase("thinking")
            try:
                history = [m for m in st.session_state.get("messages", []) if isinstance(m, dict)]
                turn = controller.respond(
                    text,
                    history=history,
                    context=build_personal_context(db).prompt_block(),
                    style=st.session_state.get("voice_style", "empathetic"),
                    save=st.session_state.get("voice_save_transcripts", "0") == "1",
                    conversation_id=st.session_state.get("voice_conversation_id"),
                    mode="companion",
                )
            except ChatbotError as exc:
                _set_phase("error", error=str(exc))
                _rerun()
            except Exception as exc:
                _set_phase("error", error=f"The voice companion could not respond: {exc}")
                _rerun()
            else:
                user_message = {"role": "user", "content": turn.user_text, "source": "voice"}
                assistant_message = {
                    "role": "assistant",
                    "content": turn.reply.text,
                    "source": "voice",
                    "emotion": turn.reply.emotion,
                    "safety": turn.reply.safety_level,
                    "support_message": turn.reply.support_message,
                }
                st.session_state.setdefault("messages", []).extend([user_message, assistant_message])
                st.session_state["voice_last_turn"] = {
                    "user_text": turn.user_text,
                    "text": turn.reply.text,
                    "crisis": turn.reply.crisis,
                    "safety_level": turn.reply.safety_level,
                    "support_message": turn.reply.support_message,
                    "emotion": turn.reply.emotion,
                    "emotion_source": turn.reply.emotion_source,
                    "audio": turn.audio,
                    "audio_mime": turn.audio_mime,
                    "tts_error": turn.tts_error,
                }
                if turn.saved and turn.conversation_id:
                    st.session_state["voice_conversation_id"] = turn.conversation_id
                    st.session_state["voice_save_confirmed"] = True
                st.session_state["voice_play_token"] = int(st.session_state.get("voice_play_token", 0)) + 1
                _clear_pending()
                if st.session_state.get("voice_enabled", "1") == "1" and turn.audio:
                    _set_phase("speaking")
                else:
                    _set_phase("idle")
                _rerun()

last_turn = st.session_state.get("voice_last_turn")
if isinstance(last_turn, dict) and last_turn.get("text"):
    st.subheader("Companion reply")
    st.write(last_turn["text"])
    safety_level = last_turn.get("safety_level")
    support = last_turn.get("support_message")
    if safety_level in {"crisis", "concern"}:
        render_safety(safety_level)
        if safety_level == "concern" and support:
            st.info(
                support,
                icon=":material/diversity:",
                title="Support resources",
            )
    emotion = last_turn.get("emotion")
    source = last_turn.get("emotion_source")
    if emotion is not None and source:
        primary = getattr(emotion, "primary", None) or "neutrality"
        label_prefix = "Text estimate" if source != "explicit" else "You expressed"
        certainty = "uncertain" if source == "uncertain" else "possible"
        st.caption(
            f"{label_prefix}: {primary} ({certainty}, from transcript text only; not a diagnosis)."
        )
    if last_turn.get("tts_error"):
        st.warning("The reply is shown as text because spoken playback was not available.")
    if last_turn.get("audio") and st.session_state.get("voice_enabled", "1") == "1":
        st.audio(last_turn["audio"], format=last_turn.get("audio_mime") or "audio/wav")
    r1, r2, r3 = st.columns(3)
    with r1:
        if st.button("Record next", key="voice_record_next", use_container_width=True):
            _set_phase("idle")
            _rerun()
    with r2:
        if st.button("Stop speaking", key="voice_stop_speaking", use_container_width=True):
            _set_phase("idle")
            _rerun()
    with r3:
        if st.button("Switch to text chat", key="voice_reply_to_chat", use_container_width=True):
            st.switch_page("app_pages/chat.py")

if phase == "error":
    _render_error_controls()

st.subheader("Recent turns")
recent = [m for m in st.session_state.get("messages", []) if isinstance(m, dict)][-6:]
if not recent:
    st.caption("No voice conversation yet. Your messages stay in this session unless you choose to save transcripts.")
else:
    for message in recent[-3:]:
        role = "You" if message.get("role") == "user" else "Companion"
        st.markdown(f"**{role}:** {message.get('content', '')}")

with st.container(border=True):
    st.subheader("Conversation controls")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("End conversation", key="voice_end", use_container_width=True):
            _end_conversation(db)
            _rerun()
    with c2:
        if st.button("Mute / stop speaking", key="voice_mute", use_container_width=True):
            _set_phase("idle")
            _rerun()
    with c3:
        if st.button("Open text chat", key="voice_open_chat", use_container_width=True):
            st.switch_page("app_pages/chat.py")
    _render_saved_conversation_delete(db)

with st.expander("Saved voice conversations", expanded=False):
    render_saved_conversations(db)

st.caption(
    "Privacy: the microphone is used only when you record. Audio is processed "
    "locally for transcription and is not stored. Transcript saving is optional "
    "and local. Mental Health Buddy is a wellness companion, not a therapist or "
    "emergency service. Emotion labels are uncertain text estimates, not diagnoses."
)
