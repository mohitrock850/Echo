from src.voice.tts import speak
from src.voice.stt import listen
from src.utils.logger import logger

def run_voice_test():
    logger.info("[Test] Starting Voice Hardware Test...")
    
    # 1. Test the Mouth (TTS)
    logger.info("Testing Text-to-Speech (Piper)...")
    speak("Hello! I am your private AI companion. I am testing my new voice.")
    
    # 2. Test the Ears (STT)
    logger.info("Testing Speech-to-Text (Microphone & Faster-Whisper)...")
    speak("Please say a short sentence so I can test my microphone.")
    
    # Listen to the user
    user_text = listen()
    
    # 3. Verify the Loop
    if user_text:
        logger.info(f"Successfully transcribed: {user_text}")
        speak(f"I heard you say: {user_text}")
        speak("Voice systems are fully operational.")
    else:
        logger.error("Did not hear anything, or transcription failed.")
        speak("I didn't hear anything. We might need to check your microphone permissions.")
        
    logger.info("[Test] Voice Test Complete!")

if __name__ == "__main__":
    run_voice_test()