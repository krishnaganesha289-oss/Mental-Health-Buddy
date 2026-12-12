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
- chatbot safety short-circuit, context handling, Ollama error mapping, and voice reply styles
- memory consent and personalization prompt block
- wellness catalog and journal module
- voice input validation, microphone consent, STT confidence/silence rejection, temp-file cleanup, recorder preference, and TTS engine/voice selection
- voice controller turn lifecycle: crisis bypass before style/LLM/TTS, persistence only when opted in, message counts, finalize behavior, and Walk & Talk mode
- Voice Companion, Walk & Talk, and Settings voice-section page smoke tests (consent gate and controls render)
- Medication/wellness v6 schema migration, medication dose history and correction retention, explicit check-in statuses, symptom impact, goal progress history, single pinned question, clinic contact validation, event ordering/filtering, and journal-excluded follow-up report generation

Real-engine integration (opt-in, skipped by default):

```powershell
$env:MHB_RUN_VOICE_INTEGRATION="1"
python -m pytest tests/test_voice_integration.py -v
Remove-Item Env:MHB_RUN_VOICE_INTEGRATION
```

This suite synthesizes speech with Piper, transcribes it with faster-whisper,
gets a real Ollama reply, and verifies crisis input bypasses Ollama. It requires
a running Ollama plus prepared `base.en` and `en_US-lessac-medium` models.

Not fully automated:
- Streamlit browser rendering/visual layout and microphone permission flow (manual smoke run required).
- End-to-end Ollama model quality (depends on local model/runtime).
- Real Hugging Face transformer inference (optional dependency; fallback path covered).
- Real microphone capture on every OS/browser combination; the automated voice tests use generated audio and the native recorder is covered through Streamlit app tests.
- Piper/SAPI output quality and voice availability, which vary by machine.

## Manual smoke check

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Verify: dashboard loads, check-in saves/updates, journal CRUD, memories consent/CRUD, insights charts render, thought exercises can be generated/edited/deleted, report date ranges and explicit journal selection work, both exports download, chat and report summaries respond when Ollama is running and show a clear fallback when stopped, and settings erase all local data.

Medication & Wellness manual checks: create and edit a medication; add a dose-change event and correction and verify both remain visible; leave the daily check-in at unknown and verify no event is saved; save a missed-dose reason; record a symptom with its exact daily-impact wording; update a goal and verify prior progress remains; pin another prescriber question and verify the previous pin clears; save/delete clinic contact and verify tap-to-call/email links. Prepare a date-bounded report, exclude a section, verify journal text is absent by default, then select and edit one excerpt, explicitly confirm it, inspect the preview, and export Markdown/PDF. Verify only the approved preview is exported and no record is sent to the clinic.

Also verify: Insights date filters, calendar selection and empty dates, and the optional weekly summary; Mindful Play region colouring, numbered fills, undo/reset, local save consent and clear action, bottle sorting/restart/undo, and all puzzle activities.

### Voice manual checklist

Run with a real microphone and browser permission granted:

1. Open **Settings → Voice**. Confirm English-only copy, choose a Piper voice,
   click **Prepare neural voice** and **Prepare speech recognition**, then
   **Test voice**. Confirm audio plays and the speed setting is audible.
2. Revoke microphone consent and open **Voice Companion** and **Walk & Talk**.
   Both must show the consent card and must not offer a recorder.
3. Re-enable consent. Record a short sentence, confirm the editable transcript,
   edit one word, and send. Confirm the reply is relevant, can be spoken aloud,
   and that crisis language still shows the full crisis resources.
4. Turn on **Save transcripts**, complete a two-turn conversation, open the
   saved-conversation list, rename/delete it, and confirm it is absent after
   **Erase all local data**.
5. Reload and confirm settings persist while saved transcripts remain opt-in.
6. Open **Walk & Talk**, confirm the stop-walking safety copy, record and finish
   a turn, and confirm it never claims hands-free operation or monitoring.
7. Deny browser microphone permission and confirm a clear fallback to typing.

## Limitations

- Single local user; no authentication.
- No encryption at rest for SQLite.
- PDF creation requires the ReportLab dependency. Ollama must be running for AI-generated reframing suggestions and report summaries; factual reports remain exportable when it is unavailable.
- Rule-based safety/emotion detection can miss or over-flag edge cases.
- No clinical validation; not for diagnosis or emergency response.
- Milestones are not a separate record type in the current schema; the weekly summary only calls a check-in note a milestone when the user explicitly highlights it.
- Play progress is session-only. The Studio includes no audio; all artwork and activities work without network services.
- Voice is English-only in this build. Speech recognition can mishear noisy or quiet audio, and Piper voices must be downloaded before first use. Without Piper, Windows SAPI voice availability and quality depend on the machine.
- Voice capture uses the browser/OS default microphone; selecting a specific input device is not supported. Push-to-talk requires the user to stop and start each recording.
- Walk & Talk is not hands-free, does not listen in the background, and cannot detect falls, share location, contact anyone, or monitor an emergency.
- Saved voice transcripts are local and unencrypted. Raw audio is not stored, but transcripts contain sensitive text and should be protected like journal content.
- Medication, symptom, goal, question, and clinic-contact records are local SQLite data and are not encrypted at rest. The follow-up report is deterministic; it does not include journal entries unless individual excerpts are reviewed and explicitly confirmed. The local app has a single-user data model and does not provide authentication.
- Automated tests cover the audio pipeline with generated speech, not live browser microphone hardware. The manual checklist above remains required for a release check.
