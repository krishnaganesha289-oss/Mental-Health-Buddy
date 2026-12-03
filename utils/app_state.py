"""Cached app-wide resources shared by every Streamlit page."""

from __future__ import annotations

import streamlit as st
from dotenv import load_dotenv

from config.settings import Settings
from core.chatbot import Chatbot
from core.ollama_client import OllamaClient
from database.db import Database


@st.cache_resource(show_spinner=False)
def get_settings() -> Settings:
    """Load environment settings once per server process."""
    load_dotenv()
    return Settings.from_env()


@st.cache_resource(show_spinner=False)
def get_database() -> Database:
    """Return an initialized local database connection manager."""
    db = Database(get_settings().db_path)
    db.initialize()
    return db


@st.cache_resource(show_spinner=False)
def get_chatbot() -> Chatbot:
    """Return the shared chatbot with a single Ollama client."""
    settings = get_settings()
    return Chatbot(OllamaClient(settings), settings)
