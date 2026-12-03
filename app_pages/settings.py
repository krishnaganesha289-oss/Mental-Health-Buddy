"""Settings and connection status: transparent, local-only configuration."""

from __future__ import annotations

import streamlit as st

from core.ollama_client import OllamaError
from utils.app_state import get_chatbot, get_database, get_settings

settings = get_settings()
db = get_database()

st.title("Settings", icon=":material/settings:")
st.caption(
    "Mental Health Buddy runs locally. Configuration comes from your "
    "environment or a local `.env` file; nothing is sent to an external service."
)

with st.container(border=True):
    st.markdown("#### Local configuration")
    st.text_input("Ollama host", value=settings.ollama_host, disabled=True)
    st.text_input("Ollama model", value=settings.ollama_model, disabled=True)
    st.text_input("Request timeout (seconds)", value=str(settings.request_timeout), disabled=True)
    st.text_input("Local database", value=str(settings.db_path.resolve()), disabled=True)
    st.caption(
        "To override these, set `MHB_OLLAMA_HOST`, `MHB_OLLAMA_MODEL`, "
        "`MHB_REQUEST_TIMEOUT`, `MHB_DB_PATH`, or `MHB_MAX_HISTORY` before starting the app."
    )

with st.container(border=True):
    st.markdown("#### Ollama connection")
    st.caption("Checks the local Ollama server and confirms the configured model is installed.")
    if st.button("Check connection", icon=":material/wifi:", width="content"):
        try:
            client = get_chatbot().client
            models = client.list_model_names()
            client.ensure_model()
        except OllamaError as exc:
            st.error(str(exc), icon=":material/error:")
        else:
            st.success(
                f"Connected to Ollama. '{settings.ollama_model}' is available.",
                icon=":material/check:",
            )
            st.caption("Installed models: " + ", ".join(models))

with st.container(border=True):
    st.markdown("#### Privacy and safety")
    st.write(
        "- **Not a professional.** This app is an AI wellness companion, not a psychologist, "
        "therapist, or doctor. It does not diagnose mental health conditions.\n"
        "- **Not for emergencies.** If you are in immediate danger, call your local emergency "
        "number or a crisis line such as 988 in the US and Canada.\n"
        "- **Local by default.** Chat lives in the browser session; mood check-ins are stored in "
        f"`{settings.db_path}` on this device.\n"
        "- **Crisis handling.** Messages with self-harm or suicide language bypass the model and "
        "receive fixed human-support resources."
    )
