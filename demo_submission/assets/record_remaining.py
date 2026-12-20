import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
BASE = "http://127.0.0.1:8502"
AUDIO = str((Path(__file__).resolve().parent / "test_mic_input.wav").resolve())

async def pause(page, ms=2000):
    await page.wait_for_timeout(ms)

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=False,
            args=["--start-maximized","--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream",f"--use-file-for-fake-audio-capture={AUDIO}","--autoplay-policy=no-user-gesture-required","--disable-notifications"],
        )
        context = await browser.new_context(no_viewport=True, permissions=["microphone"])
        page = await context.new_page()
        for slug, wait in [("wellness_report", 2500), ("medication_wellness", 2500), ("mindful_play", 2500), ("settings", 2000), ("memories", 2000), ("walk_talk", 2000), ("profile", 2000), ("home", 2500)]:
            await page.goto(f'{BASE}/{slug}', wait_until='domcontentloaded', timeout=60000)
            await pause(page, wait)
            if slug == "wellness_report":
                try:
                    btn = page.get_by_role('button', name='Generate report')
                    if await btn.count()>0:
                        await btn.first.click(); await pause(page, 5000)
                        await page.mouse.wheel(0, 900); await pause(page, 2000)
                except Exception as e:
                    print(e)
            if slug == "medication_wellness":
                await page.mouse.wheel(0, 700); await pause(page, 1500)
            if slug == "mindful_play":
                await page.mouse.wheel(0, 500); await pause(page, 1500)
            if slug == "home":
                await pause(page, 2000)
        await context.close(); await browser.close()
asyncio.run(main())
