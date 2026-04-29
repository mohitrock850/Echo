# src/agent/tools/clipboard.py
"""
ECHO Phase 4 — Clipboard Tools

Voice commands:
  "Hey Echo, what's in my clipboard?"
  "Hey Echo, copy this to clipboard: Hello World"
  "Hey Echo, clear my clipboard"
"""

import subprocess
from langchain_core.tools import tool
from src.utils.logger import logger


@tool
def read_clipboard() -> str:
    """Read and return the current clipboard contents."""
    try:
        import pyperclip
        content = pyperclip.paste()
        if not content or not content.strip():
            return "Clipboard is empty."
        # Truncate very long content
        if len(content) > 500:
            return f"Clipboard contains: {content[:500]}... (truncated, {len(content)} total chars)"
        return f"Clipboard contains: {content}"
    except ImportError:
        # Windows fallback via PowerShell
        try:
            result = subprocess.run(
                ["powershell", "-c", "Get-Clipboard"],
                capture_output=True, text=True, timeout=5
            )
            content = result.stdout.strip()
            return f"Clipboard contains: {content}" if content else "Clipboard is empty."
        except Exception as e:
            return f"Could not read clipboard: {e}. Try: pip install pyperclip"


@tool
def write_clipboard(text: str) -> str:
    """
    Copy text to the clipboard.
    text: the content to copy
    """
    try:
        import pyperclip
        pyperclip.copy(text)
        preview = text[:80] + "..." if len(text) > 80 else text
        logger.info(f"[Clipboard] Copied: '{preview}'")
        return f"Copied to clipboard: '{preview}'"
    except ImportError:
        try:
            subprocess.run(
                ["powershell", "-c", f"Set-Clipboard -Value '{text}'"],
                capture_output=True, timeout=5
            )
            return f"Copied to clipboard."
        except Exception as e:
            return f"Could not copy to clipboard: {e}. Try: pip install pyperclip"


@tool
def clear_clipboard() -> str:
    """Clear the clipboard."""
    try:
        import pyperclip
        pyperclip.copy("")
        return "Clipboard cleared."
    except ImportError:
        subprocess.run(
            ["powershell", "-c", "Set-Clipboard -Value ''"],
            capture_output=True, timeout=5
        )
        return "Clipboard cleared."