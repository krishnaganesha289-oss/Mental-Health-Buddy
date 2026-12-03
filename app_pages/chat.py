"""AI Companion: local, empathetic conversation with safety screening."""

from __future__ import annotations

import streamlit as st

from core.chatbot import ChatbotError
from utils.app_state import get_chatbot

SUGGESTIONS = (
    "I've had a heavy day and don't want to pretend I'm fine.",
    "I can't switch off my thoughts at night.",
    "Something small went well today and I want to notice it.",
)


def _store_suggestion() -> None:
    st.session_state.pending_prompt = st.session_state.get("suggestion_pills")


st.title("AI Companion", icon=":material/chat:")
st.caption(
    "A private conversation with a local AI wellness companion. It is not a "
    "therapist, cannot diagnose you, and is not an emergency service."
)

header = st.container(horizontal=True, horizontal_alignment="stretch")
with header:
    st.write("")
with header:
    if st.button(
        "Clear conversation",
        icon=":material/delete:",
        key="clear_chat",
        width="content",
    ):
        st.session_state.messages = []
        st.session_state.suggestion_pills = None
        st.rerun()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

prompt = st.session_state.pop("pending_prompt", None)
if not st.session_state.messages:
    suggestion_slot = st.empty()
    with suggestion_slot:
        # Reset before the widget is created so a suggestion can be reused.
        st.session_state.suggestion_pills = None
        st.pills(
            "Need a starting point?",
            SUGGESTIONS,
            key="suggestion_pills",
            on_change=_store_suggestion,
            label_visibility="collapsed",
            width="stretch",
            wrap=True,
        )

if not prompt:
    prompt = st.chat_input("Tell me what's on your mind…")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    history = [dict(turn) for turn in st.session_state.messages[:-1]]
    with st.chat_message("assistant"):
        with st.spinner("Thinking locally…"):
            try:
                reply = get_chatbot().respond(prompt, history=history)
            except ChatbotError as exc:
                st.session_state.messages.pop()
                st.error(str(exc), icon=":material/error:")
            else:
                st.write(reply.text)
                st.session_state.messages.append(
                    {"role": "assistant", "content": reply.text}
                )
                if reply.crisis:
                    st.caption(
                        "You are not alone. Please contact one of the human "
                        "support options above or someone you trust nearby."
                    )

st.caption(
    "Your chat stays in this browser session and uses Ollama on this device. "
    "No conversation is uploaded to a third-party service."
)
