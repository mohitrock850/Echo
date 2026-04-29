# src/voice/states.py
"""
ECHO State Machine — Phase 2

Defines the 4 operating states Echo cycles through:

  SLEEPING  ──(wake word)──► LISTENING
  LISTENING ──(speech)────► THINKING
  THINKING  ──(response)──► SPEAKING
  SPEAKING  ──(done/barge)► SLEEPING
"""

import threading
from enum import Enum, auto
from src.utils.logger import logger


class EchoState(Enum):
    SLEEPING  = auto()   # idle, waiting for wake word
    LISTENING = auto()   # wake word heard, recording user speech
    THINKING  = auto()   # STT done, LangGraph processing
    SPEAKING  = auto()   # TTS playing response


class StateMachine:
    """
    Thread-safe state manager for ECHO.
    Any component can read the current state or request a transition.
    """

    def __init__(self, initial: EchoState = EchoState.SLEEPING):
        self._state = initial
        self._lock  = threading.Lock()
        self._callbacks: dict[EchoState, list] = {s: [] for s in EchoState}

    @property
    def state(self) -> EchoState:
        with self._lock:
            return self._state

    def transition(self, new_state: EchoState) -> None:
        with self._lock:
            old = self._state
            self._state = new_state
        logger.debug(f"[State] {old.name} → {new_state.name}")
        for cb in self._callbacks.get(new_state, []):
            try:
                cb(old, new_state)
            except Exception as e:
                logger.error(f"[State] Callback error: {e}")

    def on_enter(self, state: EchoState, callback) -> None:
        """Register a callback to fire whenever Echo enters `state`."""
        self._callbacks[state].append(callback)

    def is_sleeping(self)  -> bool: return self.state == EchoState.SLEEPING
    def is_listening(self) -> bool: return self.state == EchoState.LISTENING
    def is_thinking(self)  -> bool: return self.state == EchoState.THINKING
    def is_speaking(self)  -> bool: return self.state == EchoState.SPEAKING


# Global singleton — import this everywhere
echo_state = StateMachine(EchoState.SLEEPING)