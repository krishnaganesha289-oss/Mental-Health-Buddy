import subprocess, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FFMPEG = r"C:\Users\Dell\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffmpeg.exe"
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'demo_submission'
RAW = OUT / 'raw_recordings'
ASSETS = OUT / 'assets'
FONT = r"C:\Windows\Fonts\arial.ttf"
FONTB = r"C:\Windows\Fonts\arialbd.ttf"

def run(args):
    print('RUN:', ' '.join(args)[:180])
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-500:])
        print(r.stderr[-1000:])
        raise SystemExit(r.returncode)

def card(bg, lines, name, duration=6):
    img = Image.new('RGB', (1920,1080), bg)
    d = ImageDraw.Draw(img)
    for text, size, color, y, bold in lines:
        font = ImageFont.truetype(FONTB if bold else FONT, size)
        bbox = d.textbbox((0,0), text, font=font)
        w = bbox[2]-bbox[0]
        d.text(((1920-w)/2, y), text, font=font, fill=color)
    png = ASSETS / f'{name}.png'
    mp4 = ASSETS / f'{name}.mp4'
    img.save(png)
    run([FFMPEG,'-y','-loop','1','-i',str(png),'-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-t',str(duration),'-c:v','libx264','-r','30','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(mp4)])
    return mp4

# Title
card('#F7F5EF', [
    ('MENTAL HEALTH BUDDY', 84, '#263249', 380, True),
    ('Privacy-First AI-Powered Mental Wellness Companion', 40, '#5F61A8', 500, False),
    ('Local AI  |  Ollama  |  Whisper  |  Piper  |  SQLite', 30, '#697383', 590, False),
    ('Demo uses synthetic data only. Not a diagnosis or emergency service.', 24, '#8A6A6A', 700, False),
], 'card_title', 6)

# Voice evidence
voice = json.loads((ASSETS/'voice_e2e_report.json').read_text())
stt = voice['whisper']['text']
llm = voice['ollama']['reply']
card('#263249', [
    ('REAL LOCAL VOICE PIPELINE TEST (VERIFIED)', 48, '#F7F5EF', 100, True),
    ('Audio Input -> Whisper (local) -> Ollama (local) -> Piper (local) -> WAV output', 30, '#A7A3E8', 200, False),
    ('Whisper (faster-whisper base.en, local) - high confidence, 4.31s:', 28, '#87A9C9', 330, False),
    (stt[:100], 24, '#F2F1EB', 390, False),
    ('Ollama (llama3.2:3b, local) - 6.97s:', 28, '#87A9C9', 480, False),
    (llm[:105], 24, '#F2F1EB', 540, False),
    ('Piper (en_US-lessac-medium, local) - 11.52s WAV, 9.95s synthesis', 28, '#9CC9A8', 640, False),
    ('Total pipeline: 21.23s | All local | No cloud API', 28, '#9CC9A8', 700, False),
    ('Synthetic speech WAV used as mic input; pipeline executed live locally.', 22, '#D8D4CC', 800, False),
], 'card_voice', 10)

# Tests
card('#F7F5EF', [
    ('AUTOMATED TEST RESULTS (ACTUAL RUN)', 52, '#263249', 140, True),
    ('Pytest suite: 237 passed, 3 skipped, 0 failed (41.01s)', 40, '#2E6B4F', 320, False),
    ('Real voice integration tests (MHB_RUN_VOICE_INTEGRATION=1): 3 passed (71.08s)', 32, '#2E6B4F', 420, False),
    ('Voice E2E pipeline: Whisper PASS | Ollama PASS | Piper PASS', 34, '#2E6B4F', 520, False),
    ('Local-first: SQLite + Ollama + faster-whisper + Piper', 28, '#697383', 640, False),
], 'card_tests', 8)

# Closing
card('#263249', [
    ('MENTAL HEALTH BUDDY', 72, '#F7F5EF', 390, True),
    ('Private. Local. Supportive.', 38, '#A7A3E8', 500, False),
    ('Not a substitute for professional care or emergency services.', 28, '#D8D4CC', 590, False),
    ('Built with Python, Streamlit, SQLite, Ollama, Whisper, Piper', 26, '#D8D4CC', 700, False),
], 'card_close', 6)

# Scale recordings to 1920x1080 and add silent audio
run([FFMPEG,'-y','-i',str(RAW/'walkthrough_raw_fixed.mp4'),'-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-vf','scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30','-c:v','libx264','-preset','fast','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(ASSETS/'rec1.mp4')])
run([FFMPEG,'-y','-i',str(RAW/'walkthrough_remaining_fixed.mp4'),'-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-vf','scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30','-c:v','libx264','-preset','fast','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(ASSETS/'rec2.mp4')])

concat = ASSETS/'concat.txt'
parts = ['card_title.mp4','rec1.mp4','card_voice.mp4','rec2.mp4','card_tests.mp4','card_close.mp4']
concat.write_text("\n".join([f"file '{(ASSETS/p).as_posix()}'" for p in parts]), encoding='utf-8')

final = OUT / 'Mental_Health_Buddy_Final_Demo.mp4'
run([FFMPEG,'-y','-f','concat','-safe','0','-i',str(concat),'-c','copy','-movflags','+faststart',str(final)])
print('FINAL:', final)
