# Mental Health Buddy

Mental Health Buddy is a local, privacy-conscious mental wellness companion built with Python, Streamlit, SQLite, and Ollama. It helps a person check in with their mood, write private journal entries, review patterns over time, try small wellness activities, and talk with a supportive local AI companion.

It is **not** a psychologist, therapist, doctor, diagnostic tool, or emergency service. It does not diagnose mental health conditions, prescribe treatment, or monitor users.

## What it does

- **AI companion (local):** supportive conversation through Ollama (`llama3.2:3b` by default), with safety screening before model generation.
- **Emotion signal detection:** transparent text-based emotion estimates (happiness, sadness, anxiety, stress, anger, frustration, loneliness, fear, neutrality, mixed). Uses a built-in lexicon by default; an optional local Hugging Face classifier can be enabled.
- **Mood tracker:** daily 1–10 mood check-ins with stress, sleep hours, sleep quality, optional emotion tags, and an optional note. One check-in per date (saving the same date updates it).
- **Journal:** private dated journal entries with search, edit, and delete.
- **Insights:** Plotly charts for mood, weekly/monthly averages, emotion distribution, stress trend, sleep trend, and a sleep-vs-mood view with a descriptive correlation (not causation).
- **Personalisation (opt-in):** the companion can use aggregate mood-summary context and user-approved memories only when memory consent is enabled. Users can inspect, edit, delete, or clear memories.
- **Wellness toolkit:** optional breathing, grounding, journaling, gratitude, reframing, mindfulness, and stress-management activities with purpose, steps, and cautions.
- **Thought Reframer:** a guided, editable reflection with optional local Ollama suggestions; saved exercises can be revisited, edited, and deleted.
- **My Wellness Report:** date-range reports from recorded data with an editable preview, explicitly selected journal highlights, and Markdown/PDF exports.
- **Safety handling:** crisis-language input bypasses the LLM and shows verified human-support resources. Concern-level distress adds supportive resource information without pretending to be emergency help.
- **Local data controls:** edit/delete check-ins and journal entries, delete memories, or erase all local app data from Settings.

## Technology stack

- Python 3.11
- Streamlit
- Ollama (`llama3.2:3b`)
- SQLite (local file)
- Pandas + Plotly + ReportLab (PDF exports)
- Pytest

No paid APIs or paid cloud services are required.

## Project structure

```text
app.py                    # Streamlit entry point and navigation
app_pages/                # UI pages (dashboard, chat, mood tracker, insights, journal, wellness, memories, settings)
core/                     # Ollama client and chatbot orchestration
modules/                  # Emotion, mood, journal, analytics, charts, memory, personalisation, wellness, safety
database/db.py            # SQLite schema/migrations and CRUD
config/settings.py        # MHB_* environment settings
utils/                    # helpers, app state, UI helpers
tests/                    # pytest suite
data/                     # local SQLite DB (gitignored)
docs/                     # design/plan notes
```

## Local visual assets

The Dashboard and Thought Reframer use locally stored photographs, so viewing
the app does not load images from a remote service:

- `assets/quiet-lake.jpg` — Unsplash photo (`photo-1470770841072-f978cf4d019e`)
- `assets/journal-reflection.jpg` — Unsplash photo (`photo-1517842645767-c639042777db`)

Both are distributed under the [Unsplash License](https://unsplash.com/license).

## Setup (Windows / PowerShell)

Use **Python 3.11**.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Optional (for local transformer emotion classification; large download):

```powershell
pip install transformers torch
```

## Configure Ollama

1. Install Ollama: <https://ollama.com>
2. Start Ollama.
3. Pull the model:

```powershell
ollama pull llama3.2:3b
```

Optional `.env` (copy from `.env.example`; never commit `.env`):

```env
MHB_OLLAMA_HOST=http://localhost:11434
MHB_OLLAMA_MODEL=llama3.2:3b
MHB_REQUEST_TIMEOUT=120.0
MHB_DB_PATH=data/mental_health_buddy.db
MHB_MAX_HISTORY=20
MHB_EMOTION_BACKEND=auto
MHB_EMOTION_MODEL=j-hartmann/emotion-english-distilroberta-base
```

`MHB_EMOTION_BACKEND` values: `auto` (default), `lexicon`, `transformer`.

## Run the app

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

The app stores data locally in `data/mental_health_buddy.db` by default.

## Run tests

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

## Privacy and safety limits

- **Local by default.** Chat stays in the browser session. Mood/journal/memory data is stored in a local SQLite file on the same device.
- **No diagnosis.** Emotion labels and observations are descriptive signals from text/check-ins, not clinical assessments.
- **No emergency monitoring.** The app cannot contact emergency services.
- **Crisis resources shown by the app (verified):** India emergency **112**; **AASRA 022 2754 6669** (24/7, <https://www.aasra.info/>); US/Canada **988**; international directory <https://findahelpline.com>. If you are in immediate danger, contact local emergency services or a trusted person nearby.
- **No encryption at rest implemented.** The SQLite file is local but not encrypted by this app; protect the device/account.
- **Single-user local app.** There is no authentication/multi-user account system; do not deploy this as a shared public service without adding proper auth, secret management, and security controls.

## Known limitations

- Ollama must be installed/running for AI chat replies. The UI shows an error when Ollama is unavailable.
- Emotion detection is text-based and can be wrong, especially for sarcasm, mixed feelings, or short messages.
- Transformer emotion backend requires optional `transformers`/`torch` installation and model download; default lexicon is lightweight but less nuanced.
- Analytics are descriptive and require enough check-ins to be meaningful.
- SQLite is local single-user storage; no cloud sync, backup, or encryption at rest.
- Crisis handling is rule/heuristic assisted and cannot detect every dangerous situation.

## Future improvements

- Optional local-at-rest encryption/key management for the SQLite DB.
- Richer evaluation dataset for safety/emotion false positives and negatives.
- Export/backup with explicit user consent.
- Accessibility audit and automated UI smoke tests.
- Optional clinician-reviewed resource packs per locale (only after verification).
