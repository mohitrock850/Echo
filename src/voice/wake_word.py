# src/voice/wake_word.py  [FIXED — "Echo" wake word, no Jarvis]
"""
ECHO Wake Word Detection

LOGIC:
  - Custom .ppn model set  → Porcupine with your "Hey Echo" model  (best)
  - No custom model        → Whisper fallback, say "Echo" or "Hey Echo"  (zero setup)
  - WAKE_WORD_ENGINE=whisper → force Whisper regardless

.env options:
    PICOVOICE_ACCESS_KEY=...          ← free at console.picovoice.ai
    WAKE_WORD_MODEL=models/Hey-Echo_en_windows.ppn  ← custom model
    WAKE_WORD_ENGINE=whisper          ← force whisper mode
"""

import os
import queue
import threading
import numpy as np
import sounddevice as sd
from src.utils.logger import logger

WHISPER_TRIGGER_WORDS = {
    "echo", "hey echo", "hey, echo", "yo echo",
    "ok echo", "okay echo", "wake up",
}

SAMPLE_RATE   = 16000
PORCUPINE_KEY = os.getenv("PICOVOICE_ACCESS_KEY", "").strip()
WAKE_ENGINE   = os.getenv("WAKE_WORD_ENGINE", "auto").lower()
CUSTOM_MODEL  = os.getenv("WAKE_WORD_MODEL", "").strip()


def _make_porcupine():
    """Only create Porcupine if a custom .ppn model file is provided."""
    if not CUSTOM_MODEL:
        # No custom model → can't do "Echo" with Porcupine → use Whisper
        return None
    if not os.path.exists(CUSTOM_MODEL):
        logger.warning(f"[WakeWord] Custom model not found: {CUSTOM_MODEL} — using Whisper.")
        return None
    if not PORCUPINE_KEY:
        logger.warning("[WakeWord] WAKE_WORD_MODEL set but no PICOVOICE_ACCESS_KEY — using Whisper.")
        return None
    try:
        import pvporcupine
        porcupine = pvporcupine.create(
            access_key=PORCUPINE_KEY,
            keyword_paths=[CUSTOM_MODEL],
        )
        logger.info(f'[WakeWord] Porcupine ready with custom model — say "Hey Echo".')
        return porcupine
    except ImportError:
        logger.warning("[WakeWord] pvporcupine not installed — using Whisper.")
        return None
    except Exception as e:
        logger.error(f"[WakeWord] Porcupine error: {e} — using Whisper.")
        return None


def _listen_porcupine(porcupine, stop_event: threading.Event) -> bool:
    frame_length = porcupine.frame_length
    audio_q: queue.Queue = queue.Queue()

    def callback(indata, frames, time_info, status):
        audio_q.put(indata.copy())

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        dtype="int16", blocksize=frame_length,
                        callback=callback):
        buf = np.array([], dtype=np.int16)
        while not stop_event.is_set():
            try:
                chunk = audio_q.get(timeout=0.1)
            except queue.Empty:
                continue
            buf = np.append(buf, chunk.flatten())
            while len(buf) >= frame_length:
                frame = buf[:frame_length]
                buf   = buf[frame_length:]
                if porcupine.process(frame) >= 0:
                    logger.info('[WakeWord] "Hey Echo" detected! (Porcupine)')
                    return True
    return False


def _listen_whisper(stop_event: threading.Event) -> bool:
    """Continuously transcribe 2-sec audio chunks; fire on trigger words."""
    from faster_whisper import WhisperModel
    logger.info('[WakeWord] Whisper mode — say "Echo" or "Hey Echo" to wake.')
    model      = WhisperModel("tiny.en", device="cpu", compute_type="int8")
    chunk_size = int(SAMPLE_RATE * 2.0)
    audio_q: queue.Queue = queue.Queue()

    def callback(indata, frames, time_info, status):
        audio_q.put(indata.copy())

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        dtype="float32", blocksize=chunk_size,
                        callback=callback):
        while not stop_event.is_set():
            try:
                chunk = audio_q.get(timeout=0.5)
            except queue.Empty:
                continue
            audio = chunk.flatten()
            # Skip silent chunks to save CPU
            if float(np.sqrt(np.mean(audio ** 2))) < 0.008:
                continue
            try:
                segs, _ = model.transcribe(audio, beam_size=1,
                                           language="en", vad_filter=True)
                text = " ".join(s.text.strip().lower() for s in segs)
                if not text:
                    continue
                logger.debug(f"[WakeWord] Heard: '{text}'")
                if any(t in text for t in WHISPER_TRIGGER_WORDS):
                    logger.info(f'[WakeWord] "Echo" detected! (Whisper)')
                    return True
            except Exception as e:
                logger.debug(f"[WakeWord] Chunk error: {e}")
    return False


class WakeWordDetector:
    def __init__(self):
        self._porcupine   = None
        self._stop_event  = threading.Event()
        self._engine      = "whisper"
        self._initialized = False

    def _ensure_init(self):
        if self._initialized:
            return
        self._initialized = True

        if WAKE_ENGINE == "whisper":
            self._engine = "whisper"
            logger.info("[WakeWord] Engine forced: WHISPER — say 'Echo' to wake.")
            return

        # Auto: use Porcupine only if custom model exists, else Whisper
        self._porcupine = _make_porcupine()
        if self._porcupine:
            self._engine = "porcupine"
        else:
            self._engine = "whisper"
            logger.info('[WakeWord] Using Whisper fallback — say "Echo" or "Hey Echo".')

    def wait_for_wake_word(self) -> bool:
        self._ensure_init()
        self._stop_event.clear()
        if self._engine == "porcupine":
            return _listen_porcupine(self._porcupine, self._stop_event)
        return _listen_whisper(self._stop_event)

    def stop(self):
        self._stop_event.set()

    def delete(self):
        if self._porcupine:
            try:
                self._porcupine.delete()
            except Exception:
                pass


# Global singleton — zero cost at import time
wake_detector = WakeWordDetector()