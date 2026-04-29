import sys
import os

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.voice.tts import speak
from src.utils.logger import logger

if __name__ == "__main__":
    logger.info("=== Testing TTS with pyttsx3 ===")
    test_phrase = "Hello, this is a test of the text to speech system. If you can hear me, it's working."
    speak(test_phrase)
    logger.info("=== Test complete ===")