"""Declare and render the self-contained voice recorder component."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parents[1] / "components" / "voice_recorder"
_recorder = components.declare_component("voice_recorder", path=str(_COMPONENT_DIR))


def render_voice_recorder(**props: Any) -> dict[str, Any] | None:
    """Render the recorder and return its last value.

    Streamlit keeps the last component value across reruns. Callers must
    de-duplicate recordings by ``recording_id`` before processing them.
    """
    key = props.pop("key", "voice_recorder")
    return _recorder(key=key, default=None, **props)
