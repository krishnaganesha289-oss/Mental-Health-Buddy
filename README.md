# Mental Health Buddy

Mental Health Buddy is a local, privacy-conscious mental wellness companion built with Python, Streamlit, SQLite, and Ollama. It helps a person check in with their mood, write private journal entries, review patterns over time, try small wellness activities, and talk with a supportive local AI companion.

It is **not** a psychologist, therapist, doctor, diagnostic tool, or emergency service. It does not diagnose mental health conditions, prescribe treatment, or monitor users.

## Hackathon demonstration

[Watch or download the 3-minute Mental Health Buddy demo](https://github.com/krishnaganesha289-oss/Mental-Health-Buddy/releases/download/hackathon-demo-v1/mental_health_buddy_demo.mp4)

## What it does

- **Profile & preferences (opt-in):** onboarding/profile page for preferred name, interests, hobbies, goals, favorite activities, topics, wellness goals, dislikes, communication/encouragement style, and language. You can edit or delete this anytime.
- **Voice Companion (local, opt-in):** push-to-talk conversation with local speech-to-text (faster-whisper) and spoken replies (Piper neural voices, with pyttsx3/Windows SAPI5 fallback). You review and can edit the transcript before sending. No background or hands-free recording, and raw audio is never saved.
- **Walk & Talk (local, opt-in):** a focused push-to-talk screen for short spoken check-ins while out walking. It uses the same companion, memory, emotion, and safety logic as Voice Companion. You must stop walking and find a safe place before recording; it is not hands-free and does not monitor you or contact anyone in an emergency.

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
- Piper (local neural text-to-speech) with pyttsx3 / Windows SAPI5 fallback
- Pytest

No paid APIs or paid cloud services are required for the core app. Speech models may be downloaded on first use if not already cached; after that, voice interaction stays on the device.

## Project structure

```text
app.py                    # Streamlit entry point and navigation
app_pages/                # UI pages (dashboard, chat, voice companion, walk & talk, mood tracker, insights, journal, wellness, memories, profile, settings)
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
MHB_WHISPER_MODEL=base.en
MHB_STT_DEVICE=cpu
MHB_STT_COMPUTE_TYPE=int8
MHB_PIPER_VOICE=en_US-lessac-medium
MHB_PIPER_DIR=data/models/piper
MHB_TTS_ENGINE=auto
```

`MHB_EMOTION_BACKEND` values: `auto` (default), `lexicon`, `transformer`. `MHB_TTS_ENGINE` values: `auto` (default), `piper`, `system`.

## Voice setup (optional)

Voice features are optional; text chat and every other page work without them.
There is no cloud speech service: audio is transcribed on the device, and
spoken replies are synthesized on the device.

1. Install the voice dependencies (included in `requirements.txt`):

   ```powershell
   pip install faster-whisper==1.2.1 piper-tts==1.9.0 pyttsx3==2.99
   ```

2. Prepare the speech models. You can do this from **Settings → Voice** with
   **Prepare speech recognition** and **Prepare neural voice**, or from the
   command line:

   ```powershell
   .\.venv\Scripts\python.exe -c "from modules.speech_to_text import prepare_model; prepare_model('base.en')"
   .\.venv\Scripts\python.exe -c "from modules.text_to_speech import prepare_piper_voice; prepare_piper_voice('en_US-lessac-medium')"
   ```

   Whisper models download once to the Hugging Face cache. Piper voices
   download once to `data/models/piper`. The app never downloads a model during
   a live recording without telling you; preparation happens before use.

3. Choose **Settings → Voice** options:
   - **Speech recognition model:** `base.en` is the default (CPU, int8). Smaller
     models are faster but less accurate; larger models are slower.
   - **Reply voice:** Piper Lessac (US), Ryan (US), or Alba (British English).
     **Engine** can be `auto`, `piper`, or `system`. `auto` uses Piper when the
     selected voice is prepared and falls back to pyttsx3/SAPI when it is not.
   - **Recorder:** the premium in-app recorder or the native Streamlit audio
     input. Both use the browser/OS default microphone; choosing a specific
     microphone device is not supported.
   - **Spoken replies**, **autoplay**, **save transcripts**, and **reply style**
     are separate opt-ins.

4. Grant microphone consent in Settings or on the Voice Companion / Walk & Talk
   page. Recording is push-to-talk only: the microphone is used for the
   recording you start and is never left running in the background.

If speech recognition is unavailable, type your message. If text-to-speech is
unavailable, read the reply on screen. Voice interaction is English-only in
this build.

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

Real Piper/Whisper/Ollama checks are opt-in so normal tests stay fast and
offline-safe. They require prepared models and a running Ollama:

```powershell
$env:MHB_RUN_VOICE_INTEGRATION="1"
python -m pytest tests/test_voice_integration.py -v
Remove-Item Env:MHB_RUN_VOICE_INTEGRATION
```

## Privacy and safety limits

- **Local by default.** Chat stays in the browser session. Mood/journal/memory data is stored in a local SQLite file on the same device.
- **No diagnosis.** Emotion labels and observations are descriptive signals from text/check-ins, not clinical assessments.
- **No emergency monitoring.** The app cannot contact emergency services.
- **Crisis resources shown by the app (verified):** India emergency **112**; **AASRA 022 2754 6669** (24/7, <https://www.aasra.info/>); US/Canada **988**; international directory <https://findahelpline.com>. If you are in immediate danger, contact local emergency services or a trusted person nearby.
- **Voice privacy.** The microphone is used only for a recording you explicitly start. Audio is transcribed by the local speech model, used for that turn, and the temporary audio is deleted; raw recordings are never saved in the database or written to disk by the app. Review the editable transcript before sending. Transcripts are saved only when you turn on **Save transcripts**; saved voice conversations stay in the local SQLite database, are listed only on the voice pages, and are not automatically added back into chat context. Deleting voice conversations or erasing all data removes them. The app does not listen in the background, recognize speakers, or send audio to a cloud service.
- **Walk & Talk limits.** Walk & Talk is a push-to-talk screen, not a hands-free companion or emergency monitor. Stop walking and find a safe place before recording. It cannot call for help, detect a fall, or watch your surroundings.
- **No encryption at rest implemented.** The SQLite file is local but not encrypted by this app; protect the device/account.
- **Single-user local app.** There is no authentication/multi-user account system; do not deploy this as a shared public service without adding proper auth, secret management, and security controls.

## Known limitations

- Ollama must be installed/running for AI chat replies. The UI shows an error when Ollama is unavailable.
- Speech-to-text requires faster-whisper and a prepared Whisper model. The first preparation may download the model; later turns run locally.
- Piper requires `piper-tts` and a prepared voice. The first preparation downloads the voice. Without Piper, the app falls back to Windows SAPI voices, whose availability and quality vary by machine.
- Voice transcription can be imperfect in noisy environments; users can review and edit the transcript before sending. Voice interaction is English-only in this build.
- Microphone selection is not supported: the app uses the browser/OS default device. Push-to-talk means you must stop and start each recording yourself.
- Walk & Talk does not provide hands-free operation, background listening, location sharing, fall detection, or emergency monitoring.
- Saved transcripts are optional and stored unencrypted in the same local SQLite file as other app data.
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
