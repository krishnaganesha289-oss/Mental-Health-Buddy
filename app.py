"""Entry point for Mental Health Buddy.

Run with: ``streamlit run app.py`` from the project root using the project venv.
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Mental Health Buddy",
    page_icon=":material/self_improvement:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from utils.app_state import get_database, get_settings  # noqa: E402
from modules.profile import get_profile  # noqa: E402

# Conversation lives only in this browser session; no raw chat is persisted.
st.session_state.setdefault("messages", [])

settings = get_settings()
db = get_database()  # initialize local SQLite schema on first run
profile = get_profile(db)

st.markdown(
    """
    <style>
    :root {
        --mhb-lavender: #7470c8;
        --mhb-violet: #5f61a8;
        --mhb-blue: #87a9c9;
        --mhb-sage: #84988a;
        --mhb-teal: #547d78;
        --mhb-midnight: #263249;
        --mhb-ink: #263249;
        --mhb-muted: #697383;
        --mhb-border: rgba(51,59,73,.12);
        --mhb-card: rgba(255,255,255,.94);
        --mhb-bg: #f7f5ef;
    }
    .stApp {
        background:
            radial-gradient(circle at 88% 4%, rgba(116,112,200,.12), transparent 28rem),
            radial-gradient(circle at 8% 92%, rgba(132,152,138,.11), transparent 25rem),
            linear-gradient(180deg, rgba(255,255,255,.36), transparent 28rem),
            var(--mhb-bg);
        color: var(--mhb-ink);
        font-family: Inter, "SF Pro Display", "Segoe UI", sans-serif;
    }
    .stApp::before {
        content: "";
        position: fixed;
        width: 19rem;
        height: 19rem;
        right: -10rem;
        top: 32%;
        border-radius: 46% 54% 58% 42%;
        background: rgba(132,152,138,.07);
        pointer-events: none;
        z-index: 0;
    }
    .block-container {
        max-width: 1240px;
        padding-top: 2rem;
        padding-bottom: 4rem;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stToolbar"] { right: 1rem; }
    h1, h2, h3, h4, h5, h6 { color: var(--mhb-ink) !important; letter-spacing: -.025em; }
    h1 { font-size: clamp(2.15rem, 4vw, 3.35rem) !important; line-height: 1.02 !important; font-weight: 720 !important; }
    h2 { font-size: 1.45rem !important; }
    .stCaption, [data-testid="stCaptionContainer"] { color: var(--mhb-muted) !important; }
    [data-testid="stSidebar"] {
        background:
            linear-gradient(180deg, rgba(255,255,255,.96), rgba(239,241,235,.96)),
            #f4f4ef;
        border-right: 1px solid var(--mhb-border);
    }
    [data-testid="stSidebar"] .block-container { padding-top: 1.35rem; }
    [data-testid="stSidebarNav"] { padding-top: .35rem; }
    [data-testid="stSidebarNav"] a {
        border-radius: 12px;
        margin: 2px 8px;
        padding: 8px 10px !important;
        color: #4d5b63 !important;
    }
    [data-testid="stSidebarNav"] a[aria-current="page"] {
        background: linear-gradient(90deg, rgba(119,114,216,.16), rgba(120,168,216,.10)) !important;
        color: #34306f !important;
        font-weight: 650;
        box-shadow: inset 3px 0 0 #7772d8;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: var(--mhb-card);
        border: 1px solid var(--mhb-border) !important;
        border-radius: 20px !important;
        box-shadow: 0 12px 34px rgba(38,50,73,.065);
        padding: 1.25rem 1.3rem;
        transition: transform .18s ease, box-shadow .18s ease;
        animation: mhb-enter .42s ease both;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:hover {
        box-shadow: 0 16px 38px rgba(38,50,73,.085);
    }
    [data-testid="stExpander"] {
        border: 1px solid var(--mhb-border) !important;
        border-radius: 16px;
        background: rgba(255,255,255,.88);
        box-shadow: 0 7px 22px rgba(38,50,73,.045);
    }
    [data-testid="stMetric"] {
        background: var(--mhb-card);
        border: 1px solid var(--mhb-border);
        border-radius: 18px;
        padding: 1.15rem;
        box-shadow: 0 8px 24px rgba(38,50,73,.055);
    }
    .stButton > button, .stLinkButton > a {
        border-radius: 11px !important;
        min-height: 42px;
        border: 1px solid #d9dedc !important;
        transition: transform .16s ease, box-shadow .16s ease, background .16s ease;
    }
    .stButton > button:hover, .stLinkButton > a:hover {
        transform: translateY(-1px);
        box-shadow: 0 7px 16px rgba(38,51,59,.10);
    }
    .stButton > button[kind="primary"], .stLinkButton > a[kind="primary"] {
        background: var(--mhb-lavender) !important;
        color: white !important;
        border-color: var(--mhb-lavender) !important;
    }
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
    [data-testid="stNumberInput"] input, [data-testid="stDateInput"] input,
    [data-testid="stSelectbox"] div[data-baseweb="select"] {
        border-radius: 11px !important;
    }
    [data-testid="stAlert"] { border-radius: 14px; }
    [data-testid="stDataFrame"] { border: 1px solid var(--mhb-border); border-radius: 14px; overflow: hidden; }
    [data-testid="stImage"] img {
        border-radius: 18px;
        object-fit: cover;
        box-shadow: 0 10px 28px rgba(38,50,73,.12);
    }
    [data-testid="stProgress"] > div > div > div > div {
        background: linear-gradient(90deg, #7470c8, #87a9c9) !important;
    }
    [data-testid="stSidebarNav"] [role="heading"], [data-testid="stSidebarNav"] p {
        line-height: 1.25;
    }
    [data-testid="stSidebarNav"] a {
        transition: background .16s ease, transform .16s ease, box-shadow .16s ease;
    }
    [data-testid="stSidebarNav"] a:hover {
        transform: translateX(2px);
    }
    [data-testid="stForm"] {
        border: 1px solid var(--mhb-border);
        border-radius: 20px;
        background: rgba(255,255,255,.78);
        box-shadow: 0 12px 34px rgba(38,50,73,.055);
        padding: 1.15rem;
    }
    @keyframes mhb-enter {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .mhb-eyebrow {
        text-transform: uppercase;
        letter-spacing: .14em;
        font-size: .72rem;
        font-weight: 750;
        color: #7772d8;
    }
    .mhb-soft-card {
        background: rgba(255,255,255,.92);
        border: 1px solid var(--mhb-border);
        border-radius: 18px;
        padding: 1.25rem;
        box-shadow: 0 8px 28px rgba(38,51,59,.055);
    }
    @media (max-width: 768px) {
        .block-container { padding-left: 1rem !important; padding-right: 1rem !important; padding-top: 1.2rem; }
        h1 { font-size: 2.15rem !important; }
        [data-testid="stVerticalBlockBorderWrapper"] { padding: .9rem; }
    }
    @media (prefers-reduced-motion: reduce) {
        .stButton > button, .stLinkButton > a { transition: none; }
        [data-testid="stVerticalBlockBorderWrapper"] { animation: none; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Mental Health Buddy")
    st.caption("Private check-ins, reflection, and local support.")
    st.caption(f"Local model: `{settings.ollama_model}`")
    st.caption("Wellness support — not a diagnosis or emergency service.")

dashboard = st.Page(
    "app_pages/home.py",
    title="Dashboard",
    icon=":material/space_dashboard:",
    help="Overview and quick start",
)
companion = st.Page(
    "app_pages/chat.py",
    title="AI Companion",
    icon=":material/chat:",
    help="Talk with your local AI companion",
)
voice = st.Page(
    "app_pages/voice_companion.py",
    title="Voice Companion",
    icon=":material/mic:",
    help="Speak naturally with your local companion",
)
walk_talk = st.Page(
    "app_pages/walk_talk.py",
    title="Walk & Talk",
    icon=":material/directions_walk:",
    help="A minimal push-to-talk conversation",
)
mood = st.Page(
    "app_pages/mood_tracker.py",
    title="Mood tracker",
    icon=":material/mood:",
    help="Record and review daily check-ins",
)
insights = st.Page(
    "app_pages/insights.py",
    title="Insights",
    icon=":material/bar_chart:",
    help="Mood, emotion, stress, and sleep patterns",
)
journal = st.Page(
    "app_pages/journal.py",
    title="Journal",
    icon=":material/book:",
    help="Private dated journal entries",
)
wellness = st.Page(
    "app_pages/wellness.py",
    title="Wellness toolkit",
    icon=":material/self_improvement:",
    help="Optional grounding and coping activities",
)
mindful = st.Page(
    "app_pages/mindful_play.py",
    title="Mindful Play Studio",
    icon=":material/palette:",
    help="Optional creative activities and gentle puzzles",
)
reframer = st.Page(
    "app_pages/thought_reframer.py",
    title="Thought Reframer",
    icon=":material/psychology:",
    help="A structured, editable reflection on an automatic thought",
)
report = st.Page(
    "app_pages/wellness_report.py",
    title="My Wellness Report",
    icon=":material/description:",
    help="Create and export a date-bounded summary",
)
medication = st.Page(
    "app_pages/medication_wellness.py",
    title="Medication & Wellness",
    icon=":material/medical_services:",
    help="Track medication and wellness events",
)
memories = st.Page(
    "app_pages/memories.py",
    title="Memories",
    icon=":material/bookmarks:",
    help="Review and control user-approved memories",
)
profile_page = st.Page(
    "app_pages/profile.py",
    title="Profile",
    icon=":material/person:",
    help="Personal preferences used for personalization",
)
settings_page = st.Page(
    "app_pages/settings.py",
    title="Settings",
    icon=":material/settings:",
    help="Local configuration, privacy, and data controls",
)

navigation = {
    "Overview": [dashboard],
    "Support": [companion, voice, walk_talk],
    "Track & reflect": [mood, insights, journal, reframer],
    "Wellness": [wellness, mindful, report, medication],
    "Your account": [memories, profile_page, settings_page],
}

st.navigation(navigation, position="sidebar").run()
