# Testing

## Automated suite

From the repository root on Windows:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

The suite covers settings and helpers, SQLite schema creation/migrations and
CRUD, mood/journal/analytics, emotion and safety logic, chatbot behavior,
wellness and medication follow-up records, reports/exports, voice processing,
and Streamlit UI smoke tests.

**Last full run in this workspace (2026-12-12):** 237 passed, 3 skipped in
393.76 seconds. The skipped tests are gated real Piper/Whisper/Ollama
integration checks; they were not run as part of that suite.

## Optional real-engine voice integration

Requires a running Ollama server, `llama3.2:3b`, and prepared local
`base.en` and `en_US-lessac-medium` models:

```powershell
$env:MHB_RUN_VOICE_INTEGRATION = "1"
python -m pytest tests/test_voice_integration.py -v
Remove-Item Env:MHB_RUN_VOICE_INTEGRATION
```

Do not report these checks as passing unless they have been run on the target
machine. See [detailed coverage and manual checks](docs/testing-and-limitations.md)
for browser, microphone, and accessibility verification still needed.
