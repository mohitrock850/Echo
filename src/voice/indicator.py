# src/voice/indicator.py
"""
ECHO Visual Indicator — Phase 2

Prints a live, animated status bar to the terminal so you always know
what Echo is doing at a glance.

  😴  SLEEPING   ··· waiting for "Hey Echo"
  👂  LISTENING  ▮▮▮ recording your voice
  🧠  THINKING   ◌◌◌ processing
  🔊  SPEAKING   ♪♪♪ playing response
"""

import sys
import time
import threading
from src.voice.states import EchoState, echo_state

# ── ANSI colour codes ──────────────────────────────────────────────────────────
_C = {
    "reset":  "\033[0m",
    "bold":   "\033[1m",
    "grey":   "\033[90m",
    "cyan":   "\033[96m",
    "green":  "\033[92m",
    "yellow": "\033[93m",
    "blue":   "\033[94m",
    "purple": "\033[95m",
}

_STATE_CONFIG = {
    EchoState.SLEEPING:  ("😴", _C["grey"],   "SLEEPING",  ["·", "·", "·", " "]),
    EchoState.LISTENING: ("👂", _C["green"],  "LISTENING", ["▮", "▯", "▮", "▯"]),
    EchoState.THINKING:  ("🧠", _C["yellow"], "THINKING",  ["◐", "◓", "◑", "◒"]),
    EchoState.SPEAKING:  ("🔊", _C["cyan"],   "SPEAKING",  ["♩", "♪", "♫", "♬"]),
}


class Indicator:
    """
    Runs a background thread that refreshes the status line every 250ms.
    The animation frames cycle through a 4-frame sequence per state.
    """

    def __init__(self):
        self._running = False
        self._thread: threading.Thread | None = None
        self._frame = 0

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        # Clear the status line on exit
        sys.stdout.write("\r" + " " * 60 + "\r")
        sys.stdout.flush()

    def _loop(self) -> None:
        while self._running:
            state = echo_state.state
            icon, colour, label, frames = _STATE_CONFIG[state]
            anim = frames[self._frame % len(frames)]
            self._frame += 1

            line = (
                f"\r{colour}{_C['bold']} {icon}  "
                f"{label:<10}{_C['reset']}"
                f"{colour} {anim} {anim} {anim}{_C['reset']}   "
            )
            sys.stdout.write(line)
            sys.stdout.flush()
            time.sleep(0.25)

    def print_above(self, text: str) -> None:
        """Print a message above the status bar without breaking animation."""
        sys.stdout.write(f"\r{' ' * 60}\r{text}\n")
        sys.stdout.flush()


# Global singleton
indicator = Indicator()