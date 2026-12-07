"""Settings, privacy controls, and local system status."""

from __future__ import annotations

import streamlit as st

from core.ollama_client import OllamaError
from modules.speech_to_text import stt_status
from modules.text_to_speech import tts_status
from utils.app_state import get_chatbot, get_database, get_settings
from utils.ui import safety_banner

settings = get_settings()
db = get_database()

st.title("Settings", icon=":material/settings:")
st.caption(
    "Mental Health Buddy runs locally. Configuration comes from your environment "
    "or a local `.env` file."
)

with st.container(border=True):
    st.subheader("Local configuration", icon=":material/tune:")
    st.text_input("Ollama host", value=settings.ollama_host, disabled=True)
    st.text_input("Ollama model", value=settings.ollama_model, disabled=True)
    st.text_input(
        "Emotion backend",
        value=settings.emotion_backend,
        disabled=True,
        help="`auto` uses a local transformer when installed, otherwise the built-in lexicon.",
    )
    st.text_input("Emotion model", value=settings.emotion_model, disabled=True)
    st.text_input("Request timeout (seconds)", value=str(settings.request_timeout), disabled=True)
    st.text_input("Local database", value=str(settings.db_path.resolve()), disabled=True)
    st.caption(
        "Override with `MHB_OLLAMA_HOST`, `MHB_OLLAMA_MODEL`, `MHB_REQUEST_TIMEOUT`, "
        "`MHB_DB_PATH`, `MHB_MAX_HISTORY`, `MHB_EMOTION_BACKEND`, or `MHB_EMOTION_MODEL`."
    )

with st.container(border=True):
    st.subheader("Ollama connection", icon=":material/wifi:")
    st.caption("Checks the local Ollama server and confirms the configured model is installed.")
    if st.button("Check connection", icon=":material/wifi:", width="content"):
        import time
        started = time.perf_counter()
        try:
            client = get_chatbot().client
            models = client.list_model_names()
            client.ensure_model()
            elapsed = (time.perf_counter() - started) * 1000
        except OllamaError as exc:
            st.error(str(exc), icon=":material/error:")
            st.caption("Make sure Ollama is running and the model is pulled (e.g. ollama pull llama3.2:3b).")
        else:
            st.success(
                f"Connected to Ollama. '{settings.ollama_model}' is available. ({elapsed:.0f} ms)",
                icon=":material/check:",
            )
            st.caption("Installed models: " + ", ".join(models))
    st.caption("If Ollama is not running, start it with ollama serve in a terminal.")

safety_banner()


with st.container(border=True):
    st.subheader("Voice features", icon=":material/record_voice_over:")
    stt = stt_status()
    tts = tts_status()
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Speech-to-text (local)**")
        st.write(f"Available: {'Yes' if stt['available'] else 'No'}")
        st.write(f"Engine: {stt['engine']}")
        st.write(f"Model: {stt['model']}")
        st.caption(stt['note'])
    with c2:
        st.markdown("**Text-to-speech (local)**")
        st.write(f"Available: {'Yes' if tts['available'] else 'No'}")
        st.write(f"Engine: {tts['engine']}")
        if tts.get('voices'):
            st.caption(f"Voices detected: {len(tts['voices'])}")
        st.caption(tts['note'])
    st.caption("Voice recordings are used for transcription only and are not saved by default.")
with st.container(border=True):
    st.subheader("Privacy and data", icon=":material/shield_lock:")
    st.markdown(
        "- **Not a professional.** This app is an AI wellness companion, not a "
        "psychologist, therapist, or doctor. It does not diagnose mental health conditions.\n"
        "- **Not for emergencies.** It cannot contact emergency services or monitor you.\n"
        "- **Local by default.** Chat stays in this browser session; check-ins, journal "
        f"entries, and approved memories are stored in `{settings.db_path}` on this device.\n"
        "- **Your control.** You can edit or delete check-ins, journal entries, and memories. "
        "You can also erase local app data below.\n"
        "- **Safety handling.** Crisis-language input bypasses the model and shows "
        "verified human-support resources."
    )

with st.container(border=True):
    st.subheader("Delete local data", icon=":material/delete_forever:")
    st.warning(
        "This deletes mood check-ins, journal entries, saved memories, thought "
        "reframing exercises, wellness reports, and consent settings from this "
        "device. It cannot be undone."
    )
    confirm = st.checkbox("I understand this will permanently erase local app data.")
    if st.button(
        "Erase local data",
        icon=":material/delete_forever:",
        type="secondary",
        disabled=not confirm,
    ):
        counts = db.clear_all_user_data()
        st.session_state.messages = []
        st.session_state.pop("editing_checkin_id", None)
        st.session_state.pop("editing_journal_id", None)
        st.session_state.pop("editing_memory_id", None)
        st.session_state.pop("editing_thought_reframing_id", None)
        for key in list(st.session_state):
            if key.startswith(("thought_", "report_", "wellness_report_")):
                st.session_state.pop(key, None)
        st.success(
            "Local data erased: "
            f"{counts['moods']} mood entries, {counts['journal']} journal entries, "
            f"{counts['memories']} memories, "
            f"{counts['thought_reframing']} thought exercises, and "
            f"{counts['wellness_reports']} reports.",
            icon=":material/check:",
        )
        st.rerun()
