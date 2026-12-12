# Architecture

Mental Health Buddy is a single-user, local-first Streamlit application. `app.py` registers the current UI pages in `app_pages/`. Pages use shared cached settings, database, and chatbot resources from `utils/app_state.py`; feature logic lives in `modules/`, `core/`, and `database/`.

## Component and data-flow diagram

```mermaid
flowchart TD
    U[User in browser] --> UI[Streamlit presentation layer<br/>app.py and app_pages/]
    UI --> STATE[Shared app state<br/>utils/app_state.py]
    STATE --> CFG[Settings from MHB_* environment]
    STATE --> LOGIC[Python application logic<br/>modules/]
    STATE --> CHAT[Chat orchestration<br/>core/chatbot.py]
    LOGIC --> DBAPI[Database access<br/>database/db.py]
    CHAT --> SAFE[Safety screening<br/>modules/safety.py]
    SAFE -->|Crisis response| UI
    SAFE -->|Non-crisis message| EMOTION[Text emotion signal<br/>modules/emotion_detector.py]
    EMOTION -->|Lexicon by default;<br/>optional local transformer| CHAT
    CHAT -->|Configured model request| OLLAMA[Ollama endpoint<br/>localhost by default]
    OLLAMA --> CHAT
    CHAT -->|Session-only text conversation| UI

    UI -->|Optional push-to-talk| VOICE[Voice controller and input validation]
    VOICE --> STT[Local faster-whisper transcription]
    STT -->|Reviewed transcript| CHAT
    CHAT -->|Optional local speech output| TTS[Piper or system TTS]
    TTS --> UI
    VOICE -->|Only when transcript saving is enabled| DBAPI

    UI -->|Mood check-in| MOOD[modules/mood_tracker.py]
    MOOD --> DBAPI
    DBAPI --> SQLITE[(Local SQLite database<br/>schema migrations through v6)]
    SQLITE -->|Recorded check-ins| ANALYTICS[Analytics and chart modules]
    ANALYTICS --> UI
    SQLITE -->|User-selected records| REPORTS[Wellness and follow-up reports]
    REPORTS --> UI
```

The Ollama host is configurable. The default is `http://localhost:11434`; if a user configures a different host, model requests go to that configured endpoint.

## Presentation and application logic

- **Presentation:** `app.py` defines navigation and page configuration; `app_pages/` contains the current dashboard, chat, tracking, reporting, settings, and optional voice pages. `pages/` retains earlier pages.
- **Shared resources:** `utils/app_state.py` loads `MHB_*` settings, initializes the shared `Database`, and constructs an `OllamaClient`/`Chatbot`.
- **Application logic:** `modules/` implements mood, journal, memory, analytics, wellness, report, emotion, safety, and voice functionality. `core/chatbot.py` coordinates a chat turn; `core/ollama_client.py` wraps calls to Ollama.
- **Persistence:** `database/db.py` creates and migrates a local SQLite database. The current schema version is 6. The default path is `data/mental_health_buddy.db`, configurable with `MHB_DB_PATH`.

## Emotion analysis and chat safety

1. `Chatbot.respond` rejects empty messages and calls `modules/safety.py` before invoking a model.
2. A crisis-level result returns the configured support response without an Ollama request. Other messages continue through the response path.
3. `modules/emotion_detector.py` produces a non-diagnostic text signal. The built-in lexicon is used by default; an optional Transformers classifier can be configured. Inference runs locally after any required model download.
4. Non-crisis responses use the configured Ollama model. Voice-style requests can provide the emotion estimate as contextual framing; it is not a diagnosis.

Heuristic screening and text classification are fallible. Neither is clinically validated, and neither replaces a qualified professional or emergency support.

## Mood tracking and analytics workflow

The mood page validates a check-in through `modules/mood_tracker.py`, then writes it using the database layer. A date has one check-in; saving again for that date updates the existing record. Optional stress, sleep, emotion tags, and note fields are recorded with the check-in.

Insights use recorded check-ins with `modules/analytics.py` and `modules/charts.py` to calculate descriptive summaries, trends, distributions, and calendar views. The app does not infer a clinical condition or claim that one recorded variable caused another. Aggregate mood summaries may be used for companion context; raw journal text is excluded from that personalization context.

## Voice workflow

Voice pages require explicit microphone consent and use push-to-talk. `modules/voice_input.py` validates input; `modules/speech_to_text.py` transcribes through faster-whisper locally. The user can review and edit the transcript before it enters the same safety-first chatbot path. Spoken replies use local Piper when prepared or the configured system TTS fallback.

Temporary audio used for transcription is removed and raw recordings are not stored by the app. Conversation transcripts are persisted only when the user enables transcript saving. Saved voice conversations share the local SQLite database and can be deleted through the app. Voice interaction is English-only in this build.

## Persistence and privacy boundaries

- Mood check-ins, journal entries, profile/preferences, consent settings, user-approved memories, thought-reflection exercises, reports, and medication/wellness records are stored in the local SQLite database.
- Text chat history is held in Streamlit session state, not persisted as chat history in SQLite.
- Memory is only made available to personalization when memory consent is enabled. Companion context can include profile preferences and aggregate mood information, but excludes journal text.
- A user may explicitly select journal excerpts for a wellness report. If the user also requests an AI summary, selected content is sent to the configured Ollama endpoint. The report preview and export remain user-controlled.
- Medication and symptom follow-up data stays in the database; its follow-up report is deterministic and is not sent to Ollama.
- The database is not encrypted at rest. The app has no authentication, multi-user support, cloud sync, or cloud backup. Optional model preparation can download speech or transformer files to the device.

The architecture is local-first, not a guarantee of zero network traffic: Ollama host configuration and optional model downloads determine network access.
