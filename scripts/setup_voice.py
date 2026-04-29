#!/usr/bin/env python3
# scripts/setup_voice.py
"""
One-time setup: downloads the default Piper TTS voice model.
Run this once before starting ECHO for the first time:

    python scripts/setup_voice.py
"""

import os
import sys
import urllib.request
from pathlib import Path

MODELS_DIR = Path(os.getcwd()) / "models" / "piper"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# Piper voices: https://github.com/rhasspy/piper/releases/tag/v0.0.2
# We use en_US-lessac-medium — good balance of quality vs speed
VOICE = "en_US-lessac-medium"
BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium"

FILES = [
    f"{VOICE}.onnx",
    f"{VOICE}.onnx.json",
]

def download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"  ✅  Already exists: {dest.name}")
        return
    print(f"  ⬇️   Downloading {dest.name}…", end="", flush=True)
    urllib.request.urlretrieve(url, dest)
    print(f" done ({dest.stat().st_size // 1024} KB)")

print(f"\n📦 Setting up Piper TTS voice model: {VOICE}")
print(f"   Target directory: {MODELS_DIR}\n")

for filename in FILES:
    url  = f"{BASE_URL}/{filename}"
    dest = MODELS_DIR / filename
    download(url, dest)

print(f"\n✅  Voice model ready at {MODELS_DIR}")
print("   You can now run:  python main.py\n")