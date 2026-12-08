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
- chart builder empty/data cases, including calendar gaps, score bands, and stress/mood pairs
- SQLite-backed analytics date filtering and aggregate-only weekly summary facts
- Mindful Play colouring and paint-by-numbers region rules, undo, local artwork consent/clearing, bottle transfer/completion/solvability across difficulty levels, memory-card pairs, and preference-based recommendations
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

Also verify: Insights date filters, calendar selection and empty dates, and the optional weekly summary; Mindful Play region colouring, numbered fills, undo/reset, local save consent and clear action, bottle sorting/restart/undo, and all puzzle activities.

## Limitations

- Single local user; no authentication.
- No encryption at rest for SQLite.
- PDF creation requires the ReportLab dependency. Ollama must be running for AI-generated reframing suggestions and report summaries; factual reports remain exportable when it is unavailable.
- Rule-based safety/emotion detection can miss or over-flag edge cases.
- No clinical validation; not for diagnosis or emergency response.
- Milestones are not a separate record type in the current schema; the weekly summary only calls a check-in note a milestone when the user explicitly highlights it.
- Play progress is session-only. The Studio includes no audio; all artwork and activities work without network services.
