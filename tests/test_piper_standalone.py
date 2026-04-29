import wave
from piper.voice import PiperVoice

model_path = "models/piper/en_US-lessac-medium.onnx"
print("Loading model...")
voice = PiperVoice.load(model_path)
print(f"Sample rate: {voice.config.sample_rate}")

print("Synthesizing...")
with wave.open("test_standalone.wav", "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(voice.config.sample_rate)
    voice.synthesize("Hello world", wf)

import os
size = os.path.getsize("test_standalone.wav")
print(f"File size: {size} bytes")
if size <= 44:
    print("FAIL: No audio data.")
else:
    print("SUCCESS: Audio generated.")