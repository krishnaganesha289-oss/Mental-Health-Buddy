import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8502"
AUDIO = str((Path(__file__).resolve().parent / "test_mic_input.wav").resolve())

async def pause(page, ms=2000):
    await page.wait_for_timeout(ms)

async def goto(page, label):
    try:
        await page.get_by_role("link", name=label).first.click(timeout=10000)
    except Exception:
        # try partial
        await page.get_by_role("link", name=label).first.click(timeout=10000)
    await pause(page, 2500)

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=False,
            args=[
                "--start-maximized",
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={AUDIO}",
                "--autoplay-policy=no-user-gesture-required",
                "--disable-notifications",
            ],
        )
        context = await browser.new_context(no_viewport=True, permissions=["microphone"])
        page = await context.new_page()
        page.set_default_timeout(30000)

        await page.goto(BASE, wait_until="domcontentloaded", timeout=60000)
        await pause(page, 4000)

        # Dashboard
        await pause(page, 2500)
        await page.mouse.wheel(0, 500); await pause(page, 1500)
        await page.mouse.wheel(0, -500); await pause(page, 1000)

        # AI Companion
        await goto(page, "AI Companion")
        await pause(page, 1500)
        try:
            ta = page.get_by_role("textbox").last
            await ta.click()
            await ta.fill("I've been feeling stressed about work lately, but a short walk helped. Can you suggest a small calming evening routine?")
            await pause(page, 1500)
            await page.keyboard.press("Control+Enter")
            await pause(page, 18000)
        except Exception as e:
            print('chat err', e)

        # Mood tracker
        await goto(page, "Mood tracker")
        await pause(page, 2000)
        await page.mouse.wheel(0, 500); await pause(page, 1500)

        # Insights
        await goto(page, "Insights")
        await pause(page, 2500)
        await page.mouse.wheel(0, 700); await pause(page, 2000)
        await page.mouse.wheel(0, 700); await pause(page, 1500)

        # Journal
        await goto(page, "Journal")
        await pause(page, 2500)

        # Thought Reframer
        await goto(page, "Thought Reframer")
        await pause(page, 2000)
        await page.mouse.wheel(0, 600); await pause(page, 1500)

        # Voice Companion
        await goto(page, "Voice Companion")
        await pause(page, 3000)
        await page.mouse.wheel(0, 400); await pause(page, 1500)

        # Wellness toolkit
        await goto(page, "Wellness toolkit")
        await pause(page, 2500)
        await page.mouse.wheel(0, 500); await pause(page, 1500)

        # Wellness Report
        await goto(page, "My Wellness Report")
        await pause(page, 2000)
        try:
            btn = page.get_by_role('button', name='Generate report')
            if await btn.count()>0:
                await btn.first.click()
                await pause(page, 5000)
                await page.mouse.wheel(0, 800); await pause(page, 2000)
        except Exception as e:
            print('report err', e)

        # Medication & Wellness
        await goto(page, "Medication & Wellness")
        await pause(page, 2500)
        await page.mouse.wheel(0, 700); await pause(page, 1500)

        # Mindful Play Studio
        await goto(page, "Mindful Play Studio")
        await pause(page, 2500)
        await page.mouse.wheel(0, 500); await pause(page, 1500)

        # Settings
        await goto(page, "Settings")
        await pause(page, 2000)

        # Dashboard end
        await goto(page, "Dashboard")
        await pause(page, 3000)

        await context.close()
        await browser.close()

if __name__ == '__main__':
    asyncio.run(main())
