# Architecture (Phase 3)

## Overview

Single-user, local-first Streamlit app.

```text
Streamlit UI (app_pages/*)
  -> utils/app_state.py (cached settings/db/chatbot)
  -> core/chatbot.py (safety -> emotion -> Ollama reply)
  -> modules/* (emotion, mood, journal, analytics, charts, memory, personalisation, wellness, safety)
  -> database/db.py (SQLite)
  -> Ollama localhost (llama3.2:3b)

Voice (opt-in):
  utils/voice_recorder.py (push-to-talk audio in the browser)
  -> modules/voice_input.py (validate/consent/limits)
  -> modules/speech_to_text.py (local faster-whisper, base.en, CPU int8)
  -> modules/voice_controller.py (shared turn lifecycle + transcript persistence)
  -> core/chatbot.py (same safety/emotion/memory path as text chat)
  -> modules/text_to_speech.py (Piper, or pyttsx3/SAPI fallback)
  -> st.audio player in the browser
```

Voice never bypasses safety: the controller screens the transcript and runs the
crisis check before any style prompt, Ollama call, or speech synthesis.

## Data

SQLite tables (schema v5, migrated in place):
- `moods`: daily check-ins (1-10 mood, stress, sleep, quality, note, emotion tags JSON, entry_date).
- `journal_entries`: private dated journal text + emotion tags.
- `memories`: user-approved memory items (only with consent).
- `consent_settings`: explicit consent flags (memory, voice microphone).
- `app_settings`: reserved.
- `thought_reframing_exercises`: guided reflections and editable balanced perspectives.
- `wellness_reports`: date-range metadata, neutral model summary, and user-entered reflection/strategy selections.
- `wellness_report_journal_entries` / `wellness_report_thought_exercises`: explicit report-to-record selections, with cascading deletion when source records are removed.
- `voice_conversations`: optional saved voice sessions (`mode` is `companion` or `walk_talk`, style, title, timestamps, message count).
- `voice_messages`: saved user/assistant text turns with emotion signal, crisis flag, safety level, and support message. Raw audio is never stored.

Text chat is session-only (`st.session_state`) and is not persisted. Saved voice
transcripts are opt-in; they are listed only on the voice pages and are never
automatically injected into later chat context. Deleting a voice conversation
cascades to its messages, and the full erase action removes them.

Thought exercises and report metadata are stored in the same local SQLite database. Report generation reads only the selected date range. Journal content is omitted unless a user explicitly selects an entry; selected text is sent only to the configured local Ollama model when a report summary is requested. The complete editable export preview is transient session state.

## Safety

`modules/safety.py` performs layered rule-based assessment before model generation:
- `crisis`: bypasses LLM, returns fixed resources (AASRA 022 2754 6669, 112, 988, findahelpline.com).
- `concern`: model reply allowed but supportive resources added.
- `none`: normal companion response.

The ordering is fixed for text and voice: validate input -> safety assessment ->
emotion signal -> optional style/system prompt -> Ollama (unless crisis) ->
reply/speech. A crisis reply is shown in full and is never shortened for audio.

## Voice and microphone privacy

- `app_pages/voice_companion.py` and `app_pages/walk_talk.py` both require the
  `voice_microphone` consent flag and show `utils/voice_ui.consent_card` when it
  is missing. Consent can be revoked in Settings, which also stops new recording.
- Recording is push-to-talk. There is no background recorder, wake word, or
  automatic turn detection beyond the recorder's own stop action.
- `modules/voice_input.py` validates size, duration, and format. Audio is passed
  to faster-whisper through a temporary file and removed afterward.
- The editable transcript is the only user content that reaches the chatbot.
  Walk & Talk uses the same controller with `mode="walk_talk"` and the same
  crisis handling; it is not hands-free and makes no emergency-monitoring claim.
- Piper voices are downloaded once on explicit preparation to `data/models/piper`;
  pyttsx3/SAPI is the local fallback. No cloud TTS is used.
- `utils/voice_ui.py` owns `VOICE_DEFAULTS` (spoken replies, autoplay, save
  transcripts, style, speed, recorder style) and the saved-conversation views.
  Saving is off by default.

## Emotion detection

`modules/emotion_detector.py` returns a transparent `EmotionResult` (label/scores/backend/confidence/disclaimer).
- Default/`auto`: lexicon; transformer only when installed and requested/available.
- Transformer errors fall back to lexicon.

## Personalisation

`modules/personalization.py` builds context only from aggregate mood summaries and consented memories. Journal text and raw chat are excluded. Memory consent on/off clears stored memories.
