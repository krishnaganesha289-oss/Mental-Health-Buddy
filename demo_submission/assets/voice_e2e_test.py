import json, os, sys, time, wave
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('MHB_DB_PATH', str(ROOT / 'demo_submission/assets/demo_run.db'))

from config.settings import Settings
from core.chatbot import Chatbot
from core.ollama_client import OllamaClient
from modules.speech_to_text import transcribe_audio, faster_whisper_available, model_is_cached
from modules.text_to_speech import synthesize_speech, piper_available, piper_voice_ready

out = ROOT / 'demo_submission' / 'assets'
report = {}

# 1. Whisper STT - use the test mic input wav
audio_path = out / 'test_mic_input.wav'
audio_bytes = audio_path.read_bytes()
report['input_audio'] = str(audio_path)
report['input_audio_bytes'] = len(audio_bytes)
report['faster_whisper_available'] = faster_whisper_available()
report['whisper_model_cached'] = model_is_cached('base.en')

t0 = time.time()
stt = transcribe_audio(audio_bytes, model_name='base.en', suffix='.wav')
stt_time = round(time.time()-t0, 2)
report['whisper'] = {
    'text': stt.text,
    'language': stt.language,
    'duration': stt.duration,
    'engine': stt.engine,
    'model': stt.model,
    'confidence': stt.confidence,
    'avg_logprob': stt.avg_logprob,
    'no_speech_prob': stt.no_speech_prob,
    'segment_count': stt.segment_count,
    'transcribe_seconds': stt_time,
}
print('WHISPER:', stt.text)
print('confidence:', stt.confidence, 'time:', stt_time)

# 2. Ollama LLM
settings = Settings.from_env()
client = OllamaClient(settings)
report['ollama_host'] = settings.ollama_host
report['ollama_model'] = settings.ollama_model
report['ollama_available'] = client.is_available()
report['ollama_models'] = client.list_model_names()

bot = Chatbot(client, settings)
t0 = time.time()
resp = bot.respond(stt.text)
llm_time = round(time.time()-t0, 2)
report['ollama'] = {
    'reply': resp.text,
    'crisis': resp.crisis,
    'support_message': resp.support_message,
    'safety_level': (resp.safety.level if resp.safety else None),
    'response_seconds': llm_time,
}
print('OLLAMA reply:', resp.text[:200])
print('llm time:', llm_time)

# 3. Piper TTS
report['piper_available'] = piper_available()
report['piper_voice_ready'] = piper_voice_ready('en_US-lessac-medium')
t0 = time.time()
tts = synthesize_speech(resp.text, engine='piper', voice_id='piper:en_US-lessac-medium')
tts_time = round(time.time()-t0, 2)
tts_path = out / 'voice_e2e_response.wav'
tts_path.write_bytes(tts.audio_bytes)
report['piper'] = {
    'engine': tts.engine,
    'mime_type': tts.mime_type,
    'output_bytes': len(tts.audio_bytes),
    'output_path': str(tts_path),
    'synth_seconds': tts_time,
}
print('PIPER bytes:', len(tts.audio_bytes), 'time:', tts_time)

# get wav duration
with wave.open(str(tts_path), 'rb') as wf:
    frames = wf.getnframes()
    rate = wf.getframerate()
    report['piper']['duration_seconds'] = round(frames/rate, 2)

report['total_pipeline_seconds'] = round(stt_time + llm_time + tts_time, 2)
report['success'] = True

(out / 'voice_e2e_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('TOTAL:', report['total_pipeline_seconds'])
print('OK')

