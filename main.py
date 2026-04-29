# main.py — ECHO Phase 5+6: Memory Sleep Cycle + Proactive Monitoring

import os, sys, threading, time
from dotenv import load_dotenv
load_dotenv()

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from src.agent.graph         import app_graph
from src.agent.system_prompt import SYSTEM_PROMPT
from src.agent.llm           import llm
from src.voice.stt           import listen_once, preload_model as preload_stt
from src.voice.tts           import speak, stop_speaking
from src.voice.wake_word     import wake_detector
from src.voice.states        import echo_state, EchoState
from src.voice.indicator     import indicator
from src.memory.sleep_cycle  import sleep_cycle
from src.agent.scheduler     import scheduler
from src.agent.proactive     import proactive_monitor
from src.utils.logger        import logger

CYAN="\033[96m"; GREEN="\033[92m"; YELLOW="\033[93m"; BOLD="\033[1m"; RESET="\033[0m"

LISTEN_TIMEOUT    = 12.0
FOLLOW_UP_TIMEOUT = 30.0
TTS_DRAIN_DELAY   = 0.4

def _banner():
    custom  = os.getenv("WAKE_WORD_MODEL","")
    has_key = bool(os.getenv("PICOVOICE_ACCESS_KEY","").strip())
    hint    = '"Hey Echo"' if custom else ('"Jarvis"' if has_key else '"Echo"')
    print(f"""
{CYAN}{BOLD}
  ███████╗ ██████╗██╗  ██╗ ██████╗ 
  ██╔════╝██╔════╝██║  ██║██╔═══██╗
  █████╗  ██║     ███████║██║   ██║
  ██╔══╝  ██║     ██╔══██║██║   ██║
  ███████╗╚██████╗██║  ██║╚██████╔╝
  ╚══════╝ ╚═════╝╚═╝  ╚═╝ ╚═════╝ 
{RESET}
{YELLOW}  Phase 5+6 — Memory Sleep Cycle + Proactive{RESET}
{CYAN}  Say {BOLD}{hint}{RESET}{CYAN} to wake  |  Ctrl+C to quit{RESET}
""")

_QUIT = {"quit","exit","goodbye","bye","shut","shutdown","stop"}
def _is_quit(t): return bool(set(t.lower().split()) & _QUIT)

def run_turn(user_text: str, history: list) -> str | None:
    msgs   = [SystemMessage(content=SYSTEM_PROMPT)] + history + [HumanMessage(content=user_text)]
    inputs = {"messages": msgs, "memory_context": ""}
    last_ai = None
    try:
        for event in app_graph.stream(inputs, stream_mode="values"):
            msg = event["messages"][-1]
            if hasattr(msg, "tool_calls") and msg.tool_calls:
                names = [t["name"] for t in msg.tool_calls]
                indicator.print_above(f"  {YELLOW}⚙️  Using: {', '.join(names)}{RESET}")
            elif isinstance(msg, AIMessage) and msg.content:
                last_ai = msg.content
    except Exception as e:
        logger.error(f"[Graph] {e}")
        return "Sorry, something went wrong. Try again?"
    if last_ai:
        history += [HumanMessage(content=user_text), AIMessage(content=last_ai)]
        if len(history) > 20: history[:] = history[-20:]
    return last_ai

def _barge_in_watcher(stop_flag: threading.Event):
    import sounddevice as sd, numpy as np
    RATE = 16000; BLOCK = int(RATE * 0.1)
    time.sleep(0.6)
    with sd.InputStream(samplerate=RATE, channels=1,
                        dtype="float32", blocksize=BLOCK) as s:
        while not stop_flag.is_set():
            chunk, _ = s.read(BLOCK)
            if float(np.sqrt(np.mean(chunk**2))) > 0.015 and echo_state.is_speaking():
                logger.info("[Barge-In] Interrupted.")
                stop_speaking()
                echo_state.transition(EchoState.LISTENING)
                break

def _safe_speak(text: str) -> None:
    echo_state.transition(EchoState.SPEAKING)
    stop_flag = threading.Event()
    threading.Thread(target=_barge_in_watcher, args=(stop_flag,), daemon=True).start()
    speak(text, blocking=True)
    stop_flag.set()

def _safe_listen(timeout: float) -> str | None:
    time.sleep(TTS_DRAIN_DELAY)
    echo_state.transition(EchoState.LISTENING)
    return listen_once(max_duration=timeout)

def main():
    _banner()

    # Preload STT
    indicator.print_above(f"  {YELLOW}⏳ Loading Whisper…{RESET}")
    preload_stt()
    indicator.print_above(f"  {GREEN}✅ Whisper ready.{RESET}")

    # Start indicator
    indicator.start()

    # ── Phase 5: Start memory sleep cycle ────────────────────────────────────
    sleep_cycle.start(llm)
    indicator.print_above(f"  {GREEN}✅ Memory sleep cycle active.{RESET}")

    history: list = []

    # ── Phase 6: Start proactive scheduler + monitor ──────────────────────────
    scheduler.start(
        speak_fn=speak,
        indicator=indicator,
        agent_fn=run_turn,
        history_ref=history,
    )
    proactive_monitor.start(speak_fn=speak, indicator=indicator)
    indicator.print_above(f"  {GREEN}✅ Proactive monitor active.{RESET}")

    echo_state.transition(EchoState.SLEEPING)
    _safe_speak("Echo online. Memory and proactive monitoring are active.")
    time.sleep(TTS_DRAIN_DELAY)
    echo_state.transition(EchoState.SLEEPING)

    try:
        while True:
            # ── SLEEPING ─────────────────────────────────────────────────────
            echo_state.transition(EchoState.SLEEPING)
            indicator.print_above(f"  {YELLOW}😴 Sleeping — say 'Hey Echo' to wake{RESET}")

            if not wake_detector.wait_for_wake_word():
                continue

            indicator.print_above(f"\n  {GREEN}{BOLD}👂 Echo activated!{RESET}\n")
            _safe_speak("Mm?")

            # ── CONVERSATION LOOP ─────────────────────────────────────────────
            is_first = True
            while True:
                timeout  = LISTEN_TIMEOUT if is_first else FOLLOW_UP_TIMEOUT
                is_first = False

                user_text = _safe_listen(timeout)

                if not user_text:
                    msg = ("Let me know if you need anything."
                           if timeout == LISTEN_TIMEOUT
                           else "Going to sleep. Say 'Hey Echo' when you need me.")
                    indicator.print_above(f"  {YELLOW}💤 No input — sleeping{RESET}")
                    speak(msg, blocking=False)
                    break

                indicator.print_above(f"\n  {GREEN}{BOLD}You:{RESET}  {user_text}\n")

                if _is_quit(user_text):
                    echo_state.transition(EchoState.SPEAKING)
                    _safe_speak("Goodbye! Going offline.")
                    indicator.stop()
                    stop_speaking()
                    sleep_cycle.stop()
                    scheduler.stop()
                    proactive_monitor.stop()
                    wake_detector.delete()
                    print("Echo offline.")
                    os._exit(0)

                # ── Phase 5: Summarize history if too long ────────────────────
                from src.memory.consolidator import summarize_conversation
                history = summarize_conversation(history, llm)

                # ── THINK ─────────────────────────────────────────────────────
                echo_state.transition(EchoState.THINKING)
                response = run_turn(user_text, history) or "I couldn't get an answer. Try again?"

                indicator.print_above(f"  {CYAN}{BOLD}Echo:{RESET} {response}\n")
                indicator.print_above(
                    f"  {GREEN}💬 Listening for follow-up ({int(FOLLOW_UP_TIMEOUT)}s)…{RESET}"
                )

                _safe_speak(response)

    except KeyboardInterrupt:
        print(f"\n{YELLOW}Shutting down…{RESET}")
    finally:
        indicator.stop()
        stop_speaking()
        sleep_cycle.stop()
        scheduler.stop()
        proactive_monitor.stop()
        wake_detector.delete()
        print("Echo offline.")

if __name__ == "__main__":
    main()