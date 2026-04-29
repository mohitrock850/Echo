# src/voice/tts.py
"""
Text-to-Speech module for ECHO.
Uses piper-tts for local, fast, natural-sounding voice synthesis.
Supports barge-in (interrupt playback mid-sentence).
"""

import io
import os
import re
import threading
import tempfile
import subprocess
import numpy as np
import sounddevice as sd
import soundfile as sf
from pathlib import Path
from src.utils.logger import logger

# ── Configuration ──────────────────────────────────────────────────────────────
# Default piper voice model — place your .onnx + .json files in models/piper/
# Download from: https://github.com/rhasspy/piper/releases
MODELS_DIR   = Path(os.getcwd()) / "models" / "piper"
DEFAULT_VOICE = "en_US-lessac-medium"   # change to your downloaded model name
SAMPLE_RATE   = 22050                   # piper outputs 22050 Hz

# ── Playback state ─────────────────────────────────────────────────────────────
_stop_event   = threading.Event()
_speak_lock   = threading.Lock()
_current_stream: sd.OutputStream | None = None


def stop_speaking() -> None:
    """
    Interrupt any ongoing speech immediately (for barge-in support).
    Call this from the wake-word / VAD thread when user starts talking.
    """
    _stop_event.set()
    global _current_stream
    if _current_stream is not None:
        try:
            _current_stream.stop()
            _current_stream.close()
        except Exception:
            pass
        _current_stream = None
    logger.debug("[TTS] Speech interrupted.")


def _clean_text(text: str) -> str:
    """Strip markdown, symbols, and code blocks before speaking."""
    # Remove code blocks
    text = re.sub(r"```[\s\S]*?```", "code block omitted", text)
    text = re.sub(r"`[^`]+`", lambda m: m.group(0)[1:-1], text)
    # Remove markdown bold/italic
    text = re.sub(r"\*{1,3}(.+?)\*{1,3}", r"\1", text)
    text = re.sub(r"_{1,3}(.+?)_{1,3}", r"\1", text)
    # Remove URLs
    text = re.sub(r"https?://\S+", "a link", text)
    # Remove excessive whitespace / newlines
    text = re.sub(r"\n+", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _split_sentences(text: str) -> list[str]:
    """
    Split text into sentence-sized chunks so we can start playing
    the first sentence while generating the rest (streaming feel).
    """
    # Split on sentence-ending punctuation
    parts = re.split(r'(?<=[.!?])\s+', text)
    # Merge very short fragments with the next one
    merged = []
    buf = ""
    for part in parts:
        buf = (buf + " " + part).strip() if buf else part
        if len(buf) >= 40:
            merged.append(buf)
            buf = ""
    if buf:
        merged.append(buf)
    return merged if merged else [text]


def _synthesize_chunk(text: str, voice: str) -> np.ndarray | None:
    """
    Synthesize a single text chunk using piper CLI.
    Returns a float32 numpy array, or None on failure.
    """
    model_path = MODELS_DIR / f"{voice}.onnx"
    if not model_path.exists():
        logger.error(
            f"[TTS] Voice model not found: {model_path}\n"
            f"      Download '{voice}.onnx' and '{voice}.onnx.json' into {MODELS_DIR}"
        )
        return None

    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        result = subprocess.run(
            [
                "piper",
                "--model", str(model_path),
                "--output_file", tmp_path,
            ],
            input=text.encode("utf-8"),
            capture_output=True,
            timeout=15,
        )

        if result.returncode != 0:
            logger.error(f"[TTS] Piper error: {result.stderr.decode()}")
            return None

        data, _ = sf.read(tmp_path, dtype="float32")
        return data

    except FileNotFoundError:
        logger.error("[TTS] 'piper' command not found. Is piper-tts installed and on PATH?")
        return None
    except Exception as e:
        logger.error(f"[TTS] Synthesis error: {e}")
        return None
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


def speak(text: str, voice: str = DEFAULT_VOICE, blocking: bool = True) -> None:
    """
    Convert text to speech and play it through the default audio device.

    Args:
        text:     The text to speak.
        voice:    Piper voice model name (without .onnx extension).
        blocking: If True, waits until speech finishes before returning.
    """
    if not text or not text.strip():
        return

    def _run():
        global _current_stream
        with _speak_lock:
            _stop_event.clear()

            cleaned = _clean_text(text)
            sentences = _split_sentences(cleaned)

            logger.info(f"[TTS] Speaking: '{cleaned[:80]}{'…' if len(cleaned)>80 else ''}'")

            for sentence in sentences:
                if _stop_event.is_set():
                    logger.debug("[TTS] Stop requested — aborting.")
                    break

                audio = _synthesize_chunk(sentence, voice)
                if audio is None:
                    continue

                # Play the audio chunk
                try:
                    _current_stream = sd.OutputStream(
                        samplerate=SAMPLE_RATE,
                        channels=1 if audio.ndim == 1 else audio.shape[1],
                        dtype="float32",
                    )
                    _current_stream.start()

                    # Write in small blocks to respect stop_event
                    block_size = SAMPLE_RATE // 10  # 100ms blocks
                    for i in range(0, len(audio), block_size):
                        if _stop_event.is_set():
                            break
                        block = audio[i: i + block_size]
                        _current_stream.write(block)

                    _current_stream.stop()
                    _current_stream.close()
                    _current_stream = None

                except Exception as e:
                    logger.error(f"[TTS] Playback error: {e}")

            logger.debug("[TTS] Done speaking.")

    if blocking:
        _run()
    else:
        t = threading.Thread(target=_run, daemon=True)
        t.start()


def speak_async(text: str, voice: str = DEFAULT_VOICE) -> None:
    """Non-blocking version of speak(). Returns immediately."""
    speak(text, voice=voice, blocking=False)


def is_speaking() -> bool:
    """Returns True if TTS is currently playing audio."""
    return _speak_lock.locked()