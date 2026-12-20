# Mental Health Buddy Demo Report

## Deliverable
- Video: `hackathon_demo/mental_health_buddy_demo.mp4` (1600x900, H.264, ~206s)
- Screenshots: `hackathon_demo/screenshots/`
- Raw recording: `hackathon_demo/raw/page@787c427e9d5f5d16e13490b425c26eb5.webm`
- Automation script: `hackathon_demo/tools/latest_demo.js`

## What the demo shows
- Existing local-first features: Dashboard, AI Companion, Mood Tracker, Insights, Journal, Thought Reframer, Mindful Play, Wellness Report, Settings.
- Latest voice features: **Voice Companion** and **Walk & Talk** (push-to-talk, explicit microphone consent, editable transcript before send, local Whisper STT + Piper/SAPI TTS, no raw-audio storage, no hands-free/emergency-monitoring claims).
- Testing screenshot from a real pytest run.

## Automated test evidence
```text
237 passed, 3 skipped in 25.40s
```
Skipped tests are opt-in real-engine integration tests (`MHB_RUN_VOICE_INTEGRATION=1`).

## Safety/privacy notes shown
- Microphone is opt-in and push-to-talk.
- Audio is processed locally; raw recordings are not stored.
- Transcript saving is optional/local.
- Mental Health Buddy is not a therapist/diagnosis tool and not an emergency service.
