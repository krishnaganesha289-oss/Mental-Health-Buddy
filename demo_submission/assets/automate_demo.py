import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8502"
OUT = Path(__file__).resolve().parents[1] / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
AUDIO = str((Path(__file__).resolve().parent / "test_mic_input.wav").resolve())

async def snap(page, name, full=True):
    path = OUT / f"{name}.png"
    await page.screenshot(path=str(path), full_page=full)
    print("shot:", path.name)
    return path

async def goto_page(page, label, timeout=30000):
    link = page.get_by_role("link", name=label)
    await link.first.click(timeout=timeout)
    await page.wait_for_timeout(1500)

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=False,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={AUDIO}",
                "--autoplay-policy=no-user-gesture-required",
                "--disable-notifications",
                "--window-size=1920,1080",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            permissions=["microphone"],
            ignore_https_errors=True,
        )
        page = await context.new_page()
        page.set_default_timeout(30000)

        await page.goto(BASE, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        await snap(page, "01_dashboard")

        # AI Companion
        await goto_page(page, "AI Companion")
        await page.wait_for_timeout(1500)
        await snap(page, "02_ai_companion")
        try:
            ta = page.get_by_role("textbox").last
            await ta.click()
            await ta.fill("I've been feeling stressed about work lately, but I took a short walk and it helped a bit. Can you suggest a small calming routine for this evening?")
            await page.keyboard.press("Control+Enter")
            await page.wait_for_timeout(20000)
            await snap(page, "03_ai_companion_reply")
        except Exception as e:
            print("chat error:", e)
            await snap(page, "03_ai_companion_error")

        # Mood tracker
        await goto_page(page, "Mood tracker")
        await page.wait_for_timeout(1500)
        await snap(page, "04_mood_tracker")
        await page.mouse.wheel(0, 500)
        await page.wait_for_timeout(500)
        await snap(page, "05_mood_tracker_form")

        # Insights
        await goto_page(page, "Insights")
        await page.wait_for_timeout(2500)
        await snap(page, "06_insights")
        await page.mouse.wheel(0, 900)
        await page.wait_for_timeout(1000)
        await snap(page, "07_insights_charts")

        # Journal
        await goto_page(page, "Journal")
        await page.wait_for_timeout(1500)
        await snap(page, "08_journal")

        # Thought Reframer
        await goto_page(page, "Thought Reframer")
        await page.wait_for_timeout(1500)
        await snap(page, "09_thought_reframer")
        await page.mouse.wheel(0, 700)
        await page.wait_for_timeout(500)
        await snap(page, "10_thought_reframer_detail")

        # Voice Companion
        await goto_page(page, "Voice Companion")
        await page.wait_for_timeout(2000)
        await snap(page, "11_voice_companion")

        # Wellness toolkit
        await goto_page(page, "Wellness toolkit")
        await page.wait_for_timeout(1500)
        await snap(page, "12_wellness_toolkit")

        # Wellness Report
        await goto_page(page, "My Wellness Report")
        await page.wait_for_timeout(1500)
        await snap(page, "13_wellness_report")

        # Medication & Wellness
        await goto_page(page, "Medication & Wellness")
        await page.wait_for_timeout(1500)
        await snap(page, "14_medication_wellness")
        await page.mouse.wheel(0, 700)
        await page.wait_for_timeout(500)
        await snap(page, "15_medication_wellness_detail")

        # Mindful Play Studio
        await goto_page(page, "Mindful Play Studio")
        await page.wait_for_timeout(1500)
        await snap(page, "16_mindful_play")

        # Settings
        await goto_page(page, "Settings")
        await page.wait_for_timeout(1500)
        await snap(page, "17_settings")

        # Memories
        await goto_page(page, "Memories")
        await page.wait_for_timeout(1500)
        await snap(page, "18_memories")

        # Walk & Talk
        await goto_page(page, "Walk & Talk")
        await page.wait_for_timeout(1500)
        await snap(page, "19_walk_talk")

        # Profile
        await goto_page(page, "Profile")
        await page.wait_for_timeout(1500)
        await snap(page, "20_profile")

        # back to dashboard
        await goto_page(page, "Dashboard")
        await page.wait_for_timeout(1500)
        await snap(page, "21_dashboard_end")

        await context.close()
        await browser.close()
        print("DONE")

if __name__ == "__main__":
    asyncio.run(main())
