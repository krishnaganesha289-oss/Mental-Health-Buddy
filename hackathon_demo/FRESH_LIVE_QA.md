# Fresh live walkthrough QA

## Recording

- Source: Playwright live-browser WebM recording
- Resolution: 1920 x 1080
- Fresh MP4: `demo/assets/Mental_Health_Buddy_Live_Demo.mp4`
- Duration: 281 seconds
- Frame rate: 30 FPS
- Data: fictional isolated database

## Verified

- Streamlit served HTTP 200.
- Ollama served HTTP 200 and `llama3.2:3b` was installed.
- The isolated fictional demo account/profile loaded.
- Dashboard, AI Companion, Mood tracker, Journal, Thought Reframer,
  Mindful Play Studio, and dashboard navigation were reached in the live run.
- The exported MP4 passed FFmpeg decode without reported errors.

## Not verified / failures

- The fresh Playwright AI Companion interaction remained at
  `Thinking locally...` for the sampled companion frames and did not show a
  completed response in the recording.
- Therefore, the fresh recording must not be presented as proof that the AI
  response completed successfully.
- The recording should not be published as the final 2-3 minute product
  demonstration until repeated live tests complete and the companion output,
  mood save, journal persistence, and remaining feature outputs are confirmed.

## Notes

The request is for a live functional test. A recording with a stuck loading
state is valuable QA evidence but is not a successful demonstration.
This is not a fabricated success or substitute for an actual live walkthrough.
