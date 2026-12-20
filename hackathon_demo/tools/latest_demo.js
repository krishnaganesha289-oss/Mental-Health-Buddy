const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const root = 'E:/mental health buddy';
const outputDir = path.join(root, 'hackathon_demo');
const screenshotsDir = path.join(outputDir, 'screenshots');
const rawDir = path.join(outputDir, 'raw');
fs.mkdirSync(screenshotsDir, { recursive: true });
fs.mkdirSync(rawDir, { recursive: true });

const baseUrl = process.env.DEMO_BASE_URL || 'http://127.0.0.1:8599';
const testResults = fs.existsSync(path.join(outputDir, 'test_results.txt'))
  ? fs.readFileSync(path.join(outputDir, 'test_results.txt'), 'utf8').trim()
  : 'Tests not captured.';

async function waitApp(page, ms = 7000) {
  await page.waitForSelector('[data-testid="stMain"]', { timeout: 120000 });
  await page.waitForTimeout(ms);
}

async function addCaption(page, title, detail) {
  await page.evaluate(({ title, detail }) => {
    const old = document.getElementById('mhb-demo-caption');
    if (old) old.remove();
    const caption = document.createElement('div');
    caption.id = 'mhb-demo-caption';
    caption.style.cssText =
      'position:fixed;left:0;right:0;bottom:0;z-index:2147483647;' +
      'box-sizing:border-box;padding:18px 42px 20px;' +
      'background:rgba(14,35,48,.94);color:white;' +
      'font-family:Segoe UI,Arial,sans-serif;' +
      'border-top:3px solid #82d4bd;';
    caption.innerHTML =
      `<div style="font-size:26px;font-weight:700;letter-spacing:.2px">${title}</div>` +
      `<div style="font-size:17px;margin-top:5px;color:#dbe9e5">${detail}</div>`;
    document.body.appendChild(caption);
  }, { title, detail });
}

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(screenshotsDir, name), fullPage: false });
}

async function visit(page, route, captionTitle, captionDetail, screenshotName, wait = 7000) {
  await page.goto(`${baseUrl}/${route}`, { waitUntil: 'domcontentloaded', timeout: 120000 });
  await waitApp(page, wait);
  await addCaption(page, captionTitle, captionDetail);
  await page.waitForTimeout(1200);
  await screenshot(page, screenshotName);
}

(async () => {
  const browser = await chromium.launch({
    headless: true,
    args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'],
  });
  const context = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    permissions: ['microphone'],
    recordVideo: { dir: rawDir, size: { width: 1600, height: 900 } },
  });
  const page = await context.newPage();
  const failures = [];

  try {
    await page.setContent(`
      <!doctype html><html><head><style>
        body{margin:0;background:linear-gradient(135deg,#17364a,#2d6b66);font-family:"Segoe UI",Arial,sans-serif;color:white;
        display:flex;align-items:center;justify-content:center;height:100vh}
        main{text-align:center;max-width:980px;padding:40px}
        .mark{font-size:34px;margin-bottom:28px;letter-spacing:8px;color:#b6eadb}
        h1{font-size:72px;margin:0 0 18px}
        p{font-size:28px;line-height:1.45;margin:0;color:#edf7f4}
        .pill{display:inline-block;margin-top:34px;padding:13px 22px;border:1px solid #9bd9c7;border-radius:999px;font-size:18px}
      </style></head><body><main>
        <div class="mark">LATEST DEMO</div><h1>Mental Health Buddy</h1>
        <p>Local-first wellness companion with new Voice Companion,<br>Walk & Talk, safety, and privacy controls</p>
        <div class="pill">Local AI  -  Ollama  -  SQLite  -  Faster-Whisper  -  Piper</div>
      </main></body></html>
    `);
    await page.waitForTimeout(6500);
    await screenshot(page, '01_title.png');

    await visit(page, '', 'Welcome dashboard', 'Private local-first overview with check-ins, insights, and gentle actions', '02_dashboard.png', 9000);

    await visit(page, 'chat', 'AI Wellness Companion', 'Local text chat with emotion/safety context; replies come from the configured local Ollama model', '03_chat.png', 9000);
    const chatInput = page.locator('[data-testid="stChatInputTextArea"]');
    if (await chatInput.count()) {
      await chatInput.fill('I am feeling anxious about a presentation tomorrow and need a calm plan.');
      await addCaption(page, 'AI Wellness Companion', 'Sending a fictional check-in through the local safety-aware chatbot');
      await chatInput.press('Enter');
      await page.waitForFunction(() => document.querySelectorAll('[data-testid="stChatMessage"]').length >= 2, null, { timeout: 180000 }).catch(() => {});
      await page.waitForTimeout(5000);
      await addCaption(page, 'Local supportive reply', 'Emotion is a text estimate, not diagnosis; crisis handling remains rule-based');
      await screenshot(page, '04_chat_reply.png');
    }

    await visit(page, 'voice_companion', 'Voice Companion (new)', 'Push-to-talk, explicit mic consent, editable transcript, local STT/TTS, no raw-audio storage', '05_voice_companion.png', 9000);
    const voiceBody = await page.locator('[data-testid="stMain"]').innerText();
    if (!/microphone|consent/i.test(voiceBody)) failures.push('Voice Companion consent/privacy copy not visible.');

    await visit(page, 'walk_talk', 'Walk & Talk (new)', 'Focused push-to-talk check-ins. Not hands-free and not emergency monitoring.', '06_walk_talk.png', 9000);
    const walkBody = await page.locator('[data-testid="stMain"]').innerText();
    if (!/not hands-free|not .*emergency|stop walking/i.test(walkBody)) failures.push('Walk & Talk safety copy not visible.');

    await visit(page, 'mood_tracker', 'Daily mood tracking', 'Mood, stress, sleep, emotion tags, and an optional private note', '07_mood_tracker.png', 9000);
    const note = page.getByLabel('Short note (optional)');
    if (await note.count()) {
      await note.fill('Fictional demo: taking a slow walk helped me feel steadier.');
      await addCaption(page, 'Daily mood tracking', 'Saving a fictional check-in to the isolated demo database');
      await page.getByRole('button', { name: /Save check-in/ }).click().catch(() => {});
      await page.waitForTimeout(5000);
      await screenshot(page, '08_mood_saved.png');
    }

    await visit(page, 'insights', 'Mood and analytics', 'Descriptive trends for recorded mood, emotion, stress, sleep, and calendar history', '09_insights.png', 9000);

    await visit(page, 'journal', 'Private journaling', 'Dated entries support search, edit, and delete controls; stored locally in SQLite', '10_journal.png', 9000);

    await visit(page, 'thought_reframer', 'Thought Reframer', 'Guided, editable reflection with optional local Ollama suggestion', '11_thought_reframer.png', 9000);

    await visit(page, 'mindful_play', 'Mindful Play Studio', 'Creative and cognitive activities; no saved activity history', '12_mindful_play.png', 9000);

    await visit(page, 'wellness_report', 'Wellness reports', 'Date-bounded personal summaries with explicit selection and editable preview', '13_report.png', 9000);
    const gen = page.getByRole('button', { name: /Generate report preview/ });
    if (await gen.count()) {
      await gen.click().catch(() => {});
      await page.waitForFunction(() => /Report preview|Download Markdown|No data/i.test(document.body.innerText), null, { timeout: 180000 }).catch(() => {});
      await page.waitForTimeout(4000);
      await screenshot(page, '14_report_preview.png');
    }

    await visit(page, 'settings', 'Settings and privacy controls', 'Voice settings, mic consent, STT/TTS controls, Ollama status, and local data controls', '15_settings.png', 9000);

    const summaryLines = testResults.split(/\r?\n/).filter(Boolean);
    const tail = summaryLines.slice(-12).join('\n');
    await page.setContent(`
      <!doctype html><html><head><style>
        body{margin:0;background:#0f2230;font-family:"Segoe UI",Arial,sans-serif;color:#eef7f4;display:flex;align-items:center;justify-content:center;height:100vh}
        main{width:1300px;padding:40px}
        h1{font-size:54px;margin:0 0 10px;color:#9fe3cf}
        p{font-size:22px;color:#d8e8e3;margin:0 0 24px}
        pre{background:#132d3d;border:1px solid #3f7a73;border-radius:14px;padding:24px;font-size:22px;line-height:1.5;white-space:pre-wrap}
        .ok{color:#9fe3cf;font-weight:700}
      </style></head><body><main>
        <h1>Automated tests</h1>
        <p>Latest local pytest run for Mental Health Buddy (includes voice features and regression suite).</p>
        <pre>${tail.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}</pre>
        <p class="ok">Testing captured from the real repository test run.</p>
      </main></body></html>
    `);
    await page.waitForTimeout(7000);
    await screenshot(page, '16_tests.png');

    await page.setContent(`
      <!doctype html><html><head><style>
        body{margin:0;background:linear-gradient(135deg,#17364a,#2d6b66);font-family:"Segoe UI",Arial,sans-serif;color:white;
        display:flex;align-items:center;justify-content:center;height:100vh}
        main{text-align:center;max-width:980px;padding:40px}
        h1{font-size:62px;margin:0 0 24px}
        p{font-size:28px;line-height:1.5;margin:0;color:#edf7f4}
        .line{width:180px;height:4px;background:#82d4bd;margin:28px auto}
        .small{font-size:20px;color:#bce8dc}
      </style></head><body><main>
        <h1>Reflection, not diagnosis</h1><div class="line"></div>
        <p>Local-first mental wellness support with Voice Companion and Walk & Talk.<br>No cloud APIs. No raw audio storage. Not emergency monitoring.</p>
        <p class="small">Mental Health Buddy - fictional demonstration data</p>
      </main></body></html>
    `);
    await page.waitForTimeout(6500);
    await screenshot(page, '17_closing.png');
  } catch (error) {
    failures.push(error.stack || String(error));
  }

  await context.close();
  await browser.close();

  const videos = fs.readdirSync(rawDir)
    .filter((name) => name.endsWith('.webm'))
    .map((name) => ({ name, path: path.join(rawDir, name), mtime: fs.statSync(path.join(rawDir, name)).mtimeMs }))
    .sort((a, b) => b.mtime - a.mtime);

  fs.writeFileSync(path.join(outputDir, 'demo_automation_report.json'), JSON.stringify({ failures, videoPath: videos[0]?.path || null, testResultsTail: testResults.split(/\r?\n/).slice(-6) }, null, 2));
  console.log(JSON.stringify({ videoPath: videos[0]?.path || null, failures }, null, 2));
  if (failures.length) process.exitCode = 1;
})();
