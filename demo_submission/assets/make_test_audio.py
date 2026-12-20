import os
import pyttsx3

text = "Hello, I am feeling a little stressed today and I would like some calm breathing advice."
engine = pyttsx3.init()
engine.setProperty("rate", 160)
out = os.path.join(os.path.dirname(__file__), "test_mic_input.wav")
engine.save_to_file(text, out)
engine.runAndWait()
print(os.path.exists(out), os.path.getsize(out) if os.path.exists(out) else 0)
