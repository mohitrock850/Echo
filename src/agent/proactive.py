# src/agent/proactive.py
"""
ECHO Phase 6 — Proactive System Monitor

Background thread that watches for important system events
and alerts the user proactively — without being asked.

Monitors:
  - Battery low (< 20%, < 10% critical)
  - High CPU sustained (> 90% for 60s)
  - High RAM (> 90%)
  - Fired reminders from reminders tool (polls reminder list)
"""

import time
import threading
import datetime
from src.utils.logger import logger

# Thresholds
BATTERY_WARN_PCT  = 20
BATTERY_CRIT_PCT  = 10
CPU_WARN_PCT      = 90
CPU_WARN_DURATION = 60   # seconds sustained high CPU before alerting
RAM_WARN_PCT      = 90

# Cooldowns — don't spam same alert
ALERT_COOLDOWN    = 300  # 5 minutes between same-type alerts


class ProactiveMonitor:
    def __init__(self):
        self._stop   = threading.Event()
        self._thread: threading.Thread | None = None
        self._speak_fn   = None
        self._indicator  = None
        self._last_alerts: dict[str, float] = {}
        self._high_cpu_since: float | None  = None

    def start(self, speak_fn, indicator) -> None:
        self._speak_fn  = speak_fn
        self._indicator = indicator
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name="ProactiveMonitorThread"
        )
        self._thread.start()
        logger.info("[Proactive] Monitor started.")

    def stop(self) -> None:
        self._stop.set()

    def _can_alert(self, key: str) -> bool:
        """Return True if enough time has passed since last alert of this type."""
        now  = time.time()
        last = self._last_alerts.get(key, 0)
        if now - last >= ALERT_COOLDOWN:
            self._last_alerts[key] = now
            return True
        return False

    def _alert(self, message: str) -> None:
        logger.info(f"[Proactive] Alert: {message}")
        if self._indicator:
            self._indicator.print_above(f"\n  ⚠️  \033[93m{message}\033[0m\n")
        if self._speak_fn:
            try:
                self._speak_fn(message, blocking=False)
            except Exception as e:
                logger.error(f"[Proactive] Speak error: {e}")

    def _check_battery(self) -> None:
        try:
            import psutil
            b = psutil.sensors_battery()
            if not b or b.power_plugged:
                return
            pct = b.percent
            if pct <= BATTERY_CRIT_PCT and self._can_alert("battery_critical"):
                self._alert(
                    f"Critical battery warning — only {pct:.0f}% remaining. "
                    f"Please plug in your charger now."
                )
            elif pct <= BATTERY_WARN_PCT and self._can_alert("battery_low"):
                self._alert(
                    f"Battery is at {pct:.0f}%. You might want to plug in soon."
                )
        except Exception:
            pass

    def _check_cpu(self) -> None:
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=1)
            if cpu >= CPU_WARN_PCT:
                if self._high_cpu_since is None:
                    self._high_cpu_since = time.time()
                elif time.time() - self._high_cpu_since >= CPU_WARN_DURATION:
                    if self._can_alert("high_cpu"):
                        self._alert(
                            f"Your CPU has been at {cpu:.0f}% for over a minute. "
                            f"You might want to check what's running."
                        )
                    self._high_cpu_since = None
            else:
                self._high_cpu_since = None
        except Exception:
            pass

    def _check_ram(self) -> None:
        try:
            import psutil
            ram = psutil.virtual_memory()
            if ram.percent >= RAM_WARN_PCT and self._can_alert("high_ram"):
                self._alert(
                    f"RAM usage is at {ram.percent:.0f}%. "
                    f"You may want to close some applications."
                )
        except Exception:
            pass

    def _check_reminders(self) -> None:
        """
        Poll the simple reminders tool store and fire voice alerts
        for any that are due. Works alongside the scheduler.
        """
        try:
            # Import the reminder store from the reminders tool
            from src.agent.tools.reminders import _REMINDERS
            now = datetime.datetime.now()
            for r in list(_REMINDERS):
                if not r.get("fired") and r.get("datetime"):
                    try:
                        due = datetime.datetime.fromisoformat(r["datetime"])
                        if now >= due and self._can_alert(f"reminder_{r['text']}"):
                            self._alert(f"Reminder: {r['text']}")
                            r["fired"] = True
                    except Exception:
                        pass
        except Exception:
            pass

    def _loop(self) -> None:
        # Stagger startup to not overlap with init
        time.sleep(30)

        while not self._stop.is_set():
            self._check_battery()
            self._check_cpu()
            self._check_ram()
            self._check_reminders()
            time.sleep(30)  # check every 30 seconds


# Global singleton
proactive_monitor = ProactiveMonitor()