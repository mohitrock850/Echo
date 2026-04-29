# src/agent/scheduler.py
"""
ECHO Phase 6 — Proactive Scheduler

Manages timed voice alerts and daily briefings.
The @tool functions are in src/agent/tools/scheduler_tools.py
to avoid circular imports.
"""

import time
import datetime
import threading
from src.utils.logger import logger

BRIEFING_HOUR   = int(__import__("os").getenv("BRIEFING_HOUR", "9"))
BRIEFING_MINUTE = int(__import__("os").getenv("BRIEFING_MINUTE", "0"))


class ScheduledReminder:
    def __init__(self, text: str, fire_at: datetime.datetime, repeat: bool = False):
        self.text    = text
        self.fire_at = fire_at
        self.repeat  = repeat
        self.fired   = False


class Scheduler:
    def __init__(self):
        self._reminders: list[ScheduledReminder] = []
        self._lock   = threading.Lock()
        self._stop   = threading.Event()
        self._thread: threading.Thread | None = None
        self._speak_fn   = None
        self._indicator  = None
        self._agent_fn   = None
        self._history_ref: list = []
        self._last_briefing_date: datetime.date | None = None

    def start(self, speak_fn, indicator, agent_fn=None, history_ref=None) -> None:
        self._speak_fn    = speak_fn
        self._indicator   = indicator
        self._agent_fn    = agent_fn
        self._history_ref = history_ref or []
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name="SchedulerThread"
        )
        self._thread.start()
        logger.info(f"[Scheduler] Started. Daily briefing at {BRIEFING_HOUR:02d}:{BRIEFING_MINUTE:02d}.")

    def stop(self) -> None:
        self._stop.set()

    def add_reminder_in_minutes(self, text: str, minutes: float) -> datetime.datetime:
        fire_at = datetime.datetime.now() + datetime.timedelta(minutes=minutes)
        with self._lock:
            self._reminders.append(ScheduledReminder(text, fire_at))
        logger.info(f"[Scheduler] Reminder in {minutes}min: '{text}'")
        return fire_at

    def add_reminder_at_time(self, text: str, hour: int, minute: int = 0) -> datetime.datetime:
        now     = datetime.datetime.now()
        fire_at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if fire_at <= now:
            fire_at += datetime.timedelta(days=1)
        with self._lock:
            self._reminders.append(ScheduledReminder(text, fire_at))
        logger.info(f"[Scheduler] Reminder at {hour:02d}:{minute:02d}: '{text}'")
        return fire_at

    def _alert(self, message: str) -> None:
        logger.info(f"[Scheduler] Alert firing: {message}")
        if self._indicator:
            self._indicator.print_above(f"\n  🔔 \033[93m\033[1mReminder: {message}\033[0m\n")
        if self._speak_fn:
            try:
                self._speak_fn(f"Reminder: {message}", blocking=True)
            except Exception as e:
                logger.error(f"[Scheduler] Speak error: {e}")

    def _run_daily_briefing(self) -> None:
        if not self._agent_fn:
            return
        logger.info("[Scheduler] Running daily briefing…")
        if self._indicator:
            self._indicator.print_above(
                "\n  ☀️  \033[96m\033[1mGood morning! Daily briefing…\033[0m\n"
            )
        try:
            briefing = self._agent_fn(
                "Give me a concise morning briefing: current time, weather in Delhi, "
                "any reminders I have today, and one motivational tip. Keep it under 60 words.",
                self._history_ref,
            )
            if briefing and self._speak_fn:
                self._speak_fn(f"Good morning Mohit! {briefing}", blocking=True)
        except Exception as e:
            logger.error(f"[Scheduler] Briefing error: {e}")

    def _loop(self) -> None:
        while not self._stop.is_set():
            now = datetime.datetime.now()

            with self._lock:
                for r in self._reminders:
                    if not r.fired and now >= r.fire_at:
                        r.fired = True
                        threading.Thread(
                            target=self._alert, args=(r.text,), daemon=True
                        ).start()
                # Remove fired one-shots; re-arm repeating
                self._reminders = [r for r in self._reminders if not r.fired or r.repeat]
                for r in self._reminders:
                    if r.fired and r.repeat:
                        r.fire_at += datetime.timedelta(days=1)
                        r.fired    = False

            if (now.hour == BRIEFING_HOUR and
                    now.minute == BRIEFING_MINUTE and
                    self._last_briefing_date != now.date()):
                self._last_briefing_date = now.date()
                threading.Thread(target=self._run_daily_briefing, daemon=True).start()

            time.sleep(15)


# Global singleton
scheduler = Scheduler()