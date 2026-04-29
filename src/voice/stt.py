# src/voice/stt.py
"""
Speech-to-Text module for ECHO.
Uses faster-whisper for local, offline, high-accuracy transcription.
Supports both microphone input and raw audio bytes.
"""

import io
import queue
import threading
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from src.utils.logger import logger

# ── Configuration ──────────────────────────────────────────────────────────────
SAMPLE_RATE      = 16000   # Whisper expects 16 kHz
CHANNELS         = 1
DTYPE            = "float32"
SILENCE_THRESH   = 0.01    # RMS below this = silence
SILENCE_DURATION = 1.2     # seconds of silence before we stop recording
PRE_ROLL_CHUNKS  = 4       # keep a small audio buffer before speech starts
CHUNK_DURATION   = 0.1     # seconds per audio chunk

_model: WhisperModel | None = None
_model_lock = threading.Lock()


def _get_model() -> WhisperModel:
    """Lazy-load the Whisper model (loaded once, reused forever)."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                logger.info("[STT] Loading Whisper model (base.en) — first run may take a moment…")
                _model = WhisperModel(
                    "base.en",          # fast + accurate for English
                    device="cpu",       # change to "cuda" if you have a GPU
                    compute_type="int8" # smallest memory footprint
                )
                logger.info("[STT] Whisper model ready.")
    return _model


def _rms(audio_chunk: np.ndarray) -> float:
    """Root-mean-square energy of an audio chunk."""
    return float(np.sqrt(np.mean(audio_chunk ** 2)))


def listen_once(
    max_duration: float = 15.0,
    energy_threshold: float = SILENCE_THRESH,
    silence_timeout: float = SILENCE_DURATION,
) -> str | None:
    """
    Record from the default microphone until the user stops speaking,
    then transcribe and return the text.

    Returns:
        Transcribed string, or None if nothing was heard / transcription failed.
    """
    logger.info("[STT] Listening…")

    audio_queue: queue.Queue[np.ndarray] = queue.Queue()
    chunks: list[np.ndarray] = []
    pre_roll: list[np.ndarray] = []

    speech_started   = False
    silent_chunks    = 0
    max_silent       = int(silence_timeout / CHUNK_DURATION)
    max_total_chunks = int(max_duration    / CHUNK_DURATION)

    stop_event = threading.Event()

    def callback(indata, frames, time_info, status):
        audio_queue.put(indata.copy())

    stream = sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype=DTYPE,
        blocksize=int(SAMPLE_RATE * CHUNK_DURATION),
        callback=callback,
    )

    with stream:
        total = 0
        while not stop_event.is_set():
            try:
                chunk = audio_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            total += 1
            flat = chunk.flatten()
            energy = _rms(flat)

            if not speech_started:
                # maintain a rolling pre-roll buffer
                pre_roll.append(flat)
                if len(pre_roll) > PRE_ROLL_CHUNKS:
                    pre_roll.pop(0)

                if energy > energy_threshold:
                    logger.debug("[STT] Speech detected — recording…")
                    speech_started = True
                    chunks.extend(pre_roll)
                    chunks.append(flat)
                    pre_roll.clear()
            else:
                chunks.append(flat)
                if energy < energy_threshold:
                    silent_chunks += 1
                    if silent_chunks >= max_silent:
                        logger.debug("[STT] Silence detected — stopping.")
                        stop_event.set()
                else:
                    silent_chunks = 0

            if total >= max_total_chunks:
                logger.debug("[STT] Max duration reached — stopping.")
                stop_event.set()

    if not chunks:
        logger.info("[STT] No speech detected.")
        return None

    # Concatenate all chunks into one float32 array
    audio_array = np.concatenate(chunks, axis=0)

    return transcribe(audio_array)


def transcribe(audio: np.ndarray) -> str | None:
    """
    Transcribe a numpy float32 audio array (16 kHz mono).

    Returns:
        Transcribed text string, or None on failure.
    """
    model = _get_model()
    try:
        segments, info = model.transcribe(
            audio,
            beam_size=5,
            language="en",
            vad_filter=True,              # built-in silence filter
            vad_parameters={"min_silence_duration_ms": 500},
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        if text:
            logger.info(f"[STT] Transcribed: '{text}'")
            return text
        logger.info("[STT] Empty transcription.")
        return None
    except Exception as e:
        logger.error(f"[STT] Transcription error: {e}")
        return None


def preload_model() -> None:
    """Call this at startup to load Whisper before the first request."""
    _get_model()