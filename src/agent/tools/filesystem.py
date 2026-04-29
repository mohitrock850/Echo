# src/agent/tools/filesystem.py
"""
File system tools for ECHO.

FIX (BUG 5): Windows paths — ~/Desktop and ~/Documents resolve correctly
on Windows. Also added a Windows-specific fallback using USERPROFILE and
common Windows known-folder names so Echo never says "folder not found"
for standard locations.
"""

import os
import sys
import shutil
from pathlib import Path
from langchain_core.tools import tool
from src.utils.logger import logger


# ── Path resolution ────────────────────────────────────────────────────────────
# Maps friendly names → real paths (Windows + Linux/Mac aware)
def _resolve_path(raw: str) -> Path:
    """
    Expand ~ and common friendly names to absolute paths.
    Handles Windows OneDrive-relocated Desktop/Documents.
    """
    raw = raw.strip()

    # Friendly name aliases (case-insensitive)
    lower = raw.lower().replace("\\", "/")
    home  = Path.home()

    aliases = {
        "desktop":   _find_windows_folder("Desktop")   or home / "Desktop",
        "documents": _find_windows_folder("Documents") or home / "Documents",
        "downloads": _find_windows_folder("Downloads") or home / "Downloads",
        "pictures":  _find_windows_folder("Pictures")  or home / "Pictures",
        "music":     _find_windows_folder("Music")     or home / "Music",
        "videos":    _find_windows_folder("Videos")    or home / "Videos",
        "home":      home,
    }

    for alias, resolved in aliases.items():
        if lower in (alias, f"~/{alias}", f"~\\{alias}"):
            return Path(resolved)

    return Path(os.path.expandvars(os.path.expanduser(raw)))


def _find_windows_folder(name: str) -> Path | None:
    """
    On Windows, Desktop/Documents may be inside OneDrive.
    Try the registry approach, then common fallbacks.
    """
    if sys.platform != "win32":
        return None
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
        )
        value, _ = winreg.QueryValueEx(key, name)
        return Path(value)
    except Exception:
        pass

    # Fallback: OneDrive path
    onedrive = os.environ.get("OneDrive") or os.environ.get("ONEDRIVE")
    if onedrive:
        candidate = Path(onedrive) / name
        if candidate.exists():
            return candidate

    return None


def _safe_path(raw: str) -> tuple[Path, str | None]:
    """Resolve path and return (path, error_message_or_None)."""
    try:
        return _resolve_path(raw), None
    except Exception as e:
        return Path(raw), f"Could not resolve path '{raw}': {e}"


# ── Tools ──────────────────────────────────────────────────────────────────────

@tool
def list_directory(path: str) -> str:
    """List contents of a directory. Understands 'desktop', 'documents', '~', etc."""
    p, err = _safe_path(path)
    if err:
        return err
    if not p.exists():
        return f"Directory not found: {p}\nTip: On Windows, try 'C:/Users/YourName/Desktop' or just say 'desktop'."
    if not p.is_dir():
        return f"'{p}' is a file, not a directory."
    try:
        items = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
        if not items:
            return f"Directory '{p}' is empty."
        lines = []
        for item in items[:50]:  # cap at 50 items
            icon = "📁" if item.is_dir() else "📄"
            lines.append(f"{icon} {item.name}")
        result = "\n".join(lines)
        if len(items) > 50:
            result += f"\n… and {len(items) - 50} more items."
        return result
    except PermissionError:
        return f"Permission denied accessing '{p}'."


@tool
def read_file(path: str) -> str:
    """Read and return the contents of a text file."""
    p, err = _safe_path(path)
    if err:
        return err
    if not p.exists():
        return f"File not found: {p}"
    if not p.is_file():
        return f"'{p}' is a directory, not a file."
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return f"Error reading file: {e}"


@tool
def write_file(path: str, content: str, confirm: bool = False) -> str:
    """Write content to a file. Requires confirm=True to overwrite existing files."""
    p, err = _safe_path(path)
    if err:
        return err
    if p.exists() and not confirm:
        return f"File '{p}' already exists. Set confirm=True to overwrite."
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"File written successfully: {p}"
    except Exception as e:
        return f"Error writing file: {e}"


@tool
def delete_file(path: str, confirm: bool = False) -> str:
    """Delete a file. Requires confirm=True."""
    if not confirm:
        return "Deletion requires confirm=True."
    p, err = _safe_path(path)
    if err:
        return err
    if not p.exists():
        return f"File not found: {p}"
    try:
        p.unlink()
        return f"File deleted: {p}"
    except Exception as e:
        return f"Error deleting file: {e}"


@tool
def file_info(path: str) -> str:
    """Get metadata about a file or directory (size, dates, type)."""
    p, err = _safe_path(path)
    if err:
        return err
    if not p.exists():
        return f"Path not found: {p}"
    try:
        stat = p.stat()
        import datetime
        kind    = "Directory" if p.is_dir() else "File"
        size    = f"{stat.st_size:,} bytes" if p.is_file() else "—"
        created = datetime.datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M")
        modified= datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        return f"{kind}: {p}\nSize: {size}\nCreated: {created}\nModified: {modified}"
    except Exception as e:
        return f"Error getting file info: {e}"


@tool
def create_directory(path: str) -> str:
    """Create a new directory (including parents)."""
    p, err = _safe_path(path)
    if err:
        return err
    try:
        p.mkdir(parents=True, exist_ok=True)
        return f"Directory created: {p}"
    except Exception as e:
        return f"Error creating directory: {e}"


@tool
def delete_directory(path: str, confirm: bool = False, recursive: bool = False) -> str:
    """Delete a directory. Requires confirm=True; set recursive=True to delete non-empty dirs."""
    if not confirm:
        return "Deletion requires confirm=True."
    p, err = _safe_path(path)
    if err:
        return err
    if not p.exists():
        return f"Directory not found: {p}"
    try:
        if recursive:
            shutil.rmtree(p)
        else:
            p.rmdir()  # raises if non-empty
        return f"Directory deleted: {p}"
    except OSError as e:
        return f"Could not delete '{p}': {e}. Use recursive=True to force."
    except Exception as e:
        return f"Error: {e}"


@tool
def search_files(root: str, pattern: str, content: str = "") -> str:
    """
    Search for files by name pattern (glob) and optionally by content.
    Example: root='~/Documents', pattern='*.txt', content='budget'
    """
    p, err = _safe_path(root)
    if err:
        return err
    if not p.exists():
        return f"Search root not found: {p}"

    try:
        matches = []
        for fpath in p.rglob(pattern):
            if not fpath.is_file():
                continue
            if content:
                try:
                    text = fpath.read_text(encoding="utf-8", errors="ignore")
                    if content.lower() not in text.lower():
                        continue
                except Exception:
                    continue
            matches.append(str(fpath))
            if len(matches) >= 20:
                break

        if not matches:
            return f"No files matching '{pattern}' found under '{p}'."
        return "\n".join(matches) + (
            "\n(showing first 20 results)" if len(matches) == 20 else ""
        )
    except Exception as e:
        return f"Search error: {e}"