# Mental Health Buddy — HSIL Submission

## Project abstract

Mental Health Buddy is a local-first AI-powered mental wellness support system
for personal reflection. Built with Python, Streamlit, SQLite, and Ollama, it
combines mood check-ins, journaling, descriptive insights, optional
AI-supported conversation, and user-maintained follow-up records. It is not a
diagnostic or treatment tool and does not replace professional care.

## Problem and relevance

Personal wellness notes and check-ins can be fragmented across tools. Some
people may also prefer not to send personal reflections to a hosted assistant.
This project explores how a local-first application can support individual
reflection while making its privacy boundaries and non-clinical role explicit.

## Proposed solution

The application stores user-entered records in a local SQLite database and
connects to Ollama, configured to localhost by default, for optional
AI-supported conversation and summaries. Users can record mood and sleep,
write journal entries, review descriptive patterns, and prepare a selectable
wellness or appointment-follow-up report.

## Innovation and technical approach

- Local LLM integration through Ollama rather than a required paid cloud AI API.
- Persistent SQLite storage for personal records.
- User-controlled memory consent; journal text is excluded from companion
  personalization.
- Optional local speech recognition and speech output with explicit recording
  consent.
- A medication and wellness timeline built from user-entered events; it does not
  prescribe or infer causation.
- Editable, section-selectable report previews with explicit export controls.

## Architecture

Streamlit pages call Python feature modules. `core/chatbot.py` screens messages
before generation through the configured Ollama endpoint. Feature modules use
`database/db.py` for local SQLite persistence. Mood analytics summarize
recorded check-ins, and report modules prepare user-selected records for
preview/export. See [the architecture diagram](docs/architecture.md).

## AI integration and responsible use

The app's default model is `llama3.2:3b` served by Ollama on localhost. A
configured non-local Ollama host changes where prompts are sent. Optional
emotion analysis provides uncertain text signals, not diagnoses. Heuristic
crisis screening can miss or over-flag cases and cannot provide emergency
monitoring. Medication and symptom records are not sent to Ollama; only
explicitly selected journal excerpts may be included in an AI-generated
wellness report summary.

## Privacy approach

Personal records are stored in the user's configured local SQLite database.
Text chat history is session-only. Voice transcript saving is opt-in. The app
has no account system or cloud synchronization, and SQLite is not encrypted at
rest. Users must protect their device and verify any non-default Ollama host.

## Potential social impact

The project may make everyday self-reflection and personal record organization
more accessible to people who prefer a local tool. This is a potential use,
not a measured outcome: no user study, clinical evaluation, or impact
measurement is claimed.

## Limitations and future work

The application is single-user, unauthenticated, not encrypted at rest, and
not clinically validated. Model quality and availability depend on local
hardware and setup; speech is English-only. Future work could evaluate
accessibility, local backup/retention safeguards, safety false positives and
misses, and additional verified resource locales.

## Developer contribution

This repository represents the implementation and documentation in the
project. No personal awards, research study, clinical partnership, or user
impact results are claimed.
