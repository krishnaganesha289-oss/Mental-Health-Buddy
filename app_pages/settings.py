"""Settings, privacy controls, and local system status."""

from __future__ import annotations

import streamlit as st

from core.chatbot import VOICE_STYLES
from core.ollama_client import OllamaError
from modules.speech_to_text import (
    SpeechToTextError,
    prepare_model,
    stt_status,
)
from modules.text_to_speech import (
    TextToSpeechError,
    list_tts_voices,
    piper_voice_ready,
    prepare_piper_voice,
    pyttsx3_available,
    synthesize_speech,
    tts_status,
)
from utils.app_state import get_chatbot, get_database, get_settings
from utils.ui import safety_banner
from utils.voice_ui import load_voice_settings, save_voice_setting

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
    voice = load_voice_settings(db)
    tts = tts_status()

    st.markdown("**Language**")
    st.caption(
        "English (US) only in this build. Other languages are not shown because "
        "the bundled recognition and voice models are English-only."
    )

    st.markdown("**Microphone permission**")
    voice_consent = db.get_consent("voice_microphone")
    if voice_consent:
        st.success(
            "Microphone voice mode is enabled on this device.", icon=":material/check:"
        )
        if st.button(
            "Revoke microphone consent",
            icon=":material/mic_off:",
            key="vs_revoke_consent",
        ):
            db.set_consent("voice_microphone", False)
            st.session_state["voice_consent_revoked"] = True
            st.success(
                "Microphone consent revoked. Voice pages will ask again before "
                "recording.",
                icon=":material/check:",
            )
            st.rerun()
    else:
        st.info(
            "Microphone voice mode is off. Recording never starts on its own, "
            "and audio is processed locally for transcription without being "
            "stored.",
            icon=":material/mic_off:",
        )
        agreed = st.checkbox(
            "I allow microphone voice mode on this device.",
            key="vs_allow_mic_consent",
        )
        if st.button(
            "Enable microphone",
            type="primary",
            disabled=not agreed,
            key="vs_allow_mic",
        ):
            db.set_consent("voice_microphone", True)
            st.success(
                "Microphone voice mode enabled on this device.",
                icon=":material/check:",
            )
            st.rerun()
        st.caption(
            "You can keep using text chat without enabling the microphone."
        )

    st.markdown("**Reply behaviour**")
    st.session_state.setdefault(
        "vs_enabled", voice["voice_enabled"] == "1"
    )
    st.session_state.setdefault(
        "vs_autoplay", voice["voice_autoplay"] == "1"
    )
    st.session_state.setdefault(
        "vs_save_default", voice["voice_save_transcripts"] == "1"
    )
    enabled = st.toggle(
        "Enable spoken replies",
        key="vs_enabled",
        help="Speak companion replies locally with text-to-speech.",
    )
    autoplay = st.toggle(
        "Autoplay spoken replies",
        key="vs_autoplay",
        help="Play a reply as soon as it is ready.",
    )
    save_default = st.toggle(
        "Save new voice conversations by default",
        key="vs_save_default",
        help="When on, new voice transcripts are saved locally. You can still "
        "turn saving off in a conversation.",
    )
    save_voice_setting(db, "voice_enabled", "1" if enabled else "0")
    save_voice_setting(db, "voice_autoplay", "1" if autoplay else "0")
    save_voice_setting(
        db, "voice_save_transcripts", "1" if save_default else "0"
    )

    style_labels = {key: value["label"] for key, value in VOICE_STYLES.items()}
    st.session_state.setdefault(
        "vs_style",
        voice["voice_style"] if voice["voice_style"] in style_labels else "empathetic",
    )
    selected_style = st.selectbox(
        "Default communication style",
        options=list(style_labels.keys()),
        format_func=lambda key: style_labels[key],
        key="vs_style",
    )
    save_voice_setting(db, "voice_style", selected_style)

    st.session_state.setdefault("vs_speed", float(voice["voice_speed"]))
    speed = st.slider(
        "Speech speed",
        min_value=0.8,
        max_value=1.3,
        step=0.05,
        key="vs_speed",
        help="Slower speech can be easier to follow.",
    )
    save_voice_setting(db, "voice_speed", f"{float(speed):.1f}")

    engine_labels = {
        "auto": "Auto (best available)",
        "piper": "Piper neural voice",
        "system": "Windows system voice",
    }
    engine_options = ["auto"]
    if tts.get("piper_available"):
        engine_options.append("piper")
    if pyttsx3_available():
        engine_options.append("system")
    stored_engine = voice["voice_engine"]
    if stored_engine not in engine_options:
        stored_engine = "auto"
    st.session_state.setdefault("vs_engine", stored_engine)
    if st.session_state.get("vs_engine") not in engine_options:
        st.session_state["vs_engine"] = "auto"
    selected_engine = st.selectbox(
        "Speech engine",
        options=engine_options,
        format_func=lambda key: engine_labels.get(key, key),
        key="vs_engine",
    )
    save_voice_setting(db, "voice_engine", selected_engine)

    voice_options = list_tts_voices(
        selected_engine, base_dir=settings.piper_dir
    )
    option_ids: list[str] = []
    option_labels: list[str] = []
    for item in voice_options:
        label = item["name"]
        if item.get("engine") == "piper" and not item.get("prepared"):
            label = f"{label} (download on use)"
        option_ids.append(item["id"])
        option_labels.append(label)

    stored_voice_id = (
        voice["voice_system_id"]
        if selected_engine == "system"
        else f"piper:{voice['voice_name']}"
    )
    if stored_voice_id not in option_ids and option_ids:
        # Fall back to the first voice that works with this engine.
        stored_voice_id = option_ids[0]
    if option_ids:
        selected_index = (
            option_ids.index(stored_voice_id)
            if stored_voice_id in option_ids
            else 0
        )
        chosen_label = st.selectbox(
            "Voice",
            options=option_labels,
            index=selected_index,
            help="Unprepared neural voices download the first time they are used.",
        )
        chosen_id = option_ids[option_labels.index(chosen_label)]
        if chosen_id.startswith("piper:"):
            chosen_name = chosen_id.split(":", 1)[1]
            save_voice_setting(db, "voice_name", chosen_name)
            st.session_state["voice_name"] = chosen_name
        else:
            save_voice_setting(db, "voice_system_id", chosen_id)
            st.session_state["voice_system_id"] = chosen_id
    else:
        st.caption(
            "No selectable voices were detected for this engine. Install "
            "pyttsx3 or piper-tts to enable speech."
        )
        chosen_id = ""

    st.session_state.setdefault(
        "vs_recorder", voice["voice_recorder"]
    )
    recorder = st.selectbox(
        "Recorder",
        options=["premium", "native"],
        format_func=lambda key: (
            "Premium recorder (timer and level bars)"
            if key == "premium"
            else "Browser recorder (fallback)"
        ),
        key="vs_recorder",
    )
    save_voice_setting(db, "voice_recorder", recorder)

    piper_name = st.session_state.get("voice_name", settings.piper_voice)
    prepared = piper_voice_ready(piper_name, settings.piper_dir)
    st.markdown("**Neural voice model**")
    if not tts.get("piper_available"):
        st.caption(
            "Piper is not installed. The Windows system voice will be used. "
            "Install `piper-tts` to enable neural voices."
        )
    else:
        st.caption(
            f"Selected Piper voice: {piper_name}. "
            + (
                "It is prepared on this device."
                if prepared
                else "It downloads when you prepare it or use it the first time."
            )
        )
        if st.button(
            "Prepare neural voice",
            icon=":material/download:",
            key="vs_prepare_piper",
        ):
            with st.spinner("Downloading the neural voice..."):
                try:
                    prepare_piper_voice(piper_name, base_dir=settings.piper_dir)
                except TextToSpeechError as exc:
                    st.error(str(exc), icon=":material/error:")
                else:
                    st.success(
                        "Neural voice prepared on this device.",
                        icon=":material/check:",
                    )
                    st.rerun()

    if st.button(
        "Test voice", icon=":material/volume_up:", key="vs_test_voice"
    ):
        if selected_engine == "system":
            test_voice_id = (
                st.session_state.get("voice_system_id") or None
            )
        elif selected_engine == "piper":
            test_voice_id = f"piper:{piper_name}"
        else:
            test_voice_id = (
                f"piper:{piper_name}"
                if prepared
                else (st.session_state.get("voice_system_id") or None)
            )
        try:
            result = synthesize_speech(
                "This is how I will sound.",
                speed=float(speed),
                engine=selected_engine,
                voice_id=test_voice_id,
                piper_dir=settings.piper_dir,
            )
        except TextToSpeechError as exc:
            st.error(str(exc), icon=":material/volume_off:")
        else:
            st.audio(
                result.audio_bytes,
                format=result.mime_type,
                autoplay=True,
            )

    st.markdown("**Speech-to-text (local)**")
    st.session_state.setdefault("vs_stt_model", voice["stt_model"])
    stt_model_options = ["tiny.en", "tiny", "base.en", "base", "small.en", "small"]
    if st.session_state.get("vs_stt_model") not in stt_model_options:
        st.session_state["vs_stt_model"] = "base.en"
    selected_stt_model = st.selectbox(
        "Recognition model",
        options=stt_model_options,
        key="vs_stt_model",
    )
    save_voice_setting(db, "stt_model", selected_stt_model)
    stt = stt_status(selected_stt_model)
    st.write(f"Available: {'Yes' if stt['available'] else 'No'}")
    st.write(f"Engine: {stt['engine']}")
    st.write(f"Model: {stt['model']}")
    st.write(f"Model prepared on this device: {'Yes' if stt['model_cached'] else 'No'}")
    st.caption(stt["note"])
    if st.button(
        "Prepare speech recognition",
        icon=":material/download:",
        key="vs_prepare_stt",
    ):
        with st.spinner("Preparing the local speech recognition model..."):
            try:
                prepare_model(
                    selected_stt_model,
                    device=settings.stt_device,
                    compute_type=settings.stt_compute_type,
                )
            except SpeechToTextError as exc:
                st.error(str(exc), icon=":material/error:")
            else:
                st.success(
                    "Speech recognition model prepared on this device.",
                    icon=":material/check:",
                )
                st.rerun()

    st.caption(
        "Voice recordings are used for transcription only and are not saved. "
        "Transcript saving is optional and local."
    )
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
        "- **Voice.** Microphone use needs explicit consent, never records in the "
        "background, and does not store raw audio. Transcript saving is optional "
        "and local, and consent can be revoked on this page.\n"
        "- **Safety handling.** Crisis-language input bypasses the model and shows "
        "verified human-support resources."
    )

with st.container(border=True):
    st.subheader("Delete local data", icon=":material/delete_forever:")
    saved_voice_count = db.count_voice_conversations()
    st.warning(
        "This deletes mood check-ins, journal entries, saved memories, thought "
        "reframing exercises, wellness reports, saved voice conversations, "
        "profile details, and consent settings from this device. It cannot be "
        "undone."
    )
    st.caption(
        f"Saved voice conversations on this device: {saved_voice_count}."
    )
    st.caption(
        "This does not delete general interface preferences such as theme or "
        "page layout. You can revoke microphone consent on its own above "
        "without erasing any other data."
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
            if key.startswith(
                ("thought_", "report_", "wellness_report_", "voice_")
            ):
                st.session_state.pop(key, None)
        st.success(
            "Local data erased: "
            f"{counts['moods']} mood entries, {counts['journal']} journal entries, "
            f"{counts['memories']} memories, "
            f"{counts['thought_reframing']} thought exercises, "
            f"{counts['wellness_reports']} reports, and "
            f"{counts['voice_conversations']} saved voice conversations.",
            icon=":material/check:",
        )
        st.rerun()
