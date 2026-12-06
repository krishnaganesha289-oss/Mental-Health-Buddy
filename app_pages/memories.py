"""User-controlled persistent memories."""

from __future__ import annotations

import streamlit as st

from modules.memory import (
    MAX_MEMORY_LENGTH,
    MEMORY_CATEGORIES,
    add_memory,
    clear_memories,
    delete_memory,
    has_memory_consent,
    list_memories,
    set_memory_consent,
    update_memory,
)
from utils.app_state import get_database
from utils.ui import privacy_caption

db = get_database()

st.title("Memories", icon=":material/bookmarks:")
st.caption(
    "Memories are small, user-approved facts that can help the AI companion keep "
    "context. They are separate from chat history and are never saved silently."
)

consent = has_memory_consent(db)
with st.container(border=True):
    st.subheader("Memory consent", icon=":material/lock:")
    st.write(
        "When memory is off, nothing is saved. Turning memory on or off clears any "
        "stored memories so you stay in control."
    )
    new_consent = st.toggle("Allow approved memories", value=consent)
    if new_consent != consent:
        set_memory_consent(db, new_consent)
        st.success(
            "Memory is now enabled." if new_consent else "Memory disabled and stored memories cleared.",
            icon=":material/check:",
        )
        st.rerun()
    st.caption("Saved memories are local, editable, and deletable at any time.")

if not has_memory_consent(db):
    st.info(
        "Memory is currently off. Enable consent above to save a memory.",
        icon=":material/info:",
    )
    privacy_caption()
    st.stop()

editing_id = st.session_state.get("editing_memory_id")
memories = list_memories(db)
editing = next((item for item in memories if int(item["id"]) == int(editing_id)), None) if editing_id else None

with st.container(border=True):
    st.subheader("Add a memory" if editing is None else "Edit memory", icon=":material/add:")
    with st.form("memory_form", clear_on_submit=not editing):
        content = st.text_area(
            "Memory",
            value=str(editing["content"]) if editing else "",
            max_chars=MAX_MEMORY_LENGTH,
            placeholder="For example: 'Short breathing exercises help me when I feel anxious.'",
        )
        category = st.selectbox(
            "Category",
            options=list(MEMORY_CATEGORIES),
            index=list(MEMORY_CATEGORIES).index(str(editing["category"])) if editing and editing.get("category") in MEMORY_CATEGORIES else MEMORY_CATEGORIES.index("other"),
        )
        actions = st.columns(2)
        save = actions[0].form_submit_button("Save memory", icon=":material/check:", width="stretch")
        cancel = actions[1].form_submit_button(
            "Cancel edit", icon=":material/close:", width="stretch", disabled=editing is None
        )
    if cancel:
        st.session_state.pop("editing_memory_id", None)
        st.rerun()
    if save:
        try:
            if editing is None:
                add_memory(db, content, category)
            else:
                update_memory(db, int(editing["id"]), content, category)
        except (ValueError, PermissionError) as exc:
            st.error(str(exc), icon=":material/error:")
        else:
            st.session_state.pop("editing_memory_id", None)
            st.success("Memory saved.", icon=":material/check:")
            st.rerun()

st.subheader("Saved memories")
if not memories:
    st.caption("No memories saved yet.")
else:
    for memory in memories:
        with st.container(border=True):
            st.caption(str(memory.get("category", "other")))
            st.write(str(memory["content"]))
            controls = st.columns(2)
            if controls[0].button(
                "Edit", key=f"edit_memory_{memory['id']}", icon=":material/edit:", width="stretch"
            ):
                st.session_state["editing_memory_id"] = int(memory["id"])
                st.rerun()
            if controls[1].button(
                "Delete", key=f"delete_memory_{memory['id']}", icon=":material/delete:", width="stretch"
            ):
                delete_memory(db, int(memory["id"]))
                if st.session_state.get("editing_memory_id") == int(memory["id"]):
                    st.session_state.pop("editing_memory_id", None)
                st.success("Memory deleted.")
                st.rerun()

if memories:
    with st.expander("Clear all memories", icon=":material/delete_sweep:"):
        st.warning("This removes every saved memory. It cannot be undone.")
        if st.button("Delete all memories", icon=":material/delete_forever:", type="secondary"):
            count = clear_memories(db)
            st.success(f"Deleted {count} memories.")
            st.rerun()

privacy_caption()
