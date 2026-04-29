import platform
from datetime import datetime
from langchain_core.tools import tool

@tool
def get_current_time(format: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Returns the current date and time. Use this tool when the user asks for the time, date, or current timestamp.
    You can optionally specify a format string (default: YYYY-MM-DD HH:MM:SS).
    """
    now = datetime.now()
    return now.strftime(format)

@tool
def get_system_info() -> str:
    """Returns basic system information like OS, machine, and processor."""
    return (f"System: {platform.system()} {platform.release()}\n"
            f"Machine: {platform.machine()}\n"
            f"Processor: {platform.processor()}")