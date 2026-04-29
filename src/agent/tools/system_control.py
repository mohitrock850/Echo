# src/agent/tools/system_control.py — Phase 4
# FIX: Word/Office apps found via Windows Registry
# FIX: Broader app search paths

import os, sys, subprocess, shutil, winreg
from pathlib import Path
from langchain_core.tools import tool
from src.utils.logger import logger

APP_REGISTRY = {
    "chrome":"chrome.exe", "google chrome":"chrome.exe",
    "firefox":"firefox.exe", "edge":"msedge.exe",
    "microsoft edge":"msedge.exe", "brave":"brave.exe",
    "vscode":"code", "vs code":"code", "visual studio code":"code",
    "terminal":"wt.exe", "cmd":"cmd.exe", "powershell":"powershell.exe",
    "discord":"Discord.exe", "slack":"slack.exe", "teams":"Teams.exe",
    "zoom":"Zoom.exe", "whatsapp":"WhatsApp.exe", "telegram":"Telegram.exe",
    "spotify":"Spotify.exe", "vlc":"vlc.exe",
    "notion":"Notion.exe", "obsidian":"Obsidian.exe",
    "notepad":"notepad.exe", "calculator":"calc.exe",
    "word":"WINWORD.EXE", "microsoft word":"WINWORD.EXE",
    "excel":"EXCEL.EXE", "microsoft excel":"EXCEL.EXE",
    "powerpoint":"POWERPNT.EXE", "microsoft powerpoint":"POWERPNT.EXE",
    "outlook":"OUTLOOK.EXE", "onenote":"ONENOTE.EXE",
    "task manager":"taskmgr.exe", "file explorer":"explorer.exe",
    "explorer":"explorer.exe", "settings":"ms-settings:",
    "control panel":"control.exe", "paint":"mspaint.exe",
    "postman":"Postman.exe", "docker":"Docker Desktop.exe",
}

SEARCH_DIRS = [
    Path(os.environ.get("LOCALAPPDATA","")) / "Programs",
    Path(os.environ.get("APPDATA","")) / "Microsoft/Windows/Start Menu/Programs",
    Path(os.environ.get("PROGRAMFILES","C:/Program Files")),
    Path(os.environ.get("PROGRAMFILES(X86)","C:/Program Files (x86)")),
    Path(os.environ.get("LOCALAPPDATA","")) / "Microsoft/WindowsApps",
    # Office common paths
    Path("C:/Program Files/Microsoft Office/root/Office16"),
    Path("C:/Program Files (x86)/Microsoft Office/root/Office16"),
    Path("C:/Program Files/Microsoft Office/Office16"),
    Path("C:/Program Files (x86)/Microsoft Office/Office16"),
]


def _find_via_registry(exe_name: str) -> str | None:
    """Search Windows registry for app install paths."""
    keys_to_check = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\\" + exe_name,
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\\" + exe_name,
    ]
    for hive in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
        for key_path in keys_to_check:
            try:
                with winreg.OpenKey(hive, key_path) as key:
                    path, _ = winreg.QueryValueEx(key, "")
                    if path and Path(path).exists():
                        return path
            except (FileNotFoundError, OSError):
                continue
    return None


def _find_app(name: str) -> str | None:
    lower = name.lower().strip()
    exe   = APP_REGISTRY.get(lower)

    if exe:
        if exe.startswith("ms-"): return exe
        if shutil.which(exe): return exe
        # Registry lookup (catches Office, etc.)
        reg_path = _find_via_registry(exe)
        if reg_path: return reg_path
        # Search common dirs
        for d in SEARCH_DIRS:
            if not d.exists(): continue
            matches = list(d.rglob(exe))
            if matches: return str(matches[0])
        return exe  # return name anyway, let OS shell handle it

    # Fuzzy search if not in registry
    for d in SEARCH_DIRS:
        if not d.exists(): continue
        for m in d.rglob(f"*{lower}*.exe"):
            return str(m)
    return None


@tool
def open_application(app_name: str, url: str = "") -> str:
    """Open an application by name. e.g. 'Word', 'Spotify', 'Chrome', 'VSCode'."""
    exe = _find_app(app_name.lower()) or app_name
    logger.info(f"[System] Opening app: {app_name} (exe: {exe})")
    try:
        if url and any(b in app_name.lower() for b in ["chrome","firefox","edge","brave"]):
            subprocess.Popen([exe, url], shell=True)
            return f"Opening {app_name} with {url}."
        if exe.startswith("ms-"):
            os.startfile(exe)
        else:
            subprocess.Popen(exe, shell=True)
        return f"Opening {app_name}."
    except Exception as e:
        try:
            os.startfile(app_name)
            return f"Opening {app_name}."
        except Exception:
            return f"Could not open '{app_name}'. Try saying the exact name from Start Menu."


@tool
def set_volume(level: int) -> str:
    """Set system volume 0-100."""
    if not 0 <= level <= 100:
        return "Volume must be between 0 and 100."
    try:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        from ctypes import cast, POINTER
        import comtypes
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
        cast(interface, POINTER(IAudioEndpointVolume)).SetMasterVolumeLevelScalar(level/100.0, None)
        return f"Volume set to {level}%."
    except Exception:
        pass
    try:
        ps = f"""
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {{ int f();int g();int h();int i();int SetMasterVolumeLevelScalar(float l,System.Guid g); }}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice {{ int Activate(ref System.Guid id,uint ctx,System.IntPtr p,[MarshalAs(UnmanagedType.IUnknown)]out object o); }}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator {{ int e(int f,uint s,out System.IntPtr p);int GetDefaultAudioEndpoint(int f,int r,out IMMDevice d); }}
[ComImport,Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {{}}
'@
$e=[Activator]::CreateInstance([MMDeviceEnumerator]) -as [IMMDeviceEnumerator]
[IMMDevice]$d=$null; $e.GetDefaultAudioEndpoint(0,1,[ref]$d)|Out-Null
$id=[System.Guid]::Parse("5CDF2C82-841E-4546-9722-0CF74078229A")
[object]$v=$null; $d.Activate([ref]$id,23,[System.IntPtr]::Zero,[ref]$v)|Out-Null
($v -as [IAudioEndpointVolume]).SetMasterVolumeLevelScalar({level/100.0},[System.Guid]::Empty)|Out-Null
"""
        r = subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",ps],
                           capture_output=True, text=True, timeout=10)
        if r.returncode == 0: return f"Volume set to {level}%."
    except Exception:
        pass
    if shutil.which("nircmd"):
        subprocess.run(["nircmd","setsysvolume",str(int(level*655.35))], capture_output=True)
        return f"Volume set to {level}%."
    return f"Could not set volume. Run: pip install pycaw comtypes"


@tool
def mute_volume() -> str:
    """Toggle mute/unmute system audio."""
    try:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        from ctypes import cast, POINTER
        import comtypes
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
        v = cast(interface, POINTER(IAudioEndpointVolume))
        current = v.GetMute(); v.SetMute(not current, None)
        return f"Audio {'unmuted' if current else 'muted'}."
    except Exception:
        pass
    try:
        subprocess.run(
            ["powershell","-NoProfile","-NonInteractive","-Command",
             "[void][System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms');"
             "[System.Windows.Forms.SendKeys]::SendWait([char]173)"],
            capture_output=True, timeout=5)
        return "Toggled mute."
    except Exception as e:
        return f"Could not toggle mute: {e}"


@tool
def take_screenshot(save_path: str = "") -> str:
    """Take a screenshot and save to Desktop."""
    import datetime
    if not save_path:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = str(Path.home() / "Desktop" / f"screenshot_{ts}.png")
    try:
        from PIL import ImageGrab
        ImageGrab.grab().save(save_path)
        return f"Screenshot saved to {save_path}."
    except ImportError:
        pass
    try:
        ps = f"""
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$s=[System.Windows.Forms.SystemInformation]::VirtualScreen
$b=New-Object System.Drawing.Bitmap($s.Width,$s.Height)
$g=[System.Drawing.Graphics]::FromImage($b)
$g.CopyFromScreen($s.Location,[System.Drawing.Point]::Empty,$s.Size)
$b.Save('{save_path}'); $g.Dispose(); $b.Dispose()
"""
        r = subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",ps],
                           capture_output=True, text=True, timeout=15)
        return f"Screenshot saved to {save_path}." if r.returncode==0 else f"Screenshot failed: {r.stderr.strip()}"
    except Exception as e:
        return f"Screenshot failed: {e}"


@tool
def get_battery_status() -> str:
    """Get battery level and charging status."""
    try:
        import psutil
        b = psutil.sensors_battery()
        if not b: return "No battery — likely a desktop PC."
        charging = "charging" if b.power_plugged else "not charging"
        time_str = ""
        if b.secsleft > 0 and not b.power_plugged:
            h=b.secsleft//3600; m=(b.secsleft%3600)//60
            time_str = f", about {h}h {m}m remaining"
        return f"Battery at {b.percent:.0f}%, {charging}{time_str}."
    except ImportError:
        return "Requires psutil: pip install psutil"


@tool
def list_running_processes(filter_name: str = "") -> str:
    """List running processes, optionally filtered by name."""
    try:
        import psutil
        procs = []
        for p in psutil.process_iter(["pid","name","memory_percent"]):
            try:
                name = p.info["name"] or ""
                if filter_name and filter_name.lower() not in name.lower(): continue
                procs.append((name, p.info["pid"], p.info["memory_percent"] or 0))
            except (psutil.NoSuchProcess, psutil.AccessDenied): continue
        if not procs: return f"No processes matching '{filter_name}'." if filter_name else "None found."
        procs.sort(key=lambda x: x[2], reverse=True)
        lines = [f"  {n} (PID {pid}) — {m:.1f}% RAM" for n,pid,m in procs[:15]]
        suffix = f"\n  ...and {len(procs)-15} more" if len(procs)>15 else ""
        return "Running processes:\n"+"\n".join(lines)+suffix
    except ImportError:
        return "Requires psutil: pip install psutil"


@tool
def kill_process(process_name: str) -> str:
    """Kill a running process by name."""
    try:
        import psutil
        killed = []
        for p in psutil.process_iter(["pid","name"]):
            try:
                if process_name.lower() in (p.info["name"] or "").lower():
                    p.kill(); killed.append(p.info["name"])
            except (psutil.NoSuchProcess, psutil.AccessDenied): continue
        return f"Killed: {', '.join(set(killed))}." if killed else f"No process '{process_name}' found."
    except ImportError:
        return "Requires psutil: pip install psutil"


@tool
def lock_computer() -> str:
    """Lock the Windows screen."""
    try:
        subprocess.run(["rundll32.exe","user32.dll,LockWorkStation"])
        return "Computer locked."
    except Exception as e:
        return f"Could not lock: {e}"


@tool
def get_system_stats() -> str:
    """Get live CPU, RAM, and disk usage."""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        return (f"CPU: {cpu}% | RAM: {ram.percent}% "
                f"({ram.used//1024//1024:,}MB/{ram.total//1024//1024:,}MB) | "
                f"Disk: {disk.percent}% ({disk.used//1024**3:.1f}GB/{disk.total//1024**3:.1f}GB)")
    except ImportError:
        return "Requires psutil: pip install psutil"