# MENTAL HEALTH BUDDY

## Privacy-First AI-Powered Mental Wellness Companion

**Mental Health Buddy** is a private, local-first mental wellness companion for check-ins, reflection, and everyday support. It combines Streamlit, SQLite, and local Ollama processing to keep the core experience on the user's device.

Mental Health Buddy is a local-first wellness companion built with Python, Streamlit, SQLite, and Ollama. It brings mood check-ins, private journaling, descriptive insights, and optional AI-supported reflection into one self-hosted application.

> **Scope:** This is a wellness and self-reflection tool, not a therapist, clinician, diagnostic system, treatment recommendation, or emergency service.

## Project Demonstration

[![Mental Health Buddy demonstration thumbnail](https://github.com/krishnaganesha289-oss/Mental-Health-Buddy/releases/download/hackathon-demo-v1/Mental_Health_Buddy_Thumbnail.png)](https://github.com/krishnaganesha289-oss/Mental-Health-Buddy/releases/download/hackathon-demo-v1/Mental_Health_Buddy_Demo.mp4)

[**WATCH PROJECT DEMO**](https://github.com/krishnaganesha289-oss/Mental-Health-Buddy/releases/download/hackathon-demo-v1/Mental_Health_Buddy_Demo.mp4)

The walkthrough presents the dashboard, AI Companion, Mood tracker, Journal, mental-weather style dashboard summaries, Thought Reframer, Mindful Play Studio, wellness reporting, medication and wellness follow-up views, voice privacy controls, and local Ollama/SQLite architecture. Demonstration profile and entries are fictional. See [demo video notes](docs/demo_video/README.md) for more detail.

## Problem Statement

Wellness check-ins and reflection can be scattered across separate tools, while cloud-based assistants may not suit people who prefer to keep personal notes on their own device. A small, local-first application can make everyday reflection and review easier without presenting itself as clinical care.

## Intended Users

The project is intended for individuals who want a private, non-clinical place
for self-reflection, mood check-ins, and organizing personal wellness notes. It
is also a portfolio project for demonstrating local AI integration and
responsible handling of sensitive user-entered information. It is not designed
for clinical workflows or emergency response.

## Proposed Solution

The app combines local data entry and descriptive tracking with optional AI-supported conversation. Ollama runs the configured language model (the default host is `http://localhost:11434`); mood, journal, profile, and related records are stored in a local SQLite database. AI, speech, and user-controlled personalization features are clearly bounded and are not represented as clinical assessment.

### Technical differentiation

- **Local LLM integration:** chat and optional AI-generated summaries use the configured Ollama endpoint, which defaults to the local machine.
- **Privacy-conscious, local-first design:** user records remain in the configured SQLite database; the app has no cloud account or sync service. Some optional model setup may download models to the device.
- **Persistent SQLite storage:** check-ins, journal entries, profile/preferences, consent, and feature records persist between runs. Chat history is session-only; voice transcripts are saved only when explicitly enabled.
- **Personalized wellness interactions:** user profile/preferences and aggregate check-in context can shape suggestions. Saved memories are user-controlled and used only with memory consent; journal text is excluded from companion personalization.
- **Mood tracking and analytics:** check-ins include optional stress, sleep, emotion tags, and notes. Insights describe recorded patterns; they do not establish clinical meaning or causation.
- **User-controlled memory:** users can review, edit, delete, or clear saved memories and can disable memory consent.

## Key Features

- Dashboard with recent check-ins and descriptive observations.
- Local text AI companion with safety screening before model generation.
- Optional push-to-talk Voice Companion and Walk & Talk, with local speech processing, transcript review, and separate consent/settings.
- Daily mood, stress, sleep, and emotion check-ins; one record per date can be updated.
- Descriptive daily, weekly, monthly, and custom-range insights with charts and mood calendar.
- Private dated journal with search, edit, and delete controls.
- Opt-in memory and profile-based personalization.
- Wellness toolkit, guided thought reframing, and optional creative/puzzle activities.
- Date-bounded wellness reports with editable previews and Markdown/PDF export.
- Medication and wellness follow-up records, including user-entered medication history, adherence check-ins, symptoms, goals, prescriber questions, and selectable report sections.
- Local settings and controls to erase app data.

## Screenshots

The following captures show the recent visual redesign using an isolated database populated only with fictional demonstration data.

### Dashboard

![Mental Health Buddy redesigned dashboard](docs/screenshots/recent/dashboard.png)

### AI Companion

![Mental Health Buddy AI Companion](docs/screenshots/recent/ai-companion.png)

### Mood tracker

![Mental Health Buddy Mood tracker](docs/screenshots/recent/mood-tracker.png)

### Journal

![Mental Health Buddy Journal](docs/screenshots/recent/journal.png)

### Thought Reframer

![Mental Health Buddy Thought Reframer](docs/screenshots/recent/thought-reframer.png)

### Mindful Play Studio

![Mental Health Buddy Mindful Play Studio](docs/screenshots/recent/mindful-play-studio.png)

Additional demo captures are available in [hackathon_demo/screenshots](hackathon_demo/screenshots). The repository documentation includes a [screenshot checklist](docs/screenshots/README.md) for public capture review.

## Technology Stack

- Python 3.11
- Streamlit
- Ollama and a locally served model (default: `llama3.2:3b`)
- SQLite
- Pandas and Plotly
- Pytest
- Optional local speech: faster-whisper, Piper, and pyttsx3 / Windows SAPI fallback
- Optional emotion classification: Hugging Face Transformers and PyTorch (not in the default requirements)

## System Architecture

Streamlit pages call Python application modules, which apply feature logic and use the shared SQLite database. Chat requests pass safety screening before any Ollama generation. Voice is optional and uses the same conversational path after local transcription.

See [architecture and data flows](docs/architecture.md) for the Mermaid diagram and details on mood tracking, emotion signals, privacy, and persistence.

## Project Structure

```text
app.py                    Streamlit entry point and navigation
app_pages/                Current Streamlit page implementations
components/               Browser-side voice recorder component
config/                   Environment-driven settings
core/                     Chat orchestration and Ollama client
database/                 SQLite schema, migrations, and persistence
modules/                  Mood, journal, analytics, voice, safety, and wellness logic
pages/                    Earlier Streamlit pages retained in the repository
utils/                    Shared app state and UI helpers
tests/                    Pytest unit and UI smoke tests
assets/                   Locally served visual assets
docs/                     Architecture, test/limitation, and capture documentation
demo/                     Demo and release preparation assets
data/                     Local database and prepared models (ignored by Git)
```

## Installation (Windows)

Use Python **3.11** (`pyproject.toml` requires `>=3.11,<3.12`). In PowerShell, from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The requirements file includes the optional voice packages. Speech models are prepared separately; text and non-voice features do not require microphone access.

Install Ollama from [ollama.com](https://ollama.com), start it, and download the default model:

```powershell
ollama pull llama3.2:3b
```

Ollama must be reachable for AI replies and model-generated summaries. Other app functions can be explored without a model, subject to feature-specific dependencies.

## Configuration

Copy the example environment file if you want to override defaults:

```powershell
Copy-Item .env.example .env
```

All settings are optional. Common variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `MHB_OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `MHB_OLLAMA_MODEL` | `llama3.2:3b` | Installed model name |
| `MHB_REQUEST_TIMEOUT` | `120.0` | Ollama request timeout in seconds |
| `MHB_DB_PATH` | `data/mental_health_buddy.db` | SQLite database file |
| `MHB_MAX_HISTORY` | `20` | Maximum prior chat turns supplied to the model |
| `MHB_EMOTION_BACKEND` | `auto` | `auto`, `lexicon`, or `transformer` |
| `MHB_EMOTION_MODEL` | `j-hartmann/emotion-english-distilroberta-base` | Optional transformer model |
| `MHB_WHISPER_MODEL` | `base.en` | Optional speech recognition model |
| `MHB_STT_DEVICE` | `cpu` | Speech recognition device (`cpu`, `cuda`, `auto`) |
| `MHB_STT_COMPUTE_TYPE` | `int8` | Speech recognition compute type |
| `MHB_PIPER_VOICE` | `en_US-lessac-medium` | Optional Piper voice |
| `MHB_PIPER_DIR` | `data/models/piper` | Prepared Piper voice directory |
| `MHB_TTS_ENGINE` | `auto` | `auto`, `piper`, or `system` |

Keep real `.env` files and local databases private. `.env.example` contains defaults, not credentials.

### Optional emotion classifier

The built-in lexicon is the default lightweight backend. To try the optional transformer backend, install its dependencies and configure `MHB_EMOTION_BACKEND=transformer`:

```powershell
python -m pip install transformers torch
```

The model may be downloaded from Hugging Face on first use and then runs locally. Classification outputs are uncertain text signals, not assessments.

### Optional voice models

Voice is opt-in. Prepare models from **Settings → Voice**, or run:

```powershell
.\.venv\Scripts\python.exe -c "from modules.speech_to_text import prepare_model; prepare_model('base.en')"
.\.venv\Scripts\python.exe -c "from modules.text_to_speech import prepare_piper_voice; prepare_piper_voice('en_US-lessac-medium')"
```

Model preparation may require network access. Recording is push-to-talk; audio is transcribed locally and temporary audio is removed. Review the transcript before sending. Text interaction remains available without voice setup.

## Running the Application

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Streamlit prints the local address in the terminal. By default, the app creates and uses `data/mental_health_buddy.db`.

## Testing

Run the automated suite from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

The tests cover application logic, SQLite behavior/migrations, safety and emotion handling, reports, and Streamlit page smoke cases. A separate real-engine voice integration test is opt-in and requires Ollama plus prepared speech models:

```powershell
$env:MHB_RUN_VOICE_INTEGRATION = "1"
python -m pytest tests/test_voice_integration.py -v
Remove-Item Env:MHB_RUN_VOICE_INTEGRATION
```

Automated tests do not replace browser, microphone-permission, accessibility, or real-device checks. See [testing notes and limitations](docs/testing-and-limitations.md). Test results are specific to the recorded run and are not a guarantee for another machine.

**Last verified in this workspace on 2026-12-12:** 237 passed, 3 skipped. The
three skipped tests are opt-in real Piper/Whisper/Ollama integration checks.
See [TESTING.md](TESTING.md) for scope and details.

## Privacy and Security

- Local-first by default: Ollama defaults to localhost, and application records are stored in the configured local SQLite file. Changing `MHB_OLLAMA_HOST` changes where model requests are sent.
- The app has no authentication, multi-user isolation, cloud sync, or database encryption at rest. Protect the operating-system account and database file.
- Text chat is kept in Streamlit session state and is not written to the database. Saved voice transcripts are opt-in and stored locally.
- Microphone use requires consent and an explicit recording action. Raw audio is not stored; the reviewed transcript is sent through the chatbot flow.
- Personalization uses profile preferences and aggregate check-in context. Memory use is consent-controlled; journal text is not part of companion personalization. A user-selected journal excerpt can be included in a wellness report and sent to the configured Ollama endpoint if an AI summary is requested.
- Medication and symptom records are local and are not sent to Ollama. Follow-up reports are deterministic and are exported only when the user requests it.
- Optional speech and transformer models may be downloaded during preparation/first use. See configuration and architecture documentation for data-flow details.

## Limitations and Responsible Use

Mental Health Buddy does not diagnose, treat, prescribe, or determine what a person is experiencing. Mood and emotion outputs are descriptive, fallible signals; analytics show correlations or patterns in user-entered data and cannot establish cause. Safety screening is heuristic and can miss or over-flag situations. Do not rely on the app for crisis response or medical decisions.

The application is a single-user local tool without authentication, encryption at rest, cloud backup, or account recovery. Voice support is English-only in this build, depends on local model availability, and uses the browser/operating-system default microphone. Walk & Talk is not hands-free and does not monitor the user or surroundings.

If you are in immediate danger, contact local emergency services or a trusted person nearby. The app displays support resources but cannot contact help for you.

## Future Development Roadmap

- Evaluate safety and emotion heuristics with a documented, privacy-safe test approach.
- Improve accessibility and add repeatable browser-level smoke checks.
- Explore explicit-consent local backup and recovery.
- Assess at-rest data protection and retention controls.
- Consider additional languages and locally verified resource information.

These are possible improvements, not features currently promised by the application.

## Author and Contributions

Maintained by [krishnaganesha289-oss](https://github.com/krishnaganesha289-oss). Contributions can start with an issue describing the proposed change; pull requests should explain behavior changes and include relevant tests or manual verification steps.

No repository license file was found during this audit. Please clarify the project's license before relying on or redistributing it.

## Additional Project Documentation

- [Demo setup and walkthrough](DEMO_GUIDE.md)
- [Security and privacy notes](SECURITY.md)
- [Testing scope and results](TESTING.md)
- [HSIL submission overview](HSIL_SUBMISSION.md)
- [Final readiness report](FINAL_READINESS_REPORT.md)
- [HSIL demo narration and recording instructions](demo/VIDEO_SCRIPT.md)
