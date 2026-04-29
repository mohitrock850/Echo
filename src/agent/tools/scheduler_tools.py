# src/agent/tools/scheduler_tools.py
"""
Scheduler voice tools — extracted here to avoid circular imports.
The Scheduler class lives in src/agent/scheduler.py.
These @tool functions are registered into all_tools via __init__.py.
"""

from langchain_core.tools import tool
from src.utils.logger import logger


def _get_scheduler():
    """Lazy import to avoid circular dependency at module load time."""
    from src.agent.scheduler import scheduler
    return scheduler


@tool
def schedule_reminder(text: str, minutes: float = 0,
                       hour: int = -1, minute_of_hour: int = 0) -> str:
    """
    Schedule a timed voice reminder that fires automatically.
    text: what to remind about
    minutes: fire in X minutes from now (use this if user says 'in 10 minutes')
    hour: fire at specific hour in 24h format (use this if user says 'at 6 PM' = hour=18)
    minute_of_hour: minute within that hour (default 0)
    """
    s = _get_scheduler()
    if minutes > 0:
        fire_at = s.add_reminder_in_minutes(text, minutes)
        return f"Reminder set for {fire_at.strftime('%H:%M')} ({int(minutes)} min from now): '{text}'"
    elif hour >= 0:
        fire_at = s.add_reminder_at_time(text, hour, minute_of_hour)
        return f"Reminder set for {fire_at.strftime('%H:%M')}: '{text}'"
    else:
        return "Please specify either minutes from now or a specific hour."


@tool
def list_scheduled_reminders() -> str:
    """List all upcoming scheduled voice reminders."""
    s = _get_scheduler()
    import threading
    with s._lock:
        pending = [r for r in s._reminders if not r.fired]
    if not pending:
        return "No scheduled reminders."
    lines = [f"  • {r.text} — at {r.fire_at.strftime('%H:%M %d-%b')}"
             for r in sorted(pending, key=lambda r: r.fire_at)]
    return "Upcoming reminders:\n" + "\n".join(lines)


@tool
def cancel_scheduled_reminder(text: str) -> str:
    """Cancel a scheduled reminder by matching its text."""
    s = _get_scheduler()
    with s._lock:
        before = len(s._reminders)
        s._reminders = [r for r in s._reminders if text.lower() not in r.text.lower()]
        removed = before - len(s._reminders)
    return (f"Cancelled {removed} reminder(s) matching '{text}'."
            if removed else f"No reminder found matching '{text}'.")