# Mental Health Buddy — Design

Date: 2026-11-24

## Intent and why

Build a private, local-first wellness companion that a person can talk to when they want to
check in with themselves. It should feel supportive, keep all personal data on the user's own
machine, and never present itself as a substitute for professional care. The human partner
asked for autonomous setup and development with minimal manual intervention, so the builder
should make and state reasonable calls rather than stopping for routine decisions.

## Goals

- Run on Python 3.11 only (the machine's default `python` is 3.14.3 and must not be used).
- Use Streamlit for the UI and the locally installed Ollama `llama3.2:3b` model for chat.
- Fill the existing empty scaffold (`config/`, `core/`, `database/`, `modules/`, `pages/`,
  `tests/`, `utils/`) with a clean, modular implementation — do not restructure it.
- Provide: AI conversational companion, emotion detection, mood tracking, SQLite storage,
  personal memory with explicit user consent, wellness recommendations, crisis detection and
  safety handling, and a mood analytics dashboard.
- Ship automated tests, a README documenting architecture and setup, and a GitHub-ready repo.
- Never commit credentials, API keys, or private user data.

## Non-goals

- Multi-user accounts, authentication, or cloud sync.
- Clinical diagnosis, therapy, or crisis counselling by the AI.
- Model fine-tuning, a mobile app, or a public deployment.
- Any runtime dependency on an external API: Ollama is local.

## Anti-goals (things that make this a failure even if it runs)

- Claiming to be a therapist/doctor or guaranteeing outcomes.
- Storing memories or chat transcripts without informed, revocable consent.
- Letting the LLM generate the response when crisis language is detected.
- Committing `.env`, database files, logs, or other private data to Git.
- Pushing to GitHub without a configured remote and explicit authorization.

## Constraints

- Python **3.11.9** in `.venv`; pinned in `.python-version` and `pyproject.toml`
  (`requires-python = ">=3.11,<3.12"`). All Python/pip commands use `.venv\Scripts\python.exe`.
- Ollama 0.40.17 with `llama3.2:3b` already installed and verified on `localhost:11434`.
- Windows/PowerShell environment; paths must be cross-platform in code.
- Git 2.56.1, repo on `main`, identity `ganesh <krishnaganesha289@gmail.com>` configured;
  no remote configured yet.
- Pinned dependencies already installed: streamlit 1.67.0, ollama 0.6.3, pandas 3.1.1,
  plotly 7.1.0, python-dotenv 1.2.4, requests 2.34.2, pytest 9.2.0.
- Scaffold source files are all empty (0 bytes).

## Approaches considered

1. **Modular local single-user app (chosen).** Each concern gets its own module in the
   existing folders; all data is local SQLite; Streamlit pages for Chat, Mood History, and
   Dashboard. Trade-off: one person per install, which matches a personal wellness tool.
2. **Multi-user app with accounts.** Per-user rows, login, and more dependencies. Rejected:
   it adds attack surface and complexity without serving the stated use case.
3. **LLM-only chat.** No database or analytics. Rejected: it fails the mood tracking,
   analytics, memory, and persistence requirements.

## Architecture and decisions

- `config/settings.py` — typed settings loaded from environment variables via
  `python-dotenv`: Ollama host/model, DB path, data directory, timeouts. No secrets in code.
- `core/ollama_client.py` — thin wrapper around the `ollama` Python client with
  `is_available()` and `chat()` plus a typed error for connection/model failures. Filtering
  by exact model name; no fallback to another model.
- `core/chatbot.py` — orchestration: safety screen first, then consented memory recall,
  prompt construction, LLM call, emotion detection, and optional message persistence.
  Returns the reply plus metadata (emotion, crisis flag) so the UI stays dumb.
- `modules/safety.py` — deterministic rule-based screening of user text for self-harm /
  suicide / immediate-danger language, with severity levels. Crisis input short-circuits the
  LLM: the app returns a fixed, caring message with helpline resources (US 988 and
  findahelpline.com for international users) and a disclaimer. Only a category and timestamp
  are logged, never the raw text.
- `modules/emotion_detector.py` — dependency-free lexicon and heuristic scoring over labels
  such as joy, calm, sad, anxious, angry, neutral. Returns label + confidence; easy to unit
  test and deterministic.
- `modules/mood_tracker.py` — explicit mood logging (score 1–5, optional note and emotion
  tags) and retrieval; every write is a deliberate user action.
- `modules/memory.py` — consent-gated fact storage. Memory is off by default; `remember`,
  `recall`, and `forget` require a consent flag with timestamp. Revoking consent deletes the
  stored facts. No fact is written or injected into a prompt without consent.
- `modules/wellness.py` — maps detected emotion / recent mood to general, evidence-informed
  suggestions (breathing, grounding, journaling, movement, sleep, social connection) with an
  explicit "not medical advice" disclaimer. No diagnosis.
- `database/db.py` — `sqlite3` connection manager with parameterized queries, WAL mode, and
  idempotent schema creation. Tables: `moods`, `messages`, `memories`, `consent_settings`,
  `safety_events`. Default DB location `data/mental_health_buddy.db`, ignored by Git.
  Chat transcripts persist only when the user enables chat-history consent; otherwise chat
  lives in Streamlit session state only.
- `utils/helpers.py` — timestamps, validation, formatting, and safe truncation helpers.
- `app.py` — Streamlit entry point: sidebar navigation, startup health check, session state,
  and a calm landing view.
- `pages/chat.py` — conversational UI with emotion indicator, crisis panel, wellness
  suggestions, and privacy/consent controls.
- `pages/mood_history.py` — log a mood, browse and filter history, delete entries.
- `pages/dashboard.py` — pandas/plotly analytics: mood trend, distribution, emotion frequency,
  and streaks, with empty-state handling.
- `tests/` — pytest unit tests for safety, emotion detection, consent/memory, database,
  wellness, and chatbot orchestration using a fake LLM. Tests must never call Ollama or the
  network.
- `README.md` — setup, Python 3.11 activation, architecture map, testing, privacy notes, and
  GitHub workflow.
- `.env.example` — documented configuration keys with safe placeholder values only.
- `.github/workflows/tests.yml` — run pytest on Python 3.11 for push/PR (GitHub prep).
- `.streamlit/config.toml` — calm visual theme (builder's call on exact palette).

## Privacy and safety rules

- All processing is local; no external API calls at runtime.
- Memory and chat-history retention are opt-in and revocable; mood entries are user-initiated.
- Crisis events never store raw user text.
- Crisis detection always overrides generation.
- The UI states clearly that the app is not a substitute for professional help.

## Left to the builder

Exact UI copy, color palette and layout details; chart types and dashboard arrangement;
specific lexicon entries and regex phrasing; test fixture structure; the order of file
creation. These do not change what is being built.
