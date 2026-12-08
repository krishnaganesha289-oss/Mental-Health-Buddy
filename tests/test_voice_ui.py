from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_recorder_component_contains_required_protocol_hooks():
    html = (ROOT / "components" / "voice_recorder" / "index.html").read_text(encoding="utf-8")
    for token in [
        "streamlit:componentReady", "streamlit:setFrameHeight",
        "streamlit:setComponentValue", "streamlit:render",
        "getUserMedia", "MediaRecorder", "audio/webm", "pagehide",
        "visibilitychange", "ResizeObserver",
    ]:
        assert token in html
