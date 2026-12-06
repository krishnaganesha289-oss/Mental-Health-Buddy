# Testing and limitations

## Automated tests (pytest)

Covered:
- config and env parsing
- helper validation/clamping/date handling
- SQLite schema migration, CRUD, consent, and full local-data deletion
- Thought-reframing exercise CRUD, report date filtering/selections, export fallbacks, and database isolation
- Wellness report Markdown and PDF output, including empty-data and mood-chart cases
- emotion detector (lexicon, negation, mixed, transformer fallback mapping)
- mood tracker validation/one-per-day upsert/context
- analytics summaries/correlation/observations/streaks
- chart builder empty/data cases
- safety crisis/concern/false-positive cases
- chatbot safety short-circuit, context handling, Ollama error mapping
- memory consent and personalization prompt block
- wellness catalog and journal module

Not fully automated:
- Streamlit browser rendering/visual layout (manual smoke run recommended).
- End-to-end Ollama model quality (depends on local model/runtime).
- Real Hugging Face transformer inference (optional dependency; fallback path covered).

## Manual smoke check

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Verify: dashboard loads, check-in saves/updates, journal CRUD, memories consent/CRUD, insights charts render, thought exercises can be generated/edited/deleted, report date ranges and explicit journal selection work, both exports download, chat and report summaries respond when Ollama is running and show a clear fallback when stopped, and settings erase all local data.

## Limitations

- Single local user; no authentication.
- No encryption at rest for SQLite.
- PDF creation requires the ReportLab dependency. Ollama must be running for AI-generated reframing suggestions and report summaries; factual reports remain exportable when it is unavailable.
- Rule-based safety/emotion detection can miss or over-flag edge cases.
- No clinical validation; not for diagnosis or emergency response.
