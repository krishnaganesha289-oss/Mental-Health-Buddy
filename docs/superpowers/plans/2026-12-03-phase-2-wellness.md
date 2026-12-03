# Phase 2 — Advanced Emotion Detection, Mood Tracking, Analytics, Personalisation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline). Steps use checkbox syntax.

**Goal:** Extend the working Phase 1 Streamlit app with advanced emotion analysis, richer daily mood tracking, Plotly analytics, and consent-gated AI personalisation without breaking existing features.

**Architecture:** Keep the existing `config/` → `core/` → `modules/` → `database/` → `app_pages/` layering. Add storage methods to the existing `Database` wrapper, fill the empty Phase 1 module placeholders (`emotion_detector`, `mood_tracker`, `memory`), add one analytics module, and extend the chatbot to accept an approved personal-context string plus emotion metadata.

**Tech Stack:** Python 3.11.9, Streamlit 1.67.0, Ollama `llama3.2:3b`, SQLite, pandas, Plotly. Hugging Face `transformers`/`torch` are an *optional* emotion backend with deterministic lexicon fallback.

**Spec:** User Phase 2 brief + `docs/superpowers/specs/2026-11-24-mental-health-buddy-design.md`

## Global Constraints

- Python 3.11 virtual environment only; run everything through `.venv\Scripts\python.exe`.
- Preserve working Phase 1 features: local Ollama chat, crisis screening, SQLite moods, calm theme, privacy copy.
- Emotion output is a text-based estimate, never a psychological diagnosis.
- No personal conversations/memories in Git; `data/`, logs, `.env` stay ignored.
- No new core dependency unless required; Plotly/pandas already pinned. HF backend optional.
- Memory storage requires explicit consent and is revocable; revoking deletes saved memories.
- All tests must pass; no network/Ollama calls in tests.

## Review Focus

- Legacy SQLite rows with 1–5 scores must survive the 1–10 migration without data loss.
- Empty or single-entry analytics must render without exceptions.
- Consent revoked must remove memories from storage and from the next chat prompt.
- Crisis input must still bypass the model and emotion display must not imply diagnosis.
- Optional HF import/model failure must fall back to the lexicon without breaking chat.

---

## Tasks

### Task 1: Foundations — 1–10 helpers, settings, DB v2 migration
- Add `clamp_stress_level`, `clamp_sleep_quality`, `parse_iso`, extend mood clamp to 1–10.
- Settings: `emotion_backend`, `emotion_model`.
- DB v2: rebuild `moods` (score 1–10, stress, sleep, emotions JSON), add `memories`, `consent_settings`, delete/get helpers, preserve legacy rows.
- Tests: helpers, legacy migration, new CRUD.

### Task 2: Emotion detector
- Label taxonomy: happiness, sadness, anxiety, frustration, loneliness, stress, neutrality.
- Negation-aware lexicon, weighted phrases, confidence scores, disclaimer.
- Optional `transformers` pipeline (`j-hartmann/emotion-english-distilroberta-base`) with label mapping + lexicon boost; graceful fallback.
- Tests: each category, negation, empty, mapping/fallback, disclaimer.

### Task 3: Mood tracker + analytics
- Validation and save/read helpers; 14-day context summary.
- Analytics: daily/weekly/monthly frames, emotion distribution, stress trend, sleep-mood correlation, observations.
- Tests: validation, aggregates, empty states, observations.

### Task 4: Memory consent + personalisation
- Consent flag; add/list/delete/clear; revoke deletes.
- Context builder joins approved memories + recent mood summary.
- Tests: consent gate, revoke, prompt context.

### Task 5: Chatbot integration
- Return emotion metadata; accept precomputed emotion and approved context; strip replies; keep crisis short-circuit.
- Tests: context system message, emotion metadata, crisis bypass, backward-compatible history.

### Task 6: UI, navigation, docs
- Mood Tracker: 1–10, stress, sleep, journal, emotion tags.
- New Insights page: Plotly daily/weekly/monthly, emotion distribution, stress trend, sleep-vs-mood, history, observations.
- New Memories page: consent, add/delete/clear.
- Chat: transparent emotion panel, personalisation status, memory save form.
- Home/Settings/app.py/README/.env.example updates; responsive containers; theme unchanged.

### Task 7: Verification
- Full pytest suite, compileall, Streamlit server health check, manual page smoke checks.
- Commit Phase 2 only after green.
