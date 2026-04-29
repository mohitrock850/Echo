import os
import json
from datetime import datetime
from langchain_core.tools import tool

REMINDERS_FILE = os.path.join("data", "reminders.json")

def _load_reminders():
    """Load reminders from JSON file. Returns list of dicts."""
    if not os.path.exists(REMINDERS_FILE):
        return []
    try:
        with open(REMINDERS_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def _save_reminders(reminders):
    """Save reminders list to JSON file."""
    os.makedirs(os.path.dirname(REMINDERS_FILE), exist_ok=True)
    with open(REMINDERS_FILE, "w") as f:
        json.dump(reminders, f, indent=2)

@tool
def add_reminder(description: str, due_time: str = None) -> str:
    """
    Add a reminder. Optionally specify a due time (e.g., 'tomorrow 5pm', 'Monday 9am').
    Use this tool when the user asks you to remember something or set a reminder.
    """
    reminders = _load_reminders()
    new_reminder = {
        "description": description,
        "created": datetime.now().isoformat(),
        "due": due_time if due_time else "not specified"
    }
    reminders.append(new_reminder)
    _save_reminders(reminders)
    due_msg = f" due {due_time}" if due_time else ""
    return f"Reminder added: '{description}'{due_msg}"

@tool
def list_reminders() -> str:
    """
    List all saved reminders.
    Use this tool when the user asks what reminders they have.
    """
    reminders = _load_reminders()
    if not reminders:
        return "No reminders found."
    lines = ["Your reminders:"]
    for idx, r in enumerate(reminders, 1):
        due = f" (due: {r['due']})" if r['due'] != "not specified" else ""
        lines.append(f"{idx}. {r['description']}{due} [added {r['created'][:10]}]")
    return "\n".join(lines)

@tool
def delete_reminder(index: int) -> str:
    """
    Delete a reminder by its number (as shown in list_reminders).
    Use this tool when the user wants to remove a specific reminder.
    """
    reminders = _load_reminders()
    if not reminders:
        return "No reminders to delete."
    if 1 <= index <= len(reminders):
        removed = reminders.pop(index - 1)
        _save_reminders(reminders)
        return f"Deleted reminder: '{removed['description']}'"
    else:
        return f"Invalid index. You have {len(reminders)} reminders. Use list_reminders to see numbers."

@tool
def clear_reminders() -> str:
    """Delete all saved reminders. Use this if the user asks to clear all reminders."""
    if os.path.exists(REMINDERS_FILE):
        os.remove(REMINDERS_FILE)
    return "All reminders have been cleared."