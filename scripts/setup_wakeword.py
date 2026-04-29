#!/usr/bin/env python3
# scripts/setup_wakeword.py
"""
Phase 2 Wake Word Setup Guide
──────────────────────────────
Run this once to configure wake word detection for ECHO.

    python scripts/setup_wakeword.py
"""

import os
import sys
from pathlib import Path

CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

print(f"""
{CYAN}{BOLD}╔══════════════════════════════════════════════╗
║     ECHO Phase 2 — Wake Word Setup          ║
╚══════════════════════════════════════════════╝{RESET}

There are {BOLD}2 options{RESET} for wake word detection:

{YELLOW}{BOLD}OPTION A — Porcupine (Recommended){RESET}
  • Offline, ~1% CPU, very accurate
  • Built-in wake word: {BOLD}"Jarvis"{RESET}   ← just say "Jarvis" to wake Echo
  • Or get a FREE custom "Hey Echo" model (5 min setup)

  Steps:
  1. Go to {CYAN}https://console.picovoice.ai/{RESET} → sign up (free)
  2. Copy your {BOLD}Access Key{RESET} from the dashboard
  3. Add to your .env file:
     {GREEN}PICOVOICE_ACCESS_KEY=your_access_key_here{RESET}
  4. Install: {BOLD}pip install pvporcupine{RESET}

  {YELLOW}For custom "Hey Echo" model:{RESET}
  5. Go to console.picovoice.ai → Wake Word → Create
  6. Type "Hey Echo" as the phrase, train it (takes 60 seconds)
  7. Download the .ppn file → save to models/piper/Hey-Echo_en_windows.ppn
  8. Add to .env: {GREEN}WAKE_WORD_MODEL=models/piper/Hey-Echo_en_windows.ppn{RESET}

{YELLOW}{BOLD}OPTION B — Whisper Fallback (Zero Setup){RESET}
  • No API key needed
  • Uses faster-whisper (already installed)
  • Higher CPU usage, slightly slower reaction
  • Say "Echo" or "Hey Echo" to wake

  To force Whisper mode, add to .env:
  {GREEN}WAKE_WORD_ENGINE=whisper{RESET}

""")

# Check current .env state
env_path = Path(os.getcwd()) / ".env"
if env_path.exists():
    content = env_path.read_text()
    has_key    = "PICOVOICE_ACCESS_KEY=" in content and \
                 content.split("PICOVOICE_ACCESS_KEY=")[-1].split("\n")[0].strip() not in ("", '""', "''")
    has_model  = "WAKE_WORD_MODEL=" in content
    has_engine = "WAKE_WORD_ENGINE=" in content

    print(f"{BOLD}Current .env status:{RESET}")
    print(f"  PICOVOICE_ACCESS_KEY : {'✅ set' if has_key    else '❌ not set'}")
    print(f"  WAKE_WORD_MODEL      : {'✅ set' if has_model  else '⚪ not set (optional)'}")
    print(f"  WAKE_WORD_ENGINE     : {'✅ set' if has_engine else '⚪ not set (auto)'}")

    if has_key:
        print(f"\n{GREEN}✅ Porcupine mode ready. Say 'Jarvis' to wake Echo.{RESET}")
        if has_model:
            model_path = content.split("WAKE_WORD_MODEL=")[-1].split("\n")[0].strip()
            if Path(model_path).exists():
                print(f"{GREEN}✅ Custom wake word model found: {model_path}{RESET}")
            else:
                print(f"{YELLOW}⚠️  Custom model path set but file not found: {model_path}{RESET}")
    else:
        print(f"\n{YELLOW}⚠️  No Picovoice key — Whisper fallback will be used.{RESET}")
        print(f"   Say 'Echo' or 'Hey Echo' to wake.")
else:
    print(f"{YELLOW}⚠️  No .env file found at {env_path}{RESET}")

print(f"""
{BOLD}Install dependencies:{RESET}
  pip install pvporcupine        ← for Porcupine (Option A)
  pip install sounddevice numpy  ← already installed

{BOLD}Then run Echo:{RESET}
  python main.py
""")