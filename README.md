# Mental Health Buddy

Mental Health Buddy is a local, privacy-conscious mental wellness companion built with Python, Streamlit, SQLite, and Ollama. It helps a person check in with their mood, write private journal entries, review patterns over time, try small wellness activities, and talk with a supportive local AI companion.

It is **not** a psychologist, therapist, doctor, diagnostic tool, or emergency service. It does not diagnose mental health conditions, prescribe treatment, or monitor users.

## What it does

- **Profile & preferences (opt-in):** onboarding/profile page for preferred name, interests, hobbies, goals, favorite activities, topics, wellness goals, dislikes, communication/encouragement style, and language. You can edit or delete this anytime.
- **Voice interaction (local):** microphone speech-to-text (faster-whisper, local) with editable transcript before sending, and local text-to-speech replies (pyttsx3/Windows SAPI5). Voice mode is optional; text chat always works.

- **AI companion (local):** supportive conversation through Ollama (`llama3.2:3b` by default), with safety screening before model generation.
- **Emotion signal detection:** transparent text-based emotion estimates (happiness, sadness, anxiety, stress, anger, frustration, loneliness, fear, neutrality, mixed). Uses a built-in lexicon by default; an optional local Hugging Face classifier can be enabled.
- **Mood tracker:** daily 1–10 mood check-ins with stress, sleep hours, sleep quality, optional emotion tags, and an optional note. One check-in per date (saving the same date updates it).
- **Journal:** private dated journal entries with search, edit, and delete.
- **Insights:** daily, weekly, monthly, and custom-range mood trends; emotion distribution; stress/sleep comparisons with observation counts; an empty-day-preserving mood calendar; and an optional weekly summary based only on recorded check-ins.
- **Mindful Play Studio:** optional SVG colouring, paint by numbers, guaranteed-solvable bottle sorting, and short pattern, shape, memory, and logic puzzles. Artwork is saved locally only after consent; progress and activity history are not saved.
- **Personalisation (opt-in):** the companion can use aggregate mood-summary context and user-approved memories only when memory consent is enabled. Users can inspect, edit, delete, or clear memories.
- **Wellness toolkit:** optional breathing, grounding, journaling, gratitude, reframing, mindfulness, and stress-management activities with purpose, steps, and cautions. Suggestions can be tailored using your saved interests/preferences.
- **Thought Reframer:** a guided, editable reflection with optional local Ollama suggestions; saved exercises can be revisited, edited, and deleted.
- **My Wellness Report:** date-range reports from recorded data with an editable preview, explicitly selected journal highlights, and Markdown/PDF exports.
- **Safety handling:** crisis-language input bypasses the LLM and shows verified human-support resources. Concern-level distress adds supportive resource information without pretending to be emergency help.
- **Local data controls:** edit/delete check-ins and journal entries, delete memories/profile, or erase all local app data from Settings.
- **Mindful Play privacy:** game activities never read journal entries. Optional saved artwork stays under the configured local data folder and can be downloaded or cleared in the Studio.

## Technology stack

- Python 3.11
- Streamlit
- Ollama (llama3.2:3b)
- SQLite (local file)
- Pandas + Plotly
- faster-whisper (local speech-to-text)
- pyttsx3 / Windows SAPI5 (local text-to-speech)
- Pytest

No paid APIs or paid cloud services are required for the core app. The faster-whisper model may be downloaded on first use if not already cached.

## Project structure

`	ext
app.py                    # Streamlit entry point and navigation
app_pages/                # UI pages (dashboard, chat, mood tracker, insights, journal, wellness, memories, profile, settings)
core/                     # Ollama client and chatbot orchestration
modules/                  # Emotion, mood, journal, analytics, charts, memory, personalisation, profile, wellness, safety, voice
database/db.py            # SQLite schema/migrations and CRUD
config/settings.py        # MHB_* environment settings
utils/                    # helpers, app state, UI helpers
tests/                    # pytest suite
data/                     # local SQLite DB (gitignored)
docs/                     # design/plan notes
`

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

## Voice setup (optional)

Voice features are optional; text chat works without them.

- **Text-to-speech:** uses pyttsx3 with Windows SAPI5 voices (local). Installed via 
equirements.txt.
- **Speech-to-text:** uses aster-whisper (local). The selected Whisper model may be downloaded on first transcription if it is not already cached. Default model: 	iny.en (set MHB_WHISPER_MODEL to change, e.g. ase.en).
- **Microphone:** the app uses Streamlit's udio_input control. Browser/OS microphone permission is required.

If STT is unavailable, use text input. If TTS is unavailable, read responses on screen.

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
- **Voice privacy.** Voice recordings are transcribed for the current action and are not stored by default. Transcribed text is only sent to the local Ollama model when you submit it.
- **No encryption at rest implemented.** The SQLite file is local but not encrypted by this app; protect the device/account.
- **Single-user local app.** There is no authentication/multi-user account system; do not deploy this as a shared public service without adding proper auth, secret management, and security controls.

## Known limitations

- Ollama must be installed/running for AI chat replies. The UI shows an error when Ollama is unavailable.
- Speech-to-text requires faster-whisper and may download a Whisper model on first use if not cached.
- Text-to-speech quality depends on installed Windows SAPI voices.
- Voice transcription can be imperfect in noisy environments; users can edit the transcript before sending.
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
