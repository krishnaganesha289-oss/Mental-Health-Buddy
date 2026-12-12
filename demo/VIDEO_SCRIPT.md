# Mental Health Buddy — HSIL Demo Video

## Production status

This file is the narration and recording plan. It does not represent a completed
video. The final MP4 must be recorded from the running application and reviewed
before it is described as ready or committed.

## Format

- Target duration: 2:50–3:00
- Frame: 16:9, 1920 × 1080, 30 fps
- Source: genuine browser capture of the local Streamlit app
- Audio: narration below, or the same text as readable subtitles
- Transitions: clean cuts or short crossfades; no simulated product UI
- Data: only the fictional values in the recording checklist below
- On-screen notice during medication screens: **FICTIONAL DEMONSTRATION DATA — NOT MEDICAL ADVICE**

## Scene-by-scene script

| Time | Screen/action | Narration / subtitle |
| --- | --- | --- |
| 0:00–0:15 | Title card over a genuine dashboard frame. Show the project name and the scope disclaimer. | “Mental Health Buddy is a privacy-first, local AI wellness companion. It brings reflection, mood check-ins, and personal wellness records together on your own device.” |
| 0:15–0:40 | Dashboard. Pause on its navigation and descriptive check-in summary. | “The dashboard is a starting point for everyday reflection. The app is designed for one local user, with clear controls for check-ins, journaling, insights, and settings.” |
| 0:40–1:15 | Enter a fictional mood check-in; show a fictional journal entry; open AI Companion and send the scripted, non-sensitive prompt. Show the actual generated response without editing it. | “A check-in can record mood, stress, sleep, and optional notes. Journal entries stay in the local database. The companion uses Ollama at the configured endpoint, which defaults to the local machine. Its reply is supportive reflection, not a clinical assessment.” |
| 1:15–1:45 | Insights, then Medication & Wellness → Overview & timeline. Inspect a fictional medication event. Keep the fictional-data notice visible. | “Insights summarize the entries a person chose to record; they do not prove cause or diagnose a condition. The medication timeline is a user-maintained record of entered events, not a prescription recommendation. Unknown dates and unrecorded check-ins are not treated as facts.” |
| 1:45–2:15 | My Wellness Report preview, then Medication & Wellness → Follow-up preparation. Show selected sections and preview; do not show private or real information. | “Reports are date-bounded and editable. Follow-up preparation brings together selected records and questions for a conversation with a healthcare professional. Journal excerpts are excluded unless the user selects them, reviews them, and confirms the preview.” |
| 2:15–2:40 | Settings/privacy copy; show the app’s scope and local configuration. Avoid entering crisis text during the recording. | “Text chat is session-only. Saved voice transcripts are optional, and raw audio is not stored. Safety screening can show human-support resources before model generation, but it can miss situations and is not emergency monitoring. The database is not encrypted at rest.” |
| 2:40–3:00 | Return to dashboard or title. Hold the closing text long enough to read. | “Mental Health Buddy supports personal reflection and wellness awareness. It does not diagnose, treat, prescribe, or replace professional care. The project is a practical starting point for responsible, local-first AI.” |

## Synthetic recording data

Use a new, disposable database and label the recording **FICTIONAL DEMONSTRATION
DATA**. Do not copy or reuse a real user's database or the existing
`hackathon_demo/` working files.

Enter these examples only in the isolated demo app:

- Profile display name: `Demo User`
- Mood check-ins on five different dates in the last 14 days, with scores
  `4`, `6`, `5`, `7`, `6`; vary the fictional stress and sleep values.
- Fictional journal title: `A busy week`
- Fictional journal text: `Fictional demo entry: I had a busy week. A short walk helped me slow down.`
- AI Companion prompt: `I had a busy week and would like to reflect on one small thing I can do tonight.`
- Medication name: `Sample medication (fictional demo only)`. Leave real prescriber
  details blank. For optional dose-history text fields use `Fictional demo value`,
  not a real drug, dose, or schedule. Use an approximate past date only if
  clearly labelled as a synthetic example.
- Add one check-in using a fictional status, and a fictional question:
  `What observations would be useful to discuss at an appointment?`

Do not present the fictional medication or values as a real regimen, treatment,
or medical recommendation. Do not use real symptoms, names, clinics, dates of
birth, contact details, journal entries, or account information.

## Exact local recording setup (Windows PowerShell)

Run from the repository root. This uses a separate database path and binds the
demo server to loopback only:

```powershell
New-Item -ItemType Directory -Force .\demo | Out-Null
$env:MHB_DB_PATH = "$PWD\demo\hsil_demo.sqlite"
$env:MHB_OLLAMA_HOST = "http://localhost:11434"
$env:MHB_OLLAMA_MODEL = "llama3.2:3b"
ollama list
streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

Keep that terminal open. In a second PowerShell window, confirm the Ollama
model is available and open the local app:

```powershell
ollama run llama3.2:3b
Start-Process "http://127.0.0.1:8502"
```

Prepare the isolated demo records through the app UI using the fictional values
above. Verify the AI response works before recording; do not substitute a
scripted response if Ollama is unavailable.

## Recording and review steps

1. Use OBS Studio (Window Capture) to capture only the browser window showing
   `127.0.0.1:8502`; do not capture the desktop, terminals, notifications, or
   other browser tabs. Capture at 1920 × 1080 and 30 fps.
2. Record narration from this script or add synchronized subtitles containing
   the narration verbatim. Keep captions high-contrast, large enough to read,
   and clear of important app controls.
3. Use short cuts between the scenes above. Keep the fictional-data notice
   visible over medication records. Do not alter app output, fabricate replies,
   or imply that a chart establishes causation.
4. Review the entire export at normal playback speed. Confirm that there are no
   real personal details, secrets, private file paths, or unintended windows.
5. Save the reviewed export as `demo/Mental_Health_Buddy_HSIL_Demo.mp4`.
6. Verify playback and metadata before claiming completion:

   ```powershell
   ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 `
     .\demo\Mental_Health_Buddy_HSIL_Demo.mp4
   ffmpeg -v error -i .\demo\Mental_Health_Buddy_HSIL_Demo.mp4 -f null -
   ```

7. Remove the disposable database only after confirming it contains no user
   data and is no longer needed. Database files are ignored by Git; do not
   force-add them.

## Troubleshooting

- **Ollama is unavailable:** start Ollama and confirm `ollama list` includes
  `llama3.2:3b`. Do not record a fake AI response.
- **Port 8502 is in use:** choose another local port and update the browser URL.
- **No insights appear:** add fictional check-ins on multiple dates and select a
  range that includes them.
- **No report is generated:** select a report period and generate the preview
  from the actual application controls.
- **OBS or narration is unavailable:** use synchronized subtitles instead of
  narration. Do not claim the MP4 exists until it has been rendered and checked.
