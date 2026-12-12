# Security and Privacy Notes

Mental Health Buddy is a local-first, single-user wellness application. These
notes describe the current implementation; they are not a security
certification or guarantee that sensitive information is risk-free.

## Current safeguards

- Ollama defaults to `http://localhost:11434`; `MHB_OLLAMA_HOST` can point
  elsewhere, so users should verify the endpoint they configure.
- SQLite queries use parameterized operations. Local databases and common
  secret/configuration files are excluded by `.gitignore`.
- Text chat is kept in Streamlit session state rather than persisted as a
  conversation history in SQLite.
- Saved voice transcripts are opt-in. Raw audio is not stored by the
  application; the reviewed transcript enters the chatbot flow.
- Personalization excludes journal text. Saved memory use is consent-controlled.
- Medication and symptom records are local; follow-up reports are deterministic.
- AI chat performs rule-based safety screening before model generation, and a
  crisis-level response bypasses the Ollama request.

## Important limitations

- The SQLite database is **not encrypted at rest**. Protect the file and the
  operating-system account.
- The app has no authentication, multi-user access controls, cloud sync, or
  built-in backup/recovery.
- Changing `MHB_OLLAMA_HOST` may send prompts and any included context to a
  non-local endpoint. Selected journal excerpts may be sent to that endpoint
  only when the user requests an AI summary for a wellness report.
- Optional speech and transformer models may be downloaded from external
  sources during setup. Inference is local after preparation.
- Safety and emotion detection are heuristic/fallible and have not been
  clinically validated. The app cannot monitor emergencies or contact help.
- This repository does not currently document an independent security audit or
  penetration test.

## Handling sensitive information

Do not use the project as a shared public service without adding and reviewing
authentication, authorization, secure deployment configuration, and appropriate
data protection. Do not commit `.env` files, API keys, SQLite databases,
journal entries, generated reports, or real user demonstration data.

## Reporting a security concern

No dedicated security contact or response-time commitment is configured in this
repository. Avoid posting exploitable details or private data in a public
issue. Contact the repository maintainer through the
[GitHub profile](https://github.com/krishnaganesha289-oss), or use GitHub's
private vulnerability reporting if it is enabled for this repository.
