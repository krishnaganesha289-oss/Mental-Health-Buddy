# Mental Health Buddy - Latest Demo Script

## Target
- Format: 1600x900 H264 MP4 (`hackathon_demo/mental_health_buddy_demo.mp4`)
- Source recording: Playwright webm (`hackathon_demo/raw/page@787c427e9d5f5d16e13490b425c26eb5.webm`)
- Data: isolated fictional demo database (`hackathon_demo/demo_data/mental_health_buddy.db` copy)

## Captured flow
1. Title / local-first overview
2. Dashboard
3. AI Companion (local Ollama text reply, safety-aware)
4. Voice Companion (new): push-to-talk, microphone consent, editable transcript, local STT/TTS, no raw-audio storage
5. Walk & Talk (new): push-to-talk check-in screen, explicit not-hands-free / not-emergency-monitoring copy
6. Mood tracker (save fictional check-in)
7. Insights
8. Journal
9. Thought Reframer
10. Mindful Play Studio
11. Wellness report preview
12. Settings (voice/privacy/Ollama/data controls)
13. Automated tests screenshot (pytest result)
14. Closing safety disclaimer

## Testing evidence
- Command: `.\.venv\Scripts\python.exe -m pytest -q`
- Result: `237 passed, 3 skipped in 25.40s`
- Real-engine voice integration (previously run during Task 10): `MHB_RUN_VOICE_INTEGRATION=1` -> `3 passed`
- Streamlit health smoke (Task 10): `/_stcore/health` ok, root 200.

## Notes
- No synthetic narration; captions are baked into the video.
- Voice pages are shown with consent/privacy controls; no fake human microphone conversation is claimed.
- The app is a wellness companion, not diagnosis, therapy, or emergency monitoring.
