import pyttsx3
from src.utils.logger import logger

engine = None

def init_engine():
    global engine
    if engine is None:
        logger.info("Initializing pyttsx3 TTS engine...")
        engine = pyttsx3.init()
        # Optional: adjust voice, rate, volume
        voices = engine.getProperty('voices')
        if voices:
            # Pick a female voice if available (often index 1)
            engine.setProperty('voice', voices[1].id)
        engine.setProperty('rate', 180)  # Speed
        engine.setProperty('volume', 0.9)
        logger.info("pyttsx3 initialized.")

def speak(text: str):
    if not text.strip():
        return
    init_engine()
    logger.info(f"Speaking (pyttsx3): '{text}'")
    engine.say(text)
    engine.runAndWait()