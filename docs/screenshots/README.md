# Screenshot Checklist

The repository does not yet include approved screenshots for the public README. Existing captures under `hackathon_demo/screenshots/` are demo-working files and have not been reviewed as clean, representative portfolio images. Do not copy them into public documentation without checking their content and context.

Capture genuine screens from the running application; do not mock, composite, or generate application UI. Before saving any image, verify it contains no real names, personal notes, account identifiers, private file paths, or other sensitive information. Use only clearly fictional data in a separate disposable database and remove that database after capture.

## Recommended captures

- [ ] **Main dashboard** — meaningful check-in summary and navigation, without personal data.
- [ ] **AI Wellness Companion** — an ordinary example conversation using the configured local Ollama model; remove any identifying text.
- [ ] **Mood tracking** — a completed fictional check-in showing the available mood, stress, sleep, and emotion fields.
- [ ] **Analytics dashboard** — charts with enough fictional entries to show trends, with no causal or clinical claims.
- [ ] **Journaling** — journal page or a fictional entry; ensure no private text is visible.
- [ ] **Voice Companion (optional)** — consent and push-to-talk flow or a reviewed transcript; do not capture real audio or identifying transcript content.
- [ ] **Wellness Report** — a fictional report preview demonstrating the user-selected content and export controls.

## Capture and review

1. Start the app using the instructions in the root [README](../../README.md).
2. Configure a separate throwaway database path with `MHB_DB_PATH`; never use a real user's database.
3. Populate it only with fictional examples through the actual application.
4. Capture the requested screen from the running app. Keep captures readable and consistent in size.
5. Review the image at full resolution and redact or recapture anything sensitive; avoid publishing screenshots that need obfuscation to hide real data.
6. Save approved images in this directory with descriptive names, then add them to the README using relative links.
7. Recheck every image and link before publishing. Do not include local databases, model files, audio recordings, or raw demo data.

No screenshots were created or copied as part of this documentation update.
