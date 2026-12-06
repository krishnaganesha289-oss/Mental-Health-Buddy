# Architecture (Phase 2)

## Overview

Single-user, local-first Streamlit app.

```text
Streamlit UI (app_pages/*)
  -> utils/app_state.py (cached settings/db/chatbot)
  -> core/chatbot.py (safety -> emotion -> Ollama reply)
  -> modules/* (emotion, mood, journal, analytics, charts, memory, personalisation, wellness, safety)
  -> database/db.py (SQLite)
  -> Ollama localhost (llama3.2:3b)
```

## Data

SQLite tables (schema v4, migrated in place):
- `moods`: daily check-ins (1-10 mood, stress, sleep, quality, note, emotion tags JSON, entry_date).
- `journal_entries`: private dated journal text + emotion tags.
- `memories`: user-approved memory items (only with consent).
- `consent_settings`: explicit consent flags (memory).
- `app_settings`: reserved.
- `thought_reframing_exercises`: guided reflections and editable balanced perspectives.
- `wellness_reports`: date-range metadata, neutral model summary, and user-entered reflection/strategy selections.
- `wellness_report_journal_entries` / `wellness_report_thought_exercises`: explicit report-to-record selections, with cascading deletion when source records are removed.

Chat is session-only (`st.session_state`) and is not persisted.

Thought exercises and report metadata are stored in the same local SQLite database. Report generation reads only the selected date range. Journal content is omitted unless a user explicitly selects an entry; selected text is sent only to the configured local Ollama model when a report summary is requested. The complete editable export preview is transient session state.

## Safety

`modules/safety.py` performs layered rule-based assessment before model generation:
- `crisis`: bypasses LLM, returns fixed resources (AASRA 022 2754 6669, 112, 988, findahelpline.com).
- `concern`: model reply allowed but supportive resources added.
- `none`: normal companion response.

## Emotion detection

`modules/emotion_detector.py` returns a transparent `EmotionResult` (label/scores/backend/confidence/disclaimer).
- Default/`auto`: lexicon; transformer only when installed and requested/available.
- Transformer errors fall back to lexicon.

## Personalisation

`modules/personalization.py` builds context only from aggregate mood summaries and consented memories. Journal text and raw chat are excluded. Memory consent on/off clears stored memories.
