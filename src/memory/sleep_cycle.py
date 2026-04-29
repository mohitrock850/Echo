# src/memory/sleep_cycle.py
"""
ECHO Phase 5 — Sleep Cycle Manager

Runs a background thread that triggers memory consolidation
every time Echo enters SLEEPING state (after a conversation ends).

Also tracks sleep statistics for debugging.
"""

import threading
import time
from src.utils.logger import logger
from src.voice.states import EchoState, echo_state
from src.memory.consolidator import run_full_consolidation

# Minimum gap between consolidations (avoid running on every micro-sleep)
MIN_CONSOLIDATION_INTERVAL = 300   # 5 minutes


class SleepCycle:
    def __init__(self):
        self._thread: threading.Thread | None = None
        self._stop   = threading.Event()
        self._last_consolidation = 0.0
        self._stats  = {"runs": 0, "deduped": 0, "merged": 0, "pruned": 0}
        self._llm    = None

    def start(self, llm) -> None:
        """Start the sleep cycle watcher thread."""
        self._llm  = llm
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._watch_loop, daemon=True, name="SleepCycleThread"
        )
        self._thread.start()
        logger.info("[SleepCycle] Background thread started.")

    def stop(self) -> None:
        self._stop.set()

    def _watch_loop(self) -> None:
        """
        Poll state every 10 seconds.
        When Echo transitions to SLEEPING and enough time has passed,
        run memory consolidation quietly in the background.
        """
        was_active = False  # track if we were just in a conversation

        while not self._stop.is_set():
            time.sleep(10)

            current = echo_state.state

            # Detect transition: ACTIVE → SLEEPING
            if current != EchoState.SLEEPING:
                was_active = True
                continue

            if not was_active:
                continue   # already sleeping before, don't re-run

            # We just went to sleep after a conversation
            was_active = False
            now = time.time()

            if now - self._last_consolidation < MIN_CONSOLIDATION_INTERVAL:
                remaining = int(MIN_CONSOLIDATION_INTERVAL - (now - self._last_consolidation))
                logger.debug(f"[SleepCycle] Skipping — next consolidation in {remaining}s")
                continue

            # Run consolidation
            self._last_consolidation = now
            logger.info("[SleepCycle] Echo sleeping — running memory consolidation…")

            try:
                report = run_full_consolidation(self._llm)
                self._stats["runs"]    += 1
                self._stats["deduped"] += report["deduped"]
                self._stats["merged"]  += report["merged"]
                self._stats["pruned"]  += report["pruned"]

                if any(v > 0 for v in [report["deduped"], report["merged"], report["pruned"]]):
                    logger.info(
                        f"[SleepCycle] Consolidation complete — "
                        f"{report['deduped']} deduped, "
                        f"{report['merged']} merged, "
                        f"{report['pruned']} pruned. "
                        f"Total memories: {report['total_memories']}"
                    )
                else:
                    logger.debug("[SleepCycle] Memory already clean — nothing to consolidate.")

            except Exception as e:
                logger.error(f"[SleepCycle] Consolidation error: {e}")

    def get_stats(self) -> dict:
        return {**self._stats, "total_memories": 0}


# Global singleton
sleep_cycle = SleepCycle()