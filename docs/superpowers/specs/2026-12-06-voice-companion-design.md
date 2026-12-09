# Voice Companion and Walk & Talk — Design

Date: 2026-12-06
Status: Implemented 2026-12-09 (English-only scope; real-engine integration and full regression verified)
Scope: Full design (multi-part feature)

## 1. Intent

Add a real, two-way local voice companion to Mental Health Buddy:

- Speak naturally, see an editable transcript, get an AI reply from the existing
  Ollama companion, and hear that reply.
- Continue a conversation across turns and switch between text and voice without
  losing the live context.
- Use a dedicated, calm, immersive Voice Companion page and a distraction-free
  Walk & Talk page.
- Keep the existing app intact: dashboard, mood tracker, journal, insights,
  wellness tools, thought reframer, wellness report, memories, profile, settings,
  AI Companion, database records, safety logic, and emotion logic.

This is an addition and an upgrade, not a rebuild.

## 2. What already exists (must be preserved)

The repository already contains uncommitted, partially built voice and profile
work created before this design:

- `modules/profile.py`, `app_pages/profile.py`, and schema-v4 `user_profile`
  table with communication-style preferences.
- `modules/speech_to_text.py`: basic faster-whisper transcription, but it loads a
  new model on every call and has no confidence, duration, or silence metadata.
- `modules/text_to_speech.py`: pyttsx3/SAPI only, no neural voice, no Markdown
  sanitising, system-voice listing only.
- `app_pages/chat.py`: an optional voice mode using `st.audio_input`, transcript
  review, and manual/automatic read-aloud. It is not consent-gated and has no
  saved voice conversations.
- `core/chatbot.py`: safety-first pipeline. Crisis input bypasses the model and
  returns fixed support text. Emotion is detected and attached but not injected
  into the prompt. Profile/mood/memory context is passed in by the chat page.
- Schema version 4 with `app_settings`, `consent_settings`, `user_profile`, and
  all existing health records.

The new work extends these modules. It does not replace them.

## 3. Goals

- A reliable push-to-talk cycle: record → transcribe → review/edit → AI reply →
  speak → repeat.
- Premium voice UI with distinct IDLE, LISTENING, PROCESSING, REVIEW, THINKING,
  SPEAKING, and ERROR states.
- Natural local speech synthesis with a clear fallback when the neural voice is
  unavailable.
- One shared AI brain: the existing `Chatbot`, Ollama client, safety system,
  emotion detector, personal context, and consent rules.
- Explicit microphone consent; no background recording; no raw-audio storage.
- User-controlled transcript persistence with deletion.
- Three optional voice communication styles that cannot weaken safety.
- Walk & Talk with a large mic, minimal visuals, clear recording indicator, and
  an immediate stop control.
- Graceful failure on Windows laptops without a GPU.

## 4. Non-goals

- No always-on or hands-free continuous listening. Push-to-talk only.
- No voice-tone emotion recognition. Emotion is inferred from transcript words
  only, with uncertainty shown.
- No diagnosis, therapy replacement, emergency monitoring, or emergency-service
  contact.
- No cloud speech APIs, paid services, or required network inference.
- No raw audio files in the database or permanent storage.
- No second AI service, second safety system, or second conversation engine.
- No new frontend framework.
- No phone/LAN deployment in this version. Walk & Talk targets the Windows laptop
  at `http://localhost:8501` (a secure context). Phone use over plain HTTP is
  explicitly out of scope because browser microphone access would be blocked;
  supporting it would require a separate HTTPS/reverse-proxy setup.

## 5. Anti-goals (would make this a failure even if it runs)

- A fake microphone button, simulated transcription, or placeholder reply.
- Recording without consent or continuing to record after the tab/page is left.
- Speaking a different text than the one displayed.
- Letting a style prompt bypass crisis handling.
- Saving transcripts silently, or logging transcript content.
- Breaking the existing AI Companion or any current page.
- Claiming offline operation when a model download or cloud call is required.

## 6. Constraints

- Python 3.11, Streamlit 1.67.0, Windows 10/11.
- Intel i5-1135G7, 4C/8T, ~12 GB RAM, Intel Iris Xe, no CUDA.
- Local Ollama with `llama3.2:3b`.
- SQLite schema v4 must migrate in place to v5 without losing records.
- Existing tests must keep passing; new tests must be runnable without a mic or
  network.
- Only local/offline-capable engines; optional model downloads must be explicit
  and documented.
- Single-user local app; user isolation already means one local database.

## 7. Approaches considered

### Recording / interface

1. **Built-in `st.audio_input` only.** Simplest and most reliable browser mic
   handling, but no in-page animated recording stage, no in-component playback
   controls, and a visibly generic Streamlit experience. Rejected as the primary
   experience.
2. **Custom Streamlit component only.** Full control of the mic button, orb,
   timer, silence stop, and playback, but a browser or iframe permission problem
   would leave the user with no recorder. Rejected as the only path.
3. **Both, with automatic fallback (chosen).** Build the premium custom component
   as the primary recorder, and expose the built-in recorder as a fallback when
   the component reports a permission/device/format error or the user chooses it.
   This was the user's explicit choice.

### Speech-to-text

- **faster-whisper `base.en`, CPU int8 (chosen).** Pure-Python wheel, CTranslate2
  CPU inference, built-in VAD, PyAV decodes browser WebM/OGG/MP4, no GPU needed.
  Better accuracy than `tiny.en` while still usable on this laptop.
- Whisper via PyTorch: much heavier install and slower on CPU. Rejected.
- Cloud STT: violates privacy/local-first requirements. Rejected.

### Text-to-speech

- **Piper neural TTS primary + pyttsx3/SAPI fallback (chosen).** Piper produces
  natural speech, runs on CPU via onnxruntime, and is already partially relevant
  to the existing Python stack. The fallback guarantees the feature still works
  if the Piper wheel/voice model is unavailable. (The user selected "both" only
  for recording paths; this TTS pairing was already the recommended direction.)
- pyttsx3 only: reliable but robotic; rejected as the primary voice.
- Cloud TTS: violates local-first requirements. Rejected.

## 8. Architecture

```
 app_pages/voice_companion.py ─┐
 app_pages/walk_talk.py ───────┴──> modules/voice_controller.py
 app_pages/settings.py ─────────────> modules/voice_input.py
                                       (consent, payload validation,
                                        decode/duration/silence)
                                     modules/speech_to_text.py
                                       (cached faster-whisper)
                                     modules/text_to_speech.py
                                       (Piper + system fallback)
                                     core/chatbot.py
                                       ├── modules/safety.py
                                       ├── modules/emotion_detector.py
                                       ├── modules/personalization.py
                                       └── core/ollama_client.py

 app_pages/chat.py ──> existing inline voice code
                       (st.audio_input + transcript review + read-aloud)
                       + microphone consent gate + link to Voice Companion
                       + shared chatbot / STT / TTS services

 components/voice_recorder/index.html
   (mic, orb, timer, silence stop, playback)
 database/db.py (schema v5, voice persistence, settings)
 utils/app_state.py (cached services)
 utils/voice_ui.py (shared status/transcript/settings UI)
```

The voice controller owns the interaction lifecycle for the two new voice pages.
It never talks to Ollama directly; it calls `Chatbot.respond`. It never decides
crisis policy; it uses the safety-first response returned by `Chatbot`. It never
writes raw audio.

The existing AI Companion keeps its inline voice code to avoid a risky refactor.
It gets only the consent gate, a link to the immersive page, and compatibility
with the upgraded STT/TTS services. This is a deliberate scope boundary: the
controller is not retrofitted into the text page.

## 9. State machine

```
IDLE ──mic press──> LISTENING ──stop/silence/max──> PROCESSING
  ^                                                   │
  │                                            transcription
  │                                                   v
  └──────────── retry/clear ─────────────────────── REVIEW
                                                      │ send
                                                      v
                                                  THINKING
                                                      │ reply ready
                                                      v
                                                  SPEAKING ──end/stop──> IDLE
                                                      │
                                                  TTS failure
                                                      v
                                             IDLE (text still shown)
```

Any stage can move to **ERROR** with a user-safe message and a retry path.
Important rules:

- The microphone is opened only after an explicit click and consent.
- Recording stops on the component's stop button, after silence, at the maximum
  duration, or when the tab/page is hidden or unloaded.
- The transcript is always shown for review before it is sent to the AI.
- The displayed reply is generated first, then the same text is synthesised.
- A TTS failure does not discard the reply.
- An STT failure does not discard the previous conversation.

## 10. Recorder component

### 10.1 Custom component

`components/voice_recorder/index.html` is a self-contained v1 Streamlit
component (HTML/CSS/JS, no npm build). It uses the documented component protocol:
`streamlit:componentReady`, `streamlit:setFrameHeight`,
`streamlit:setComponentValue`, and receives `streamlit:render` args.

Python declares it with `st.components.v1.declare_component("voice_recorder",
path="components/voice_recorder")`.

Props sent by Python:

```python
{
  "phase": "idle|processing|review|thinking|speaking|error",
  "audio_b64": "...",          # TTS WAV while speaking
  "audio_mime": "audio/wav",
  "play_token": 4,             # increments per new reply
  "autoplay": True,
  "max_seconds": 90,
  "compact": False,            # Walk & Talk uses True
  "theme": {"primary": "#2F6F6B", "bg": "#F7F7F3", "text": "#22313A"},
  "error": None,
}
```

Values returned to Python:

```python
{"kind": "recording", "recording_id": "...", "audio_b64": "...",
 "mime": "audio/webm;codecs=opus", "duration": 12.3, "peak": 0.42}

{"kind": "playback_ended", "token": 4}
{"kind": "stop_playback", "token": 4}
{"kind": "error", "code": "permission_denied|no_device|unsupported|empty|recorder_error",
 "message": "..."}
```

Component behaviour:

- Idle: large circular mic button, calm orb, "Tap to speak", privacy note.
- On click: `getUserMedia({audio: true})`; if denied/unavailable, send an error.
- Record with `MediaRecorder`, choosing the first supported MIME:
  `audio/webm;codecs=opus`, `audio/webm`, `audio/ogg;codecs=opus`, `audio/mp4`.
- Show LISTENING, elapsed time, amplitude bars via `AnalyserNode`, and a clear
  Stop button.
- Track speech onset and stop automatically after ~2.5 s of silence once speech
  has started, or at `max_seconds`. This is a recording convenience, not a
  hands-free conversation loop.
- On stop: stop tracks, read the Blob, reject empty/<0.4 s clips, base64-encode,
  send the recording, and show local "Processing…" until the next render.
- Stop all tracks on `pagehide`, `beforeunload`, and when the document becomes
  hidden. No background recording.
- While `speaking`, show the reply waveform/progress and Play/Pause, Stop, and a
  progress bar. Auto-play only when the new `play_token` changes and autoplay is
  enabled; if the browser blocks autoplay, show a visible Play button.
- Hide the mic while speaking/processing/review; the page's controls handle the
  next action.
- Resize the iframe to content with a `ResizeObserver` and
  `streamlit:setFrameHeight`.
- All styling uses CSS variables from `theme`, with safe fallbacks, so the
  component matches the app's calm teal/sage identity.

### 10.2 Native fallback

The same page always offers "Trouble recording? Use the browser recorder" in an
expander, and automatically switches to it after a component mic error. The
fallback is `st.audio_input("Record a message", sample_rate=16000)`. Browser UI
handles permission and the recording indicator. Python validates the uploaded
bytes, duration, size, and MIME before transcription. The recording is held only
in session memory.

### 10.3 Consent

Microphone consent is stored in `consent_settings` under `voice_microphone`.
No recorder is rendered until it is true. The consent card explains:

- the mic is active only while recording;
- audio is processed locally and not stored;
- the browser shows its own recording indicator;
- consent can be revoked in Settings at any time.

The existing AI Companion voice mode also gets this gate; it currently does not
have one.

## 11. Speech-to-text service

Upgrade `modules/speech_to_text.py` while keeping the existing `transcribe_audio`
and `stt_status` API.

- Engine: faster-whisper, CPU, `compute_type="int8"`.
- Default model for the voice pages: `base.en`. The chat page's current `tiny.en`
  default remains available.
- Lazy model loading with a module-level cache/lock (one model per name), so a
  Streamlit rerun does not reload weights.
- `vad_filter=True`, `beam_size=1`, language default `en` for voice pages.
- Validate: non-empty bytes, max 10 MB, max 120 s, supported MIME/suffix.
- Write only to a temporary file; always unlink in `finally`.
- Extend `TranscriptionResult` with `confidence` (`high|medium|low|unknown`),
  `avg_logprob`, `no_speech_prob`, and `segment_count`; existing callers keep
  working because the new fields have defaults.
- If the result is empty, too short, or dominated by no-speech probability,
  raise a clear `SpeechToTextError` ("I couldn't hear clear speech…") instead of
  returning invented words.
- Confidence rules (deterministic and unit-testable):
  - Reject with "couldn't hear clear speech" when `info.duration < 0.4` seconds,
    there are no non-empty segments, or the maximum segment `no_speech_prob`
    exceeds `0.70`.
  - Otherwise aggregate the minimum segment `avg_logprob` (conservative) and
    map `>= -0.50` to `high`, `>= -1.00` to `medium`, else `low`.
  - Return low-confidence text instead of discarding it; the review UI asks the
    user to check it. Never fabricate missing words.
- First-use download: the voice pages show a one-time notice that `base.en`
  needs a ~75 MB local model download and offer a "Prepare speech recognition"
  button. If the user records before preparing, the download happens with a
  visible "Preparing speech model…" spinner, never silently in the background.
- `stt_status` reports whether the package/model cache is available without
  downloading anything.

## 12. Text-to-speech service

Upgrade `modules/text_to_speech.py` while keeping the existing
`synthesize_speech(text, rate=..., voice_id=...)` signature and
`SynthesisResult` compatible.

- Primary: Piper `piper-tts` (import `piper_tts`) with
  `en_US-lessac-medium` as the default voice, 22.05 kHz mono WAV.
- Fallback: pyttsx3/SAPI5, existing behaviour.
- `engine="auto"`: use Piper only if the package and voice model are already
  prepared; otherwise use the system voice. This avoids a surprise 60 MB download
  during a reply.
- `engine="piper"`: use Piper; if the voice is missing, raise a clear error that
  offers preparation. The Voice Companion exposes a "Prepare neural voice"
  button, which downloads the `.onnx` and `.onnx.json` from
  `rhasspy/piper-voices` (revision `v1.0.0`) into `data/models/piper/`.
- `engine="system"`: pyttsx3 only.
- Curated Piper voices (installed status shown, never offered as ready until
  downloaded): `en_US-lessac-medium`, `en_US-ryan-medium`,
  `en_GB-alba-medium`.
- Speed: user speed `0.8–1.3` maps to Piper `length_scale = 1 / speed` and to a
  SAPI rate around `170 * speed`. The legacy `rate` argument is converted if
  `speed` is not supplied.
- Sanitise only the spoken copy: remove fenced code blocks, inline code markers,
  Markdown emphasis/headings/links syntax, bullet markers, emoji, and excessive
  symbols; turn newlines into short pauses. Keep phone numbers, punctuation, and
  the full crisis text. Do not truncate crisis support text; ordinary replies are
  already short, and a 4,000-character safety cap remains.
- Return `engine` in `SynthesisResult` (`piper:<voice>` or `pyttsx3-sapi`) and
  a MIME type of `audio/wav`.
- `list_voices()` remains system-voice listing for backward compatibility; add
  `list_tts_voices(engine)` for the new settings.
- Backward-compatibility rule for the existing AI Companion: a `voice_id` that
  does not start with `piper:` forces the system engine, so a user-selected SAPI
  voice is never silently replaced by Piper. An empty/`None` voice id follows the
  requested engine (`auto` uses prepared Piper, else system).
- Synthesis runs in the request thread with a spinner; failures raise
  `TextToSpeechError` and never crash the page.

## 13. AI integration

Reuse `core.chatbot.Chatbot` and `ChatResponse`. Do not add another LLM client.

Add an optional `style` keyword to `Chatbot.respond` and `build_messages`:

```python
respond(user_text, history=None, *, context=None, emotion=None, style=None)
```

Voice styles:

- `empathetic` — Empathetic Listener: patient, reflective, validating; one gentle
  question.
- `guide` — Gentle Guide: calm, structured, one practical next step or question.
- `coach` — Stoic Coach: direct, realistic, constructive; no harshness, no
  motivational clichés.

A style adds a short system message after the base system prompt. Style text is
explicitly subordinate to safety, privacy, and honesty rules. Changing style
never changes the crisis path.

When `style` is present and an emotion estimate exists (and the input is not a
crisis), add a compact system note: the estimate comes from the user's words,
is uncertain, is not a diagnosis, and should inform tone without being named as
fact. This keeps existing text-chat prompt structure and tests unchanged, while
giving voice the requested emotional context.

Crisis handling remains first and unchanged:

1. `assess_safety(text)`.
2. If crisis: return `crisis_response()` immediately; no emotion, no style, no
   Ollama call.
3. Otherwise: emotion estimate, `ensure_model`, model reply, safety note.

Voice also passes `context=build_personal_context(db).prompt_block()` so the
existing profile, mood summary, and approved memories apply. Journal text and
raw chat are never included.

Spoken and displayed text are the same string from `ChatResponse.text`. TTS may
strip Markdown for pronunciation, but it must not add, omit, or reorder content.

## 14. Emotion intelligence

Reuse `modules.emotion_detector.detect_emotion`.

- Analyse the reviewed transcript, not the audio.
- Display primary label, confidence/uncertainty, and a caption that it is a
  text-based estimate, not a diagnosis or tone reading.
- Classify presentation as `explicit`, `inferred`, or `uncertain` with these
  deterministic rules, evaluated after the transcript is edited and before the
  reply is generated:
  - **Explicit**: the text matches a first-person feeling statement such as
    `I feel …`, `I'm …`, `I am …`, or `feeling …` followed by a known emotion
    word/synonym (anxious, sad, lonely, angry, stressed, overwhelmed, afraid,
    frustrated, happy, calm, etc.).
  - **Uncertain**: primary is `neutrality`, `mixed` is true, the detector
    returns no usable result, or the transformer confidence is below `0.45`.
  - **Inferred**: any other non-neutral result. For the lexicon backend (which
    has no numeric confidence), treat a top score of at least 2 cue hits with a
    margin of at least 1 over the next emotion as inferred; weaker evidence is
    uncertain.
- `voice_messages.emotion_source` stores this presentation label
  (`explicit`/`inferred`/`uncertain`), not the backend name. The review card
  always shows "text estimate, not a diagnosis"; certainty wording comes from the
  backend/confidence rule above.
- Use it as tone context for the reply; never as a fact, diagnosis, or permanent
  memory. No emotion result is written to `memories`.

## 15. Conversation persistence and live context

### 15.1 Live context (shared, session-only)

`st.session_state.messages` remains the single live conversation for both pages.
Voice appends the same message dictionaries used by text chat (plus optional
`source: "voice"` and voice metadata). This means:

- switching from text to voice keeps context;
- switching back shows the voice turns in the AI Companion;
- clearing the AI Companion clears the live context;
- none of this is persisted unless the user explicitly saves a voice
  conversation.

Saved voice conversations are separate database records for later review; they
are not automatically re-injected into live chat. The UI says so.

### 15.2 Saved transcripts (opt-in)

Schema v5 adds:

```sql
CREATE TABLE voice_conversations (
  id          TEXT PRIMARY KEY,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL,
  ended_at    TEXT,
  mode        TEXT NOT NULL CHECK (mode IN ('companion','walk_talk')),
  style       TEXT NOT NULL,
  title       TEXT NOT NULL DEFAULT '',
  message_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE voice_messages (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id   TEXT NOT NULL
                    REFERENCES voice_conversations(id) ON DELETE CASCADE,
  role              TEXT NOT NULL CHECK (role IN ('user','assistant')),
  content           TEXT NOT NULL,
  created_at        TEXT NOT NULL,
  emotion_primary   TEXT,
  emotion_confidence REAL,
  emotion_source    TEXT,
  crisis            INTEGER NOT NULL DEFAULT 0,
  safety_level      TEXT,
  support_message   TEXT
);

CREATE INDEX idx_voice_conversations_created_at
  ON voice_conversations(created_at);
CREATE INDEX idx_voice_messages_conversation
  ON voice_messages(conversation_id, id);
```

Migration is `CREATE TABLE IF NOT EXISTS` plus `PRAGMA user_version = 5`; all v4
tables and rows are left untouched.

When saving is on, the controller creates the conversation on the first turn
(title from the first user message, truncated to 80 characters) and inserts each
user/assistant message. When off, no rows are created. Raw audio and base64 are
never stored.

Session boundaries and lifecycle:

- A **voice session** begins when the user first sends a reviewed transcript on
  Voice Companion or Walk & Talk. Before that first send, the save toggle and
  style can be changed freely.
- One session belongs to one mode. Navigating to the other voice page with an
  active session finalizes it (if it has turns) and starts a new session, so a
  row's `mode` is unambiguous. Switching before the first send simply changes the
  mode in place.
- **End conversation** finalizes the saved row (`ended_at`, `message_count`) and
  clears the voice session. It does **not** clear the shared live
  `st.session_state.messages`; the text chat continues to show that conversation.
  If saving was off, there is nothing to finalize or delete.
- **Clear conversation** in the AI Companion clears only the live session
  messages. It never deletes saved voice rows; those are deleted explicitly from
  the Voice Companion's saved-conversation list.
- Changing style mid-session applies to subsequent turns and updates the saved
  row's `style` to the latest value.
- If the browser closes without End, an already-created saved row remains with
  `ended_at` NULL and can be reviewed or deleted later.
- Deleting a saved conversation never alters the live chat or the app's mood/
  journal/memory records. The UI says so before deletion.

Database methods:

- `create_voice_conversation(...)`
- `add_voice_message(...)`
- `finalize_voice_conversation(id)`
- `list_voice_conversations(limit=50)`
- `get_voice_conversation(id)` with messages
- `delete_voice_conversation(id)`
- `clear_voice_conversations()` (returns count)
- `get_app_setting(key, default=None)` / `set_app_setting(key, value)` /
  `delete_app_setting(key)`

`clear_all_user_data()` also deletes voice messages/conversations and returns a
`voice_conversations` count. Existing data and profile deletion behaviour is
preserved.

## 16. Voice settings

Persist in `app_settings` (local SQLite), with safe defaults:

| Key | Default | Values |
| --- | --- | --- |
| `voice_enabled` | `1` | speak replies |
| `voice_speed` | `1.0` | 0.8–1.3 |
| `voice_engine` | `auto` | auto / piper / system |
| `voice_name` | `en_US-lessac-medium` | curated Piper voices |
| `voice_system_id` | empty | selected SAPI voice id (system engine only) |
| `voice_autoplay` | `1` | start playback automatically |
| `voice_recorder` | `premium` | premium / native |
| `voice_save_transcripts` | `0` | opt-in default |
| `voice_style` | `empathetic` | empathetic / guide / coach |
| `voice_max_seconds` | `90` | 15–120 |
| `stt_model` | `base.en` | tiny.en / base.en / etc. |

Microphone consent uses `consent_settings.voice_microphone`.

Precedence and authority:

- Environment variables provide **initial defaults** only. A stored
  `app_settings` value wins once the user saves a setting.
- The voice pages load settings from `app_settings` on each render. `voice_enabled`,
  `voice_speed`, `voice_engine`, voice selection, autoplay, and recorder mode are
  persistent user settings.
- Style is a persistent default, but the session strip can change it for the
  current session; the change also updates the saved default.
- "Save this conversation" is a **per-session** choice initialized from
  `voice_save_transcripts`. It is not written back unless the user changes the
  default in Settings.
- `MHB_WHISPER_MODEL` remains the canonical environment variable (the existing
  module already reads it); `config.settings.stt_model` resolves it. The chat
  page's model selector starts from this value, and the voice pages default to
  `base.en` unless the user has saved another model.
- "Erase local data" deletes records and consent flags, including saved voice
  conversations. It does not delete general UI preferences in `app_settings`;
  Settings explains that distinction. Users can revoke microphone consent
  separately without erasing health records.

Settings UI additions:

- Enable/disable spoken replies.
- Speech speed slider.
- Engine selector, showing which engines are actually available.
- Voice selector, showing prepared Piper voices and system voices; unprepared
  Piper voices are labelled "download on use" or shown only after preparation.
- Recorder preference and a short explanation of the fallback.
- Autoplay toggle.
- "Save new voice conversations by default" toggle.
- Default style.
- Microphone consent status with an explicit revoke button.
- "Prepare neural voice" button with progress and a friendly failure message.
- "Test voice" button that synthesises a short local sentence.
- Language: **English (US)** only, with a caption that recognition is English-only
  in this build. No Hindi/Kannada/etc. option is displayed because STT does not
  support a full conversation in those languages. (Piper has some non-English
  voices, but they are not offered without matching STT.)

Settings load from DB on page render; saving writes only changed keys.

## 17. Pages

### 17.1 Voice Companion (`app_pages/voice_companion.py`)

Header: "Voice Companion" + caption "Speak naturally. Audio is processed on this
device and is not stored."

Layout, top to bottom:

1. Safety banner (existing `safety_banner()`).
2. Consent card if consent is missing. No recorder until accepted.
3. Session strip: style selector, save-transcripts switch (before first turn),
   voice on/off, settings link.
4. Main stage: premium orb/mic component or native recorder fallback. Large
   status label and a one-line hint per state.
5. Review card: "I heard" + editable transcript + confidence badge + emotion
   estimate + Send / Record again / Clear.
6. Latest reply card: assistant text, emotion badge, safety/support card, TTS
   status, playback controls, "Record next" / "Stop speaking".
7. Compact recent-turn list (last 3 exchanges) so the page is not a wall of chat.
8. Controls: Mute/Stop speaking, End conversation, Switch to text chat,
   Delete saved conversation (if saved).
9. Saved voice conversations: list with date, mode, style, message count; view
   and delete; "Delete all saved conversations" with confirmation.
10. Footer: privacy caption, not-a-therapist/not-emergency note, "emotion is a
    text estimate" note.

State visuals use a calm radial pulse for listening, a slow processing ring, a
gentle waveform while speaking, and a muted error card. No neon, no excessive
gradient, no fake audio bars.

### 17.2 Walk & Talk (`app_pages/walk_talk.py`)

- Large mic, minimal text: "Tap to speak", one-line status, last reply.
- Save/voice toggles in a collapsed "Session options" expander.
- Clear recording indicator (component already shows it), immediate Stop, End.
- Crisis support text is shown in full and spoken.
- Caption: "Keep your eyes up. Stop walking and find a safe place before you
  record." Do not encourage screen use while walking.
- Explicitly says this is not emergency monitoring or hands-free.
- Uses the same controller, consent, safety, persistence, and TTS.

### 17.3 Existing AI Companion changes

- Keep its current inline voice mode and read-aloud. It does **not** adopt the
  new voice controller; it only gains the consent gate and a link to the new
  Voice Companion for the immersive experience.
- Its TTS calls keep working through the backward-compatible signature and the
  system-voice rule in §12.
- No removal of existing text chat, suggestions, emotion/safety rendering, or
  personalisation.
- Its STT model selector starts from the configured `stt_model` instead of a
  hardcoded `tiny.en`, but a per-session selection still wins there.

## 18. Privacy and data control

- Microphone is opt-in and only active during an explicit recording.
- No background, continuous, or automatic recording.
- No raw audio in SQLite or permanent files; temp files are unlinked in `finally`.
- No transcript content in logs or exception messages. Log only error types and
  non-sensitive status.
- Audio never leaves the device. The only network use is optional one-time model
  downloads from Hugging Face (STT/Piper) and local Ollama inference; this is
  documented and can be pre-prepared/offline afterwards.
- Transcripts are saved only when the user enables saving; the page states this
  before recording. Unsaved conversations are not written to the DB.
- Saved voice conversations can be viewed and deleted individually or all at
  once; "Erase local data" includes them.
- Live `st.session_state.messages` is shared between text and voice for
  continuity and remains browser-session-only.
- The app remains single-user/local; existing user isolation and DB security are
  unchanged.
- No emotion interpretation is stored as a memory.

## 19. Crisis and safety

- `Chatbot.respond` runs `assess_safety` before any style, emotion, model, or TTS
  work.
- Crisis responses bypass Ollama and use the fixed verified support text (AASRA,
  112, 988, findahelpline.com; explicit "not an emergency service" statement).
- The crisis reply is displayed in full and spoken in full, with no truncation.
- No generic wellness exercise is offered as a substitute for urgent help.
- Style prompts cannot override the crisis path; tests assert this.
- If STT mishears, the review step lets the user correct the transcript before
  sending. The app never claims speech recognition is perfect.
- The app cannot contact emergency services and says so.

## 20. Performance

- Lazy-load faster-whisper once per model with a lock; reuse across reruns.
- Lazy-load one Piper voice with a lock; reuse.
- Do not load multiple STT or TTS models simultaneously.
- `base.en` int8 for voice; `tiny.en` remains available for the lighter chat mode.
- Limit recordings to 90 s (max 120 s accepted) and uploaded audio to 10 MB.
- Limit replies by prompt design and a 4,000-character TTS safety cap.
- Use spinners for transcription, model preparation, AI thinking, and synthesis.
- Streamlit blocks only the active session's script run; no background threads
  are introduced for inference.
- Catch and surface model-download, missing-device, and permission errors.

## 21. Error handling

| Failure | Behaviour |
| --- | --- |
| Mic permission denied | Clear message; native recorder fallback; no crash |
| No audio device | Clear message; text chat link |
| Empty/short/silent clip | "I couldn't hear clear speech"; retry |
| Unsupported audio format | Clear message; retry/native fallback |
| STT model missing/download fails | Clear message with network/install hint; retry |
| Low-confidence transcript | Return text, mark low confidence, require review |
| Ollama unavailable/missing model | Keep transcript, show error, retry, text chat link |
| TTS/Piper failure | Keep displayed reply, show notice, fall back to system voice |
| TTS system failure | Keep displayed reply, hide playback, no crash |
| Browser autoplay blocked | Show visible Play button |
| Duplicate component value | Ignore by `recording_id` |
| Tab/page hidden while recording | Component stops tracks immediately |

## 22. Testing

### Unit tests (no mic, no network)

- STT: empty, too short, silence, no-text, low confidence, error wrapping, model
  caching call count, temp cleanup, result metadata. Inject a fake model; use
  synthetic WAV bytes.
- TTS: Markdown/code/link cleaning, speed mapping, Piper fake voice, system
  fallback, failure wrapping, WAV result, crisis text not truncated, legacy
  `rate` compatibility. Inject fake engines.
- Voice controller: full cycle with fake STT/TTS/Chatbot; crisis skips style and
  TTS still speaks; TTS failure still shows text; unsaved vs saved persistence;
  duplicate recording ignored; stop/mute/end; style passed; emotion passed;
  no memory writes.
- Voice input: payload/mime/size/duration validation; base64 decode; duplicate
  IDs; silent/empty detection; native bytes hashing.
- Database: v5 migration preserves v4 data; create/add/finalize/list/get/delete/
  clear voice conversations; app settings roundtrip; `clear_all_user_data`
  includes voice and profile; cascade delete.
- Chatbot: existing tests unchanged; style system message; emotion note only
  with style; crisis ignores style; no style leak in text chat.
- UI helpers: state labels, transcript review rendering guards, emotion source
  labels. Streamlit `AppTest` smoke test for the pages without a mic, if stable.

### Integration tests (synthetic speech only)

- Piper synthesises a known sentence to WAV; faster-whisper transcribes it; check
  expected words approximately. This validates the real local TTS→STT path
  without a human voice.
- Ollama `llama3.2:3b` returns a non-empty reply for a short prompt.
- Crisis path returns fixed support text without Ollama.
- Existing full test suite.

### Manual browser checklist (Windows)

- Microphone permission prompt and denial path.
- Premium component records, shows timer/bars, stops on silence.
- Native fallback records.
- Transcript review/edit/retry.
- Reply display, autoplay, pause/stop/replay.
- Walk & Talk large mic and stop.
- Consent revoke blocks the mic.
- Save on/off, list/view/delete saved conversations, erase all data.
- Text chat still works; dashboard and existing pages still load.

Only tests actually executed will be reported as passing.

## 23. Documentation and dependencies

- Add to `requirements.txt` / `pyproject.toml`: `faster-whisper==1.2.1`,
  `piper-tts==1.9.0`, `pyttsx3==2.99` (and their transitive deps).
- Add voice env defaults to `config/settings.py` and `.env.example`:
  `MHB_WHISPER_MODEL=base.en` (existing variable name), `MHB_STT_DEVICE=cpu`,
  `MHB_STT_COMPUTE_TYPE=int8`, `MHB_PIPER_VOICE=en_US-lessac-medium`,
  `MHB_PIPER_DIR=data/models/piper`, `MHB_TTS_ENGINE=auto`.
- Add `data/models/`, `data/tmp/` to `.gitignore`.
- README: voice overview, engines, install, model downloads, enabling voice,
  privacy, limitations, troubleshooting, startup command.
- `docs/architecture.md`: voice modules and schema v5.
- `docs/testing-and-limitations.md`: voice test matrix and manual checks.
- Note Piper is GPL-3.0-or-later and each voice model has its own license;
  `en_US-lessac-medium`/`ryan` voice model cards must be linked/credited.

## 24. Known limitations

- Speech recognition is English-only in this build. Kannada/Hindi TTS voices are
  not offered because there is no matching STT conversation path.
- Push-to-talk, not hands-free continuous listening. Silence auto-stop ends a
  single clip only.
- Emotion is inferred from words, not voice tone; it is uncertain and not a
  diagnosis.
- First use may download the Whisper model (~75 MB for `base.en`) and the Piper
  voice (~60 MB); afterwards they run locally. No audio/transcripts are uploaded.
- Browser microphone and autoplay behaviour varies; the native recorder and a
  manual Play button cover failures.
- Walk & Talk is for the Windows laptop at `localhost`. It is not a phone
  experience; phone browsers need HTTPS, which this version does not set up.
- Piper adds a GPL dependency; voice model licenses vary.
- Single-user local app, no at-rest encryption, no emergency monitoring.
- Very noisy environments and strong accents may reduce accuracy; review/edit is
  required.

## 25. Implementation sequence

1. Schema v5, settings accessors, voice persistence, migration tests.
2. Upgrade STT (cache, confidence, validation) and TTS (Piper + fallback +
   sanitising) with unit tests.
3. Upgrade chatbot style/emotion notes with tests.
4. Voice controller + voice input validation with tests.
5. Custom recorder component; native fallback; consent gate.
6. Voice Companion page and shared UI helpers.
7. Walk & Talk page.
8. Settings page voice section; existing chat consent gate/link.
9. Real integration tests (Piper→Whisper, Ollama, crisis), manual browser checks.
10. README/docs/deps/.gitignore; full regression suite.

## 26. Decisions left to the builder

- Exact CSS values and microcopy, within the calm visual identity.
- Exact silence threshold/duration and amplitude bar styling.
- Which test helpers to share.
- Whether to add a Streamlit `AppTest` smoke test if the custom component makes
  it brittle.
- Final Piper voice list if a listed model is unavailable on Hugging Face at
  implementation time.
