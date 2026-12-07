"""Guided, structured reflection on an automatic thought."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.ollama_client import OllamaError
from modules.thought_reframer import generate_alternative_perspective
from utils.app_state import get_chatbot, get_database
from utils.helpers import format_timestamp
from utils.ui import privacy_caption

db = get_database()
patterns = (
    "Catastrophizing",
    "Overgeneralisation",
    "All-or-nothing thinking",
    "Mind reading",
    "Discounting positives",
    "Emotional reasoning",
    "Personalisation",
    "Should statements",
)
pattern_options = [pattern.lower() for pattern in patterns]

header_copy, header_photo = st.columns([1.35, 1])
with header_copy:
    st.title("Thought Reframer", icon=":material/psychology:")
    st.caption(
        "A private, step-by-step reflection to explore an automatic thought. "
        "You choose what to write and whether to use any suggestion."
    )
with header_photo:
    st.image(
        str(Path(__file__).resolve().parents[1] / "assets" / "journal-reflection.jpg"),
        caption="Take a moment to reflect at your own pace.",
        alt="Open notebook and fountain pen on a wooden desk",
        width="stretch",
    )
st.info(
    "This guided reflection is a wellness tool, not psychotherapy or a substitute "
    "for support from a qualified professional.",
    icon=":material/info:",
)

saved_exercises = db.get_thought_reframing_exercises()
if saved_exercises:
    st.subheader("Previous exercises")
    for exercise in saved_exercises:
        heading = (
            f"{str(exercise['created_at'])[:10]} · "
            f"{str(exercise['automatic_thought'])[:70]}"
        )
        with st.expander(heading):
            st.markdown(f"**Situation**  \n{exercise['situation']}")
            st.markdown(f"**Automatic thought**  \n{exercise['automatic_thought']}")
            st.caption(
                f"Emotion: {exercise['emotion']} · "
                f"Intensity: {exercise['emotion_intensity']}/10"
            )
            st.markdown(
                f"**Balanced perspective**  \n{exercise['alternative_perspective']}"
            )
            if exercise["thinking_patterns"]:
                st.caption(
                    "Possible thinking patterns: "
                    + ", ".join(exercise["thinking_patterns"])
                )
            if exercise["reflection"]:
                st.markdown(f"**Reflection**  \n{exercise['reflection']}")
            st.caption(
                "Saved " + format_timestamp(str(exercise["created_at"]))
            )
            controls = st.columns(2)
            if controls[0].button(
                "Edit",
                key=f"edit_thought_{exercise['id']}",
                icon=":material/edit:",
                width="stretch",
            ):
                st.session_state["editing_thought_reframing_id"] = int(exercise["id"])
                st.session_state["thought_form_revision"] = (
                    int(st.session_state.get("thought_form_revision", 0)) + 1
                )
                st.rerun()
            if controls[1].button(
                "Delete",
                key=f"delete_thought_{exercise['id']}",
                icon=":material/delete:",
                width="stretch",
            ):
                db.delete_thought_reframing(int(exercise["id"]))
                if st.session_state.get("editing_thought_reframing_id") == int(
                    exercise["id"]
                ):
                    st.session_state.pop("editing_thought_reframing_id", None)
                st.success("Exercise deleted.")
                st.rerun()

editing_id = st.session_state.get("editing_thought_reframing_id")
editing = db.get_thought_reframing(int(editing_id)) if editing_id else None
revision = int(st.session_state.get("thought_form_revision", 0))
form_suffix = f"{editing['id'] if editing else 'new'}_{revision}"
alternative_key = f"thought_alternative_{form_suffix}"
ready_key = f"thought_ready_{form_suffix}"
answers_key = f"thought_answers_{form_suffix}"
st.session_state.setdefault(ready_key, False)
ready = bool(st.session_state[ready_key])
st.session_state.setdefault(
    answers_key,
    {
        "situation": str(editing["situation"]) if editing else "",
        "automatic_thought": str(editing["automatic_thought"]) if editing else "",
        "emotion": str(editing["emotion"]) if editing else "",
        "emotion_intensity": int(editing["emotion_intensity"]) if editing else 5,
        "evidence_for": str(editing["evidence_for"]) if editing else "",
        "evidence_against": str(editing["evidence_against"]) if editing else "",
        "thinking_patterns": list(editing["thinking_patterns"]) if editing else [],
    },
)
answers = st.session_state[answers_key]
form_defaults = {
    f"thought_situation_{form_suffix}": answers["situation"],
    f"thought_auto_{form_suffix}": answers["automatic_thought"],
    f"thought_emotion_{form_suffix}": answers["emotion"],
    f"thought_intensity_{form_suffix}": answers["emotion_intensity"],
    f"thought_support_{form_suffix}": answers["evidence_for"],
    f"thought_challenge_{form_suffix}": answers["evidence_against"],
    f"thought_patterns_{form_suffix}": answers["thinking_patterns"],
    f"thought_usefulness_{form_suffix}": (
        str(editing["reflection_useful"]).title()
        if editing and editing["reflection_useful"] is not None
        else "Not answered"
    ),
    f"thought_reflection_{form_suffix}": str(editing["reflection"]) if editing else "",
}
for key, value in form_defaults.items():
    st.session_state.setdefault(key, value)
if alternative_key not in st.session_state and editing:
    st.session_state[alternative_key] = str(editing["alternative_perspective"])

with st.container(border=True):
    st.subheader(
        "Edit reflection" if editing else "A guided reflection",
        icon=":material/edit_note:",
    )
    if editing:
        st.caption("Update this saved exercise, or start a new one below.")
        if st.button("Start a new exercise", icon=":material/add:"):
            st.session_state.pop("editing_thought_reframing_id", None)
            st.session_state["thought_form_revision"] = revision + 1
            st.rerun()
    if ready and st.button(
        "Edit situation and evidence",
        key=f"thought_edit_inputs_{form_suffix}",
        icon=":material/edit:",
    ):
        st.session_state[ready_key] = False
        for field, key in {
            "situation": f"thought_situation_{form_suffix}",
            "automatic_thought": f"thought_auto_{form_suffix}",
            "emotion": f"thought_emotion_{form_suffix}",
            "emotion_intensity": f"thought_intensity_{form_suffix}",
            "evidence_for": f"thought_support_{form_suffix}",
            "evidence_against": f"thought_challenge_{form_suffix}",
            "thinking_patterns": f"thought_patterns_{form_suffix}",
        }.items():
            st.session_state[key] = answers[field]
        st.rerun()

    with st.form(f"thought_inputs_{form_suffix}"):
        st.markdown("#### Step 1 · What happened?")
        situation = st.text_area(
            "Describe the situation",
            disabled=ready,
            max_chars=4000,
            placeholder="Describe what happened, as you remember it.",
            key=f"thought_situation_{form_suffix}",
        )
        st.markdown("#### Step 2 · What thought came to mind?")
        automatic_thought = st.text_area(
            "Automatic thought",
            disabled=ready,
            max_chars=4000,
            placeholder="What went through your mind at the time?",
            key=f"thought_auto_{form_suffix}",
        )
        emotion_columns = st.columns(2, vertical_alignment="bottom")
        emotion = emotion_columns[0].text_input(
            "Emotion",
            disabled=ready,
            max_chars=80,
            placeholder="For example, anxious or disappointed",
            key=f"thought_emotion_{form_suffix}",
        )
        emotion_intensity = emotion_columns[1].slider(
            "Emotion intensity (1–10)",
            min_value=1,
            max_value=10,
            disabled=ready,
            key=f"thought_intensity_{form_suffix}",
        )
        st.markdown("#### Step 3 · Examine the thought")
        evidence_columns = st.columns(2)
        evidence_for = evidence_columns[0].text_area(
            "What supports the thought?",
            disabled=ready,
            max_chars=4000,
            key=f"thought_support_{form_suffix}",
        )
        evidence_against = evidence_columns[1].text_area(
            "What might challenge it?",
            disabled=ready,
            max_chars=4000,
            key=f"thought_challenge_{form_suffix}",
        )
        thinking_patterns = st.multiselect(
            "Possible thinking patterns (optional)",
            options=pattern_options,
            disabled=ready,
            format_func=lambda value: value.title(),
            help=(
                "These are possible ways of thinking to consider, not diagnoses. "
                "You can leave this blank."
            ),
            key=f"thought_patterns_{form_suffix}",
        )
        action_columns = st.columns(2)
        generate = action_columns[0].form_submit_button(
            "Explore another perspective",
            icon=":material/auto_awesome:",
            width="stretch",
            disabled=ready,
        )
        continue_without_ai = action_columns[1].form_submit_button(
            "Continue without AI",
            icon=":material/arrow_forward:",
            width="stretch",
            disabled=ready,
        )

    if generate or continue_without_ai:
        answers = {
            "situation": situation,
            "automatic_thought": automatic_thought,
            "emotion": emotion,
            "emotion_intensity": emotion_intensity,
            "evidence_for": evidence_for,
            "evidence_against": evidence_against,
            "thinking_patterns": thinking_patterns,
        }
        st.session_state[answers_key] = answers
        try:
            if not situation.strip() or not automatic_thought.strip() or not emotion.strip():
                raise ValueError(
                    "Complete the situation, automatic thought, and emotion before "
                    "continuing."
                )
            suggestion = (
                generate_alternative_perspective(get_chatbot().client, answers)
                if generate
                else None
            )
        except (OllamaError, ValueError) as exc:
            st.error(f"Could not continue: {exc}", icon=":material/error:")
        else:
            if suggestion:
                st.session_state[alternative_key] = suggestion
                st.success(
                    "A draft is ready. It is optional and can be edited below.",
                    icon=":material/check:",
                )
            st.session_state[ready_key] = True
            st.rerun()

    save = False
    alternative = ""
    usefulness = "Not answered"
    usefulness_options = {
        "Not answered": None,
        "Yes": "yes",
        "Somewhat": "somewhat",
        "No": "no",
    }
    if ready:
        st.markdown("#### Step 4 · Explore another perspective")
        if not st.session_state.get(alternative_key):
            st.caption(
                "Write your own perspective here, or ask the local model above. "
                "It does not need to be positive—just fair and grounded."
            )
        with st.form(f"thought_save_{form_suffix}"):
            alternative = st.text_area(
                "Balanced alternative perspective",
                max_chars=4000,
                placeholder="A perspective that allows for the difficult parts and any uncertainty…",
                key=alternative_key,
            )
            st.markdown("#### Step 5 · Reflection")
            usefulness = st.selectbox(
                "Does this alternative perspective feel useful?",
                list(usefulness_options),
                key=f"thought_usefulness_{form_suffix}",
            )
            reflection = st.text_area(
                "Anything you want to remember? (optional)",
                max_chars=4000,
                key=f"thought_reflection_{form_suffix}",
            )
            save = st.form_submit_button(
                "Save changes" if editing else "Save exercise",
                icon=":material/save:",
                type="primary",
                width="stretch",
            )

    if save:
        try:
            if not alternative.strip():
                raise ValueError(
                    "Write or generate an alternative perspective before saving."
                )
            submitted_answers = st.session_state[answers_key]
            values = (
                submitted_answers["situation"],
                submitted_answers["automatic_thought"],
                submitted_answers["emotion"],
                submitted_answers["emotion_intensity"],
                submitted_answers["evidence_for"],
                submitted_answers["evidence_against"],
                submitted_answers["thinking_patterns"],
                alternative,
                usefulness_options[usefulness],
                reflection,
            )
            if editing:
                db.update_thought_reframing(int(editing["id"]), *values)
                st.session_state.pop("editing_thought_reframing_id", None)
                message = "Exercise updated."
            else:
                db.add_thought_reframing(*values)
                message = "Exercise saved."
        except ValueError as exc:
            st.error(str(exc), icon=":material/error:")
        else:
            st.session_state["thought_form_revision"] = revision + 1
            st.success(message, icon=":material/check:")
            st.rerun()

privacy_caption()
