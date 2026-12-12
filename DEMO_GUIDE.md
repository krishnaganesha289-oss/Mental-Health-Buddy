# Demonstration Guide

This guide describes a local walkthrough using fictional data. Do not use a
personal database or real medication, journal, clinic, or contact information
for a public demonstration.

## Requirements

- Windows with Python 3.11 and the project dependencies installed.
- Ollama installed and running with `llama3.2:3b` available for AI replies.
- A browser. Voice is optional and is not required for this walkthrough.

## Start an isolated demo instance

From the repository root in PowerShell:

```powershell
New-Item -ItemType Directory -Force .\demo | Out-Null
$env:MHB_DB_PATH = "$PWD\demo\hsil_demo.sqlite"
$env:MHB_OLLAMA_HOST = "http://localhost:11434"
$env:MHB_OLLAMA_MODEL = "llama3.2:3b"
ollama list
streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

The database path is ignored by Git (`*.sqlite`). Keep the server bound to
loopback for a local demonstration. Do not point `MHB_DB_PATH` at a personal
database. This workspace has a freshly generated database containing fictional
records; if that file already exists in another checkout, do not assume its
contents are synthetic. Verify it or choose a new disposable path.

In a second PowerShell window, open the locally installed model if needed:

```powershell
ollama run llama3.2:3b
```

Keep the model available while testing AI Companion responses. Open
<http://127.0.0.1:8502> in a browser.

## Walkthrough sequence

1. **Dashboard:** point out navigation and the app's wellness-only disclaimer.
2. **Mood tracker:** show a fictional check-in and optional stress/sleep fields.
3. **Journal:** show a short fictional entry and explain that journal text is
   not included in companion personalization.
4. **AI Companion:** send a non-sensitive prompt and show the actual local
   model reply; do not replace it with a pre-written response.
5. **Insights:** view descriptive trends from multiple dated fictional
   check-ins.
6. **Medication & Wellness:** show the user-entered timeline, check-in status,
   and a fictional question. Keep a fictional-data notice visible.
7. **My Wellness Report:** create a preview using only selected fictional
   records.
8. **Follow-up preparation:** select relevant sections, review the exact
   preview, and point out that exports require confirmation.
9. **Privacy and safety:** show settings and the app's visible disclaimer.
   Explain that crisis screening is heuristic and not emergency monitoring.

Use the exact fictional example values and narration in
[`demo/VIDEO_SCRIPT.md`](demo/VIDEO_SCRIPT.md). That file also contains the
recording workflow, caption plan, and review checklist.

## Expected behavior

- Mood and journal records persist in the configured SQLite database.
- Insights summarize the entered data without establishing cause or diagnosis.
- The AI Companion attempts a response through the configured Ollama endpoint.
- Medication and follow-up records are user-entered and reports are
  deterministic; no treatment recommendations are generated.
- The wellness report can be previewed and edited before the user chooses
  whether to export it.

## Troubleshooting and offline limits

- If Ollama is unavailable or the model is missing, AI replies and AI-generated
  summaries cannot be shown; do not fake a response. Check `ollama list` and
  the configured `MHB_OLLAMA_HOST`.
- Local records, mood analytics, journal, and deterministic report content do
  not require a cloud account. Voice and optional transformer models may need
  model preparation/downloads. A first-time model download requires network
  access.
- If port 8502 is occupied, choose another port and use the matching loopback
  URL.
- Browser rendering, accessibility, and microphone permission flows need manual
  verification on the target device.

## Privacy before presenting

Review the visible screen and the demo database. Do not show personal profile
details, browser notifications, terminal environment variables, real journal
entries, credentials, or non-fictional health information. Never stage or
commit the demo database or audio recordings.
