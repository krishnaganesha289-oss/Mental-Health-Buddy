"""AI Companion: local conversation with transparent emotion and safety signals."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import streamlit as st

from core.chatbot import ChatbotError
from modules.emotion_detector import detect_emotion
from modules.personalization import build_personal_context
from modules.safety import assess_safety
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

st.title("AI Companion", icon=":material/chat:")
st.caption(
    "A private conversation with a local AI wellness companion. It is not a "
    "therapist, cannot diagnose you, and is not an emergency service."
)

safety_banner()

if context.has_context:
    parts = []
    if context.mood_summary:
        parts.append("recent mood summary")
    if context.memory_summary:
        parts.append("your approved memories")
    st.caption(
        f"Personalisation in use: {', '.join(parts)}. Journal text and raw chat are never used."
    )
else:
    st.caption(
        "Personalisation: this conversation only. You can add approved memories "
        "in the Memories page at any time."
    )

with st.container(horizontal=True, horizontal_alignment="right"):
    if st.button(
        "Clear conversation",
        icon=":material/delete:",
        key="clear_chat",
        width="content",
    ):
        st.session_state.messages = []
        st.session_state.pop("suggestion_pills", None)
        st.rerun()

for message in st.session_state.messages:
    with st.chat_message(str(message.get("role", "assistant"))):
        st.write(str(message.get("content", "")))
        render_emotion(message.get("emotion"))
        render_safety(message.get("safety_level"))
        if message.get("support_message") and not message.get("crisis"):
            st.info(
                str(message["support_message"]),
                icon=":material/diversity:",
                title="Support resources",
            )

prompt: str | None = st.chat_input("Tell me what's on your mind…", key="chat_prompt")
suggestion_slot = st.empty()
if not st.session_state.messages:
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

if prompt:
    suggestion_slot.empty()
    assessment = assess_safety(prompt)
    emotion = None
    if not assessment.is_crisis:
        try:
            emotion = detect_emotion(
                prompt,
                backend=settings.emotion_backend,
                model_name=settings.emotion_model,
            )
        except Exception:
            emotion = None

    user_message: dict[str, Any] = {
        "role": "user",
        "content": prompt,
        "emotion": emotion.as_dict() if emotion else None,
        "safety_level": assessment.level,
    }
    st.session_state.messages.append(user_message)
    with st.chat_message("user"):
        st.write(prompt)
        render_emotion(user_message["emotion"])
        render_safety(assessment.level)

    history = [
        {"role": str(turn.get("role", "")), "content": str(turn.get("content", ""))}
        for turn in st.session_state.messages[:-1]
    ]
    with st.chat_message("assistant"):
        with st.spinner("Thinking locally…"):
            try:
                reply = get_chatbot().respond(
                    prompt,
                    history=history,
                    context=context.prompt_block(),
                    emotion=emotion,
                )
            except ChatbotError as exc:
                st.session_state.messages.pop()
                st.error(str(exc), icon=":material/error:")
            else:
                st.write(reply.text)
                support = None if reply.crisis else reply.support_message
                if support:
                    st.info(
                        support,
                        icon=":material/diversity:",
                        title="Support resources",
                    )
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": reply.text,
                        "emotion": reply.emotion.as_dict() if reply.emotion else None,
                        "crisis": reply.crisis,
                        "support_message": support,
                        "safety_level": reply.safety.level if reply.safety else None,
                    }
                )

st.caption(
    "Chat stays in this browser session and uses Ollama on this device. "
    "Emotion labels are text-based estimates, not a reading of your mental state."
)
