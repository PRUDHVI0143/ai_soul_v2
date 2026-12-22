"""Ultron PC control (Windows): open/close apps, system status, temp cleanup,
startup apps.

Safety model (OWASP LLM06 "excessive agency"): read-only and low-risk actions
run directly. Anything that closes, deletes or changes settings is only
*prepared* here and returned as {"confirm": ...}; the brain holds it and runs
``execute()`` only after the user's next message is a clear yes. Websites the
user didn't name themselves also need a yes, so injected text can't use the
browser to leak data to an attacker's URL.
"""

from __future__ import annotations

import os
import os
import re
import shutil
import subprocess
import time
import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

import psutil

# site key -> when open_website last opened it.
_OPENED: dict[str, float] = {}

_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_BROWSER_NAMES = {"brave": "Brave", "chrome": "Chrome", "msedge": "Edge"}
_BROWSER_EXES = {
    "brave": ("brave.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"),
    "chrome": ("chrome.exe", r"Google\Chrome\Application\chrome.exe"),
    "msedge": ("msedge.exe", r"Microsoft\Edge\Application\msedge.exe"),
}
_MEDIA_HOSTS = {
    "youtube.com",
    "youtu.be",
    "music.youtube.com",
    "hotstar.com",
    "jiohotstar.com",
    "jiocinema.com",
    "spotify.com",
    "open.spotify.com",
    "netflix.com",
    "primevideo.com",
    "sonyliv.com",
    "zee5.com",
    "twitch.tv",
    "soundcloud.com",
    "vimeo.com",
    "dailymotion.com",
    "mxplayer.in",
}
_MEDIA_SITE_ALIASES = {
    "jio hotstar": ("JioHotstar", "https://www.hotstar.com"),
    "jiohotstar": ("JioHotstar", "https://www.hotstar.com"),
    "hotstar": ("JioHotstar", "https://www.hotstar.com"),
    "youtube": ("YouTube", "https://www.youtube.com"),
    "youtube music": ("YouTube Music", "https://music.youtube.com"),
    "jiocinema": ("JioCinema", "https://www.jiocinema.com"),
}
_MEDIA_RE = re.compile(
    r"\b(?:jio\s*hotstar|hotstar|youtube(?:\s+music)?|jiocinema|spotify|netflix|prime\s*video|sonyliv|zee5)\b"
    r"|\b(?:play|watch|stream|listen(?:\s+to)?)\b.*\b(?:song|songs|music|video|videos|movie|movies|show|episode|match|live|reel|track|audio)\b"
    r"|^(?:please\s+)?(?:play|watch|stream)\s+(?!again\b|pause\b|it\b|this\b|that\b)",
    re.I,
)
_QUESTION_RE = re.compile(
    r"^(?:(?:hey|ok|okay)\s+)?(?:(?:soul|ultron)\W+)?(?:(?:can|could|would|will)\s+you\s+|please\s+)*"
    r"(?:(?:what(?:'?s|\b)|why(?:'?s|\b)|how\b|where(?:'?s|\b)|when\b|who(?:'?s|\b)|whom\b|whose\b|which\b|"
    r"explain\b|define\b|describe\b|meaning\s+of\b|difference\s+between\b|"
    r"tell\s+me\s+(?:about|why|what|how|where|when)\b))",
    re.I,
)


def is_question_query(text: str) -> bool:
    """True when the request asks a what/why/how/where/when/explain question."""
    s = (text or "").strip()
    if not s:
        return False
    return bool(_QUESTION_RE.match(s))


_BROWSER_EXE_CACHE: dict[str, str] = {}


def _browser_exe(browser: str) -> str | None:
    """Locate Brave, Chrome, or Edge executable on Windows."""
    if (cached := _BROWSER_EXE_CACHE.get(browser)) and Path(cached).is_file():
        return cached
    info = _BROWSER_EXES.get(browser)
    if not info:
        return None
    exe_name, rel_path = info
    if found := shutil.which(exe_name):
        _BROWSER_EXE_CACHE[browser] = found
        return found
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root:
            cand = Path(root) / rel_path
            if cand.is_file():
                _BROWSER_EXE_CACHE[browser] = str(cand)
                return str(cand)
    if os.name == "nt":
        import winreg

        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(
                    hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}"
                ) as k:
                    val, _ = winreg.QueryValueEx(k, "")
                    val = str(val).strip('"')
                    if val and Path(val).is_file():
                        _BROWSER_EXE_CACHE[browser] = val
                        return val
            except OSError:
                pass
    return None


def _open_in_browser(browser: str | None, url: str) -> None:
    """Launch *url* in the requested browser ('brave'/'chrome'/'msedge'), or default."""
    if browser and (exe := _browser_exe(browser)):
        subprocess.Popen([exe, url], creationflags=_NOWIN)  # noqa: S603
        return
    webbrowser.open(url)


def preferred_browser(url_or_search: str = "", said: str = "") -> str | None:
    """Route entertainment/media/JioHotstar to Brave and web questions to Chrome."""
    text = f"{said} {url_or_search}".strip()
    if re.search(r"\bbrave\b", said, re.I):
        return "brave"
    if re.search(r"\bchrome\b", said, re.I):
        return "chrome"
    if re.search(r"\bedge\b", said, re.I):
        return "msedge"
    raw = url_or_search.strip()
    if raw:
        candidate = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
        host = (urlparse(candidate).hostname or "").lower().removeprefix("www.")
        if host in _MEDIA_HOSTS or any(host.endswith(f".{h}") for h in _MEDIA_HOSTS):
            return "brave"
    if _MEDIA_RE.search(text):
        return "brave"
    if is_question_query(said) or is_question_query(url_or_search):
        return "chrome"
    return None


def _running(app: str) -> int | None:
    try:
        from ultron.server.desktop_control import app_window
    except Exception:  # not on Windows
        return None
    return app_window(app)


def _switch_to_tab(site: str) -> bool:
    try:
        from ultron.server.desktop_control import switch_to_tab
    except Exception:  # not on Windows
        return False
    return switch_to_tab(site)


def _showing(site: str) -> bool:
    """A window of the user's (not Ultron's) already shows this site, e.g. "GitHub - Edge"."""
    try:
        from ultron.server.desktop_control import _HWNDS, _find_hwnd
    except Exception:  # not on Windows
        return False
    name = site.split(".")[0]
    _HWNDS.pop(name, None)  # the tab may have changed since: look again
    return len(name) > 2 and _find_hwnd(name, name) is not None


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "open_app",
            "description": "Open/launch a Windows app, Store/UWP app, Settings page, streaming site (JioHotstar, YouTube), or standard user folder by name (e.g. Camera, Brave, Chrome, Edge, JioHotstar, Notepad, Calculator, Downloads).",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_website",
            "description": (
                "Open a website or web search in the right browser: Brave for songs, videos, YouTube, JioHotstar, and "
                "streaming; Google Chrome for what/why/how/where/when/explain questions and web lookups. To read or click "
                "on that page afterwards, use desktop_elements and desktop_click with the opened browser app ('Brave', "
                "'Chrome', or 'Edge'). Never call this again for a site already open."
            ),
            "parameters": {
                "type": "object",
                "properties": {"url_or_search": {"type": "string"}},
                "required": ["url_or_search"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "system_status",
            "description": "Current CPU, RAM and disk usage plus the apps using the most memory/CPU.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "close_app",
            "description": "Close a running app by name (asks the user to confirm first; unsaved work may be lost).",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "clean_temp_files",
            "description": "Free disk space by deleting temporary files older than a day (shows the size and asks the user to confirm first).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "empty_recycle_bin",
            "description": "Check or permanently empty the Windows Recycle Bin (asks the user to confirm first before emptying; set check_only=true just to inspect item count and size).",
            "parameters": {
                "type": "object",
                "properties": {"check_only": {"type": "boolean"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "flush_dns",
            "description": "Flush the Windows DNS resolver cache (ipconfig /flushdns). Reports honestly if administrator rights are required.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "clear_clipboard",
            "description": "Clear the Windows clipboard contents (asks the user to confirm first if it is not empty).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "startup_apps",
            "description": "List apps that start automatically with Windows and whether each is enabled.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_startup_app",
            "description": "Enable or disable an app starting with Windows (asks the user to confirm first).",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "enabled": {"type": "boolean"},
                },
                "required": ["name", "enabled"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_location",
            "description": "Get the user's current approximate location (city, region, country, timezone, and Windows location access status) when they ask.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_path",
            "description": "Open any local file or folder by path (e.g. 'Downloads\\notes.pdf', 'D:\\Work', or 'C:\\Users\\...'). Programs/scripts ask confirmation first.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_terminal",
            "description": "Run a PowerShell or CMD terminal command when the user asks. Safe read-only commands run immediately; modifying or shell commands ask confirmation first.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "shell": {"type": "string", "enum": ["powershell", "cmd"]},
                },
                "required": ["command"],
            },
        },
    },
]
NAMES = {t["function"]["name"] for t in TOOLS}

# Never offered for closing: killing these breaks Windows or Ultron itself.
_PROTECTED = {
    "system",
    "registry",
    "smss",
    "csrss",
    "wininit",
    "winlogon",
    "services",
    "lsass",
    "svchost",
    "dwm",
    "explorer",
    "fontdrvhost",
    "sihost",
    "ctfmon",
    "conhost",
    "audiodg",
    "memory compression",
    "python",
    "pythonw",
    "node",
    "uv",
    "ollama",
    "ollama app",
    "llama-server",
    "ultron",
    "msmpeng",
}

_ALIASES = {
    "brave": "brave",
    "brave browser": "brave",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "notepad": "notepad",
    "calculator": "calc",
    "calc": "calc",
    "camera": "microsoft.windows.camera:",
    "webcam": "microsoft.windows.camera:",
    "photos": "ms-photos:",
    "clock": "ms-clock:",
    "alarm": "ms-clock:",
    "alarms": "ms-clock:",
    "timer": "ms-clock:",
    "store": "ms-windows-store:",
    "microsoft store": "ms-windows-store:",
    "snipping tool": "ms-screenclip:",
    "snip": "ms-screenclip:",
    "screenshot": "ms-screenclip:",
    "weather": "bingweather:",
    "paint": "mspaint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "files": "explorer",
    "settings": "ms-settings:",
    "bluetooth": "ms-settings:bluetooth",
    "bluetooth settings": "ms-settings:bluetooth",
    "wifi": "ms-settings:network-wifi",
    "wi-fi": "ms-settings:network-wifi",
    "wifi settings": "ms-settings:network-wifi",
    "wi-fi settings": "ms-settings:network-wifi",
    "display settings": "ms-settings:display",
    "sound settings": "ms-settings:sound",
    "battery settings": "ms-settings:batterysaver",
    "windows update": "ms-settings:windowsupdate",
    "location": "ms-settings:privacy-location",
    "location settings": "ms-settings:privacy-location",
    "location access": "ms-settings:privacy-location",
    "location privacy": "ms-settings:privacy-location",
    "privacy": "ms-settings:privacy",
    "privacy settings": "ms-settings:privacy",
    "permissions": "ms-settings:privacy",
    "app permissions": "ms-settings:privacy",
    "camera settings": "ms-settings:privacy-webcam",
    "camera access": "ms-settings:privacy-webcam",
    "camera privacy": "ms-settings:privacy-webcam",
    "microphone settings": "ms-settings:privacy-microphone",
    "microphone access": "ms-settings:privacy-microphone",
    "microphone privacy": "ms-settings:privacy-microphone",
    "mic settings": "ms-settings:privacy-microphone",
    "mic access": "ms-settings:privacy-microphone",
    "mic privacy": "ms-settings:privacy-microphone",
    "file settings": ("control.exe", "folders"),
    "folder settings": ("control.exe", "folders"),
    "folder options": ("control.exe", "folders"),
    "file explorer settings": ("control.exe", "folders"),
    "file explorer options": ("control.exe", "folders"),
    "file access": "ms-settings:privacy-broadfilesystemaccess",
    "file system access": "ms-settings:privacy-broadfilesystemaccess",
    "file system privacy": "ms-settings:privacy-broadfilesystemaccess",
    "documents access": "ms-settings:privacy-documents",
    "downloads access": "ms-settings:privacy-downloads",
    "pictures access": "ms-settings:privacy-pictures",
    "storage": "ms-settings:storagesense",
    "storage settings": "ms-settings:storagesense",
    "notifications": "ms-settings:notifications",
    "notification settings": "ms-settings:notifications",
    "apps settings": "ms-settings:appsfeatures",
    "installed apps": "ms-settings:appsfeatures",
    "default apps": "ms-settings:defaultapps",
    "default browser": "ms-settings:defaultapps",
    "network settings": "ms-settings:network-status",
    "internet settings": "ms-settings:network-status",
    "time settings": "ms-settings:dateandtime",
    "date and time settings": "ms-settings:dateandtime",
    "task manager": "taskmgr",
    "terminal": "wt",
    "cmd": "cmd",
    "command prompt": "cmd",
    "powershell": "powershell",
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "control panel": "control",
    "recycle bin": "shell:RecycleBinFolder",
    "trash": "shell:RecycleBinFolder",
}

_USER_FOLDERS = {
    "downloads": "Downloads",
    "documents": "Documents",
    "pictures": "Pictures",
    "videos": "Videos",
    "music": "Music",
    "desktop": "Desktop",
}

_START_APPS_TTL_S = 300.0
_START_APPS_CACHE: tuple[float, dict[str, tuple[str, str]]] | None = None
_SHORTCUTS_CACHE: tuple[float, dict[str, Path]] | None = None


# -- helpers -------------------------------------------------------------------


def _app_candidates(target: str) -> list[str]:
    """Normalized lookup keys for an app or system utility name."""
    base = re.sub(
        r"^(?:the|my)\s+|\s+(?:browser|app|application|program|folder)$",
        "",
        target.lower().strip(),
    ).strip()
    if not base:
        return []
    candidates = [base]
    stripped = re.sub(r"^(?:windows|pc)\s+", "", base).strip()
    if stripped and stripped != base:
        candidates.append(stripped)
    return candidates


def _start_apps() -> dict[str, tuple[str, str]]:
    """Windows Start Apps (Store/UWP + desktop entries) via Shell.Application, cached."""
    global _START_APPS_CACHE
    if os.name != "nt":
        return {}
    now = time.monotonic()
    if _START_APPS_CACHE is not None and now - _START_APPS_CACHE[0] < _START_APPS_TTL_S:
        return _START_APPS_CACHE[1]
    found: dict[str, tuple[str, str]] = {}
    coinit = False
    try:
        import comtypes
        import comtypes.client

        comtypes.CoInitialize()
        coinit = True
        shell = comtypes.client.CreateObject("Shell.Application")
        folder = shell.NameSpace("shell:AppsFolder")
        if folder is not None:
            for item in folder.Items():
                app_name = (getattr(item, "Name", None) or "").strip()
                app_id = (getattr(item, "Path", None) or "").strip()
                if app_name and app_id:
                    found.setdefault(app_name.lower(), (app_name, app_id))
    except Exception:
        return {}
    finally:
        if coinit:
            try:
                import comtypes

                comtypes.CoUninitialize()
            except Exception:
                pass
    _START_APPS_CACHE = (now, found)
    return found


def can_open_instantly(name: str) -> bool:
    """True when *name* maps directly to a known alias, folder, Start Menu shortcut, or Start App."""
    candidates = _app_candidates(name)
    if not candidates or any(c in {"mail", "email", "gmail", "inbox"} for c in candidates):
        return False
    if any(
        c in _ALIASES or c in _MEDIA_SITE_ALIASES or c in _USER_FOLDERS
        for c in candidates
    ):
        return True
    lnks = _start_menu_shortcuts()
    apps = _start_apps()
    return any(c in lnks or c in apps for c in candidates)


def _start_menu_shortcuts() -> dict[str, Path]:
    global _SHORTCUTS_CACHE
    now = time.monotonic()
    if _SHORTCUTS_CACHE is not None and now - _SHORTCUTS_CACHE[0] < _START_APPS_TTL_S:
        return _SHORTCUTS_CACHE[1]
    roots = [
        Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        / r"Microsoft\Windows\Start Menu\Programs",
        Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
    ]
    found: dict[str, Path] = {}
    for root in roots:
        try:
            if root.exists():
                for lnk in root.rglob("*.lnk"):
                    found.setdefault(lnk.stem.lower(), lnk)
        except OSError:
            pass
    _SHORTCUTS_CACHE = (now, found)
    return found


def _match_processes(name: str) -> list[psutil.Process]:
    """Running user apps whose exe or friendly name matches *name*."""
    from ultron.server.app_tracker import _NAMES

    candidates = _app_candidates(name) or [name.lower().strip().removesuffix(".exe")]
    want = candidates[-1].removesuffix(".exe")
    exe_targets = {k for k, v in _NAMES.items() if want in v.lower() or want == k}
    for c in candidates:
        alias = _ALIASES.get(c, c)
        if not alias.endswith(":"):
            exe_targets.add(alias)
    procs = []
    for p in psutil.process_iter(["name", "username"]):
        exe = (p.info["name"] or "").lower().removesuffix(".exe")
        if exe in _PROTECTED or not p.info.get("username"):
            continue
        if exe in exe_targets or (len(want) >= 4 and want in exe):
            procs.append(p)
    return procs


def _dir_size(path: Path, older_than: float) -> tuple[int, int]:
    size = count = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                st = os.stat(os.path.join(root, f))
                if st.st_mtime < older_than:
                    size += st.st_size
                    count += 1
            except OSError:
                pass
    return size, count


def _fmt_bytes(num_bytes: int) -> str:
    if num_bytes >= 2**30:
        return f"{num_bytes / 2**30:.1f} GB"
    if num_bytes >= 2**20:
        return f"{num_bytes / 2**20:.1f} MB"
    if num_bytes >= 2**10:
        return f"{num_bytes / 2**10:.0f} KB"
    return f"{max(0, num_bytes)} B"


def _query_recycle_bin() -> tuple[int, int, int]:
    """Return (hresult, item_count, size_bytes) for the Windows Recycle Bin."""
    import ctypes
    from ctypes import wintypes

    class _SHQUERYRBINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("i64Size", ctypes.c_int64),
            ("i64NumItems", ctypes.c_int64),
        ]

    info = _SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    hr = int(ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)))
    return hr, int(info.i64NumItems), int(info.i64Size)


def _empty_recycle_bin_win() -> int:
    """Empty the Windows Recycle Bin silently (confirm was already given)."""
    import ctypes

    # SHERB_NOCONFIRMATION (1) | SHERB_NOPROGRESSUI (2) | SHERB_NOSOUND (4)
    return int(ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7))


def _clipboard_format_count() -> int:
    import ctypes

    return int(ctypes.windll.user32.CountClipboardFormats())


def _clear_clipboard_win() -> bool:
    import ctypes

    u32 = ctypes.windll.user32
    if not u32.OpenClipboard(None):
        return False
    try:
        return bool(u32.EmptyClipboard())
    finally:
        u32.CloseClipboard()


def _temp_dirs() -> list[Path]:
    dirs = [Path(os.environ.get("TEMP", "")), Path(r"C:\Windows\Temp")]
    return [d for d in dict.fromkeys(dirs) if str(d) and d.exists()]


_RUN_KEYS = [
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run"),
]
_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def _startup_entries() -> list[dict[str, Any]]:
    import winreg

    out = []
    for hive_name, key in _RUN_KEYS:
        hive = (
            winreg.HKEY_CURRENT_USER
            if hive_name == "HKCU"
            else winreg.HKEY_LOCAL_MACHINE
        )
        try:
            with winreg.OpenKey(hive, key) as k:
                i = 0
                while True:
                    try:
                        name, _cmd, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    i += 1
                    enabled = True
                    try:  # Task Manager's on/off flag: first byte 0x03 = disabled
                        with winreg.OpenKey(hive, _APPROVED) as a:
                            enabled = winreg.QueryValueEx(a, name)[0][0] != 3
                    except OSError:
                        pass
                    out.append({"name": name, "enabled": enabled, "scope": hive_name})
        except OSError:
            pass
    return out


# -- tools (called by the brain) ------------------------------------------------


_SAFE_TERMINAL_CMDS = re.compile(
    r"^(?:"
    r"pwd|whoami|hostname|ver|ipconfig(?:\s+/(?:all|flushdns|displaydns))?|getmac|systeminfo|tasklist|"
    r"ping(?:\s+-n\s+[1-4])?\s+[a-z0-9.-]+|"
    r"dir|ls|where(?:\.exe)?|date|time|get-date|get-location|soul\s+status|"
    r"python(?:3)?\s+(?:--version|-V)|node\s+(?:--version|-v)|uv\s+--version|ollama\s+list|"
    r"git\s+(?:status|branch|log(?:\s+-[n\d]+|\s+--oneline)*|diff(?:\s+--stat)?)|"
    r"get-childitem(?:\s+[^;|&><`$]+)?|get-process(?:\s+[^;|&><`$]+)?|get-service(?:\s+[^;|&><`$]+)?|"
    r"get-volume(?:\s+[^;|&><`$]+)?|get-netipaddress(?:\s+[^;|&><`$]+)?"
    r")$",
    re.I,
)


_BLOCKED_TERMINAL = re.compile(
    r"\b(?:format|diskpart|bcdedit|sfc|dism|cipher|takeown|icacls|cacls|"
    r"net\s+(?:user|localgroup|share|accounts)|netsh|reg(?:\.exe)?\b|regedit|"
    r"set-executionpolicy|start-process\b.*-verb\s+runas|runas|"
    r"shutdown|stop-computer|restart-computer|clear-disk|remove-partition|"
    r"sc(?:\.exe)?\s+(?:delete|config|stop)|invoke-expression|iex|"
    r"powershell(?:\.exe)?\s+.*-enc(?:odedcommand)?|"
    r"(?:rm|rmdir|del|erase|rd|remove-item)\b.*(?:/s\b|-recurse\b|-force\b|\*))",
    re.I,
)
_BLOCKED_PATH_PARTS = {
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "system32",
    "syswow64",
    "appdata",
    ".openjarvis",
    ".ssh",
    ".aws",
    ".gnupg",
    ".kube",
    "$recycle.bin",
    "system volume information",
    "recovery",
}


def _is_safe_readonly_cmd(cmd: str) -> bool:
    s = (cmd or "").strip()
    if not s or len(s) > 220 or re.search(r"[|&;><`$\n\r]", s) or _BLOCKED_TERMINAL.search(s):
        return False
    return bool(_SAFE_TERMINAL_CMDS.fullmatch(s))


def _is_allowed_user_path(p: Path) -> bool:
    try:
        rp = p.resolve()
    except OSError:
        return False
    home = Path.home().resolve()
    cwd = Path.cwd().resolve()
    if rp == home or home in rp.parents:
        rel_parts = {part.lower() for part in rp.relative_to(home).parts}
        return not bool(rel_parts & _BLOCKED_PATH_PARTS)
    if rp == cwd or cwd in rp.parents:
        rel_parts = {part.lower() for part in rp.relative_to(cwd).parts}
        return not bool(rel_parts & _BLOCKED_PATH_PARTS)
    low_parts = {part.lower() for part in rp.parts}
    if low_parts & _BLOCKED_PATH_PARTS:
        return False
    # Also allow non-OS secondary user drives (e.g. D:\Projects), never C:\ system roots.
    sys_drive = os.environ.get("SystemDrive", "C:").rstrip("\\/").lower()
    return rp.drive.lower() != sys_drive


def _windows_location_enabled() -> bool | None:
    if os.name != "nt":
        return None
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
        ) as k:
            val, _ = winreg.QueryValueEx(k, "Value")
            return str(val).strip().lower() == "allow"
    except OSError:
        return None


def _windows_coords() -> tuple[float, float] | None:
    """Query Windows' native Location sensor when enabled (returns (lat, lon) or None)."""
    if os.name != "nt" or _windows_location_enabled() is False:
        return None
    ps = (
        "Add-Type -AssemblyName System.Device; "
        "$w = New-Object System.Device.Location.GeoCoordinateWatcher; "
        "$null = $w.TryStart($false, [TimeSpan]::FromMilliseconds(2200)); "
        "for ($i = 0; $i -lt 15; $i++) { "
        "if (-not $w.Position.Location.IsUnknown) { break }; "
        "Start-Sleep -Milliseconds 120 }; "
        "if (-not $w.Position.Location.IsUnknown) { "
        "Write-Output ($w.Position.Location.Latitude.ToString([Globalization.CultureInfo]::InvariantCulture) "
        "+ ',' + $w.Position.Location.Longitude.ToString([Globalization.CultureInfo]::InvariantCulture)) }; "
        "$w.Dispose()"
    )
    try:
        res = subprocess.run(  # noqa: S603
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        raw = (res.stdout or "").strip()
        if "," in raw:
            lat_s, lon_s = raw.split(",", 1)
            return float(lat_s), float(lon_s)
    except Exception:
        pass
    return None


def _reverse_geocode(lat: float, lon: float) -> dict[str, str]:
    import httpx

    try:
        data = httpx.get(
            "https://api.bigdatacloud.net/data/reverse-geocode-client",
            params={"latitude": lat, "longitude": lon, "localityLanguage": "en"},
            timeout=4,
        ).json()
        out = {}
        city = data.get("city") or data.get("locality")
        if city:
            out["city"] = str(city)
        if data.get("principalSubdivision"):
            out["region"] = str(data["principalSubdivision"])
        if data.get("countryCode") or data.get("countryName"):
            out["country"] = str(data.get("countryCode") or data.get("countryName"))
        return out
    except Exception:
        return {}


def _ip_location() -> dict[str, str]:
    import httpx

    for url, kind in (
        ("https://ipinfo.io/json", "ipinfo"),
        ("https://ipwho.is/", "ipwho"),
        ("http://ip-api.com/json", "ipapi"),
    ):
        try:
            data = httpx.get(url, timeout=3.5).json()
            if not isinstance(data, dict):
                continue
            if kind == "ipinfo" and data.get("city"):
                out = {
                    k if k != "loc" else "coordinates": str(data[k])
                    for k in ("city", "region", "country", "loc")
                    if data.get(k)
                }
                if out:
                    return out
            elif kind == "ipwho" and data.get("success") and data.get("city"):
                out = {
                    "city": str(data["city"]),
                    "region": str(data.get("region") or ""),
                    "country": str(data.get("country_code") or data.get("country") or ""),
                }
                if data.get("latitude") and data.get("longitude"):
                    out["coordinates"] = f"{data['latitude']},{data['longitude']}"
                return {k: v for k, v in out.items() if v}
            elif kind == "ipapi" and data.get("status") == "success" and data.get("city"):
                out = {
                    "city": str(data["city"]),
                    "region": str(data.get("regionName") or data.get("region") or ""),
                    "country": str(data.get("countryCode") or data.get("country") or ""),
                }
                if data.get("lat") and data.get("lon"):
                    out["coordinates"] = f"{data['lat']},{data['lon']}"
                return {k: v for k, v in out.items() if v}
        except Exception:
            continue
    return {}


def _get_location() -> dict[str, Any]:
    info: dict[str, Any] = {
        "timezone": time.tzname[time.daylight] if time.daylight else time.tzname[0],
        "windows_location_access": (
            {True: "enabled", False: "disabled", None: "unknown"}[_windows_location_enabled()]
        ),
    }
    coords = _windows_coords()
    if coords is not None:
        lat, lon = coords
        info["coordinates"] = f"{lat:.5f},{lon:.5f}"
        info["source"] = "windows_location"
        info.update(_reverse_geocode(lat, lon))
    if not info.get("city"):
        ip_info = _ip_location()
        for k, v in ip_info.items():
            info.setdefault(k, v)
        if ip_info and "source" not in info:
            info["source"] = "network_ip"
    if not info.get("city") and not info.get("coordinates"):
        info["note"] = "Could not reach network geolocation; check internet connection."
    if info["windows_location_access"] == "disabled":
        info["hint"] = "Windows Location permission is off; say 'open location settings' to turn it on."
    return info


def _resolve_user_path(raw: str) -> Path | None:
    cleaned = os.path.expandvars(raw.strip().strip("\"'"))
    if not cleaned:
        return None
    p = Path(cleaned).expanduser()
    if p.is_absolute():
        return p if p.exists() else None
    home = Path.home()
    candidates = [home / p, Path.cwd() / p, *(od / p for od in home.glob("OneDrive*"))]
    return next((c for c in candidates if c.exists()), None)


def _run_shell(command: str, shell: str = "powershell") -> str:
    sh = "cmd" if shell.lower().strip() == "cmd" else "powershell"
    argv = (
        ["cmd.exe", "/c", command]
        if sh == "cmd"
        else ["powershell", "-NoProfile", "-Command", command]
    )
    res = subprocess.run(  # noqa: S603 -- gated by safe read-only allowlist or user confirm
        argv,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        creationflags=_NOWIN,
    )
    out = ((res.stdout or "") + ("\n" + res.stderr if res.stderr else "")).strip()
    if len(out) > 2500:
        out = out[:2500] + "\n..."
    if res.returncode != 0:
        return (
            f"Command failed (exit {res.returncode}): {out}"
            if out
            else f"Command failed (exit {res.returncode})."
        )
    return out or "Done (exit 0)."


def run(name: str, args: dict[str, Any], said: str) -> Any:
    """Run a tool. Returns a result, or {"confirm": text, "action": ..., "args": ...}."""
    if name == "open_app":
        target = str(args.get("name", "")).strip()
        candidates = _app_candidates(target)
        # Already open? Bring it forward rather than start one more copy each time.
        if not re.search(r"\bnew\b|\banother\b", said, re.I):
            for key in candidates:
                if hwnd := _running(key):
                    from ultron.server.desktop_control import focus

                    focus(hwnd)
                    return f"{target} was already open; I brought it to the front."
        for key in candidates:
            if site := _MEDIA_SITE_ALIASES.get(key):
                display_name, url = site
                host = (urlparse(url).hostname or "").lower().removeprefix("www.")
                if not re.search(r"\bnew\b|\banother\b", said, re.I) and _switch_to_tab(host):
                    return f"{display_name} was already open; I switched to its tab."
                _open_in_browser("brave", url)
                _OPENED[host] = time.monotonic()
                return f"Opened {display_name} in Brave."
        for key in candidates:
            if key in _ALIASES:
                val = _ALIASES[key]
                if isinstance(val, (tuple, list)):
                    subprocess.Popen(list(val), creationflags=_NOWIN)  # noqa: S603
                else:
                    target_launch = _browser_exe(val) if val in _BROWSER_EXES else None
                    os.startfile(target_launch or val)  # noqa: S606 -- fixed allow-list target
                return f"Opened {target}."
        for key in candidates:
            if folder := _USER_FOLDERS.get(key):
                path = Path.home() / folder
                if path.exists():
                    os.startfile(str(path))  # noqa: S606 -- standard user folder
                    return f"Opened {folder}."
        lnks = _start_menu_shortcuts()
        for key in candidates:
            hit = lnks.get(key) or next((p for n, p in lnks.items() if key in n), None)
            if hit:
                os.startfile(str(hit))  # noqa: S606 -- a Start Menu shortcut
                return f"Opened {hit.stem}."
        apps = _start_apps()
        for key in candidates:
            match = apps.get(key) or next(
                (v for n, v in apps.items() if len(key) >= 3 and key in n),
                None,
            )
            if match:
                display_name, app_id = match
                launch_target = (
                    app_id
                    if (":\\" in app_id or "://" in app_id)
                    else f"shell:AppsFolder\\{app_id}"
                )
                os.startfile(launch_target)  # noqa: S606 -- registered Windows Start App
                return f"Opened {display_name}."
        return f"I couldn't find an app called {target} in the Start Menu."

    if name == "open_website":
        raw = str(args.get("url_or_search", "")).strip()[:300]
        if not raw:
            return "Nothing to open."
        browser = preferred_browser(raw, said)
        browser_label = _BROWSER_NAMES.get(browser or "", "the user's browser")
        looks_url = "." in raw.split()[0] and " " not in raw
        if not looks_url:
            key = f"{browser or 'default'}:q:{raw.lower()}"
            if time.monotonic() - _OPENED.get(key, -1e9) < 30:
                return f"Already searched for {raw} in {browser_label}."
            _OPENED[key] = time.monotonic()
            if browser == "brave":
                q = re.sub(
                    r"^(?:(?:open|search)\s+)?(?:(?:play|watch|stream|listen(?:\s+to)?)\s+)?",
                    "",
                    raw,
                    flags=re.I,
                ).strip() or raw
                yt = f"https://www.youtube.com/results?search_query={quote_plus(q)}"
                _open_in_browser("brave", yt)
                return (
                    f"Searching YouTube for {q} in Brave. Use desktop_elements and "
                    "desktop_click with app 'Brave' to play or click on it."
                )
            _open_in_browser(browser, f"https://www.google.com/search?q={quote_plus(raw)}")
            if browser:
                return f"Searching Google for {raw} in {browser_label}."
            return f"Searching Google for {raw}."
        url = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in ("http", "https") or not host:
            return "That isn't a web address I can open."
        base = host.removeprefix("www.")
        is_root = parsed.path in ("", "/") and not parsed.query
        open_key = base if is_root else f"{base}{parsed.path}?{parsed.query}"
        # The site in a tab already (any browser window): switch to it, no new tab.
        # Only for the bare site: "github.com/x/y" may be another page of it.
        if is_root and _switch_to_tab(base):
            return f"{host} was already open; I switched to its tab."
        if time.monotonic() - _OPENED.get(open_key, -1e9) < 180 or (
            is_root and _showing(base)
        ):  # no duplicate tabs
            app_hint = browser_label if browser else "Edge"
            return (
                f"{host} is already open in {app_hint}. Use desktop_elements and "
                f"desktop_click with app '{app_hint}' to read or click on it."
            )
        trusted_media = browser == "brave" and (
            base in _MEDIA_HOSTS or any(base.endswith(f".{h}") for h in _MEDIA_HOSTS)
        )
        if base.split(".")[0] in said.lower() or base in said.lower() or trusted_media:
            _open_in_browser(browser, url)
            _OPENED[open_key] = time.monotonic()
            return f"Opened {host} in {browser_label}." if browser else f"Opened {host}."
        # Not named by the user: could be injected (data exfiltration via URL).
        return {
            "confirm": f"I'd like to open {host}. Say yes to open it, or cancel.",
            "action": "open_url",
            "args": {"url": url, **({"browser": browser} if browser else {})},
        }

    if name == "system_status":
        disk = shutil.disk_usage("C:\\")
        mem = psutil.virtual_memory()
        # ponytail: rank by memory only; timing CPU per process took ~10 s on
        # this laptop. Overall CPU % is still reported.
        heavy: dict[str, float] = {}
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                n = (p.info["name"] or "?").removesuffix(".exe")
                heavy[n] = heavy.get(n, 0.0) + p.info["memory_info"].rss / 2**20
            except (psutil.Error, AttributeError):
                pass
        top = sorted(heavy.items(), key=lambda kv: -kv[1])[:6]
        out = {
            "cpu_pct": psutil.cpu_percent(0.15),
            "ram_used_pct": mem.percent,
            "ram_free_gb": round(mem.available / 2**30, 1),
            "disk_c_free_gb": round(disk.free / 2**30, 1),
            "disk_c_used_pct": round(disk.used / disk.total * 100),
            "top_apps_by_memory": [{"app": n, "ram_mb": round(m)} for n, m in top],
        }
        try:
            bat = psutil.sensors_battery()
        except Exception:
            bat = None
        if bat is not None:
            out["battery_pct"] = round(bat.percent)
            out["plugged_in"] = bool(bat.power_plugged)
        return out

    if name == "close_app":
        target = str(args.get("name", "")).strip()
        procs = _match_processes(target)
        if not procs:
            return f"{target} isn't running (or it's a protected system app I won't close)."
        exe = procs[0].info["name"].removesuffix(".exe")
        return {
            "confirm": f"I'm about to close {exe} ({len(procs)} process{'es' if len(procs) > 1 else ''}). "
            "Unsaved work there may be lost. Say yes to close it, or cancel.",
            "action": "close_app",
            "args": {"name": target},
        }

    if name == "clean_temp_files":
        cutoff = time.time() - 86400
        user_total = user_count = sys_total = sys_count = 0
        sys_temp = Path(r"C:\Windows\Temp").resolve()
        for d in _temp_dirs():
            s, c = _dir_size(d, cutoff)
            if d.resolve() == sys_temp:
                sys_total, sys_count = sys_total + s, sys_count + c
            else:
                user_total, user_count = user_total + s, user_count + c
        total = user_total + sys_total
        count = user_count + sys_count
        if not count:
            return "There are no old temp files to clean."
        note = (
            f" ({sys_count} of those are in Windows\\Temp and may need administrator rights.)"
            if sys_count
            else ""
        )
        return {
            "confirm": f"I found {count} temp file{'s' if count != 1 else ''} older than a day ({_fmt_bytes(total)}).{note} "
            "Say yes to try cleaning them, or cancel.",
            "action": "clean_temp",
            "args": {},
        }

    if name == "empty_recycle_bin":
        if os.name != "nt":
            return "Couldn't access the Recycle Bin: this tool is only supported on Windows."
        try:
            hr, items, size = _query_recycle_bin()
        except Exception as exc:
            return f"Couldn't check the Recycle Bin: {exc}"
        if hr != 0:
            return f"Couldn't check the Recycle Bin (error {hr:#x})."
        if args.get("check_only"):
            if items == 0:
                return "The Recycle Bin is empty."
            return f"The Recycle Bin has {items} item{'s' if items != 1 else ''} ({_fmt_bytes(size)})."
        if items == 0:
            return "The Recycle Bin is already empty."
        return {
            "confirm": f"The Recycle Bin has {items} item{'s' if items != 1 else ''} ({_fmt_bytes(size)}). "
            "Permanently empty it? Say yes to confirm, or cancel.",
            "action": "empty_recycle_bin",
            "args": {},
        }

    if name == "flush_dns":
        if os.name != "nt":
            return "Couldn't flush DNS cache: this tool is only supported on Windows."
        res = _run_shell("ipconfig /flushdns", "cmd")
        if "requires elevation" in res.lower():
            return (
                "Couldn't flush the DNS cache: it needs administrator rights on this PC. "
                "Open Terminal as Administrator and run: ipconfig /flushdns"
            )
        if res.startswith("Command failed"):
            return res
        return "Flushed the DNS cache."

    if name == "clear_clipboard":
        if os.name != "nt":
            return "Couldn't clear the clipboard: this tool is only supported on Windows."
        try:
            if _clipboard_format_count() == 0:
                return "Your clipboard is already empty."
        except Exception as exc:
            return f"Couldn't check the clipboard: {exc}"
        return {
            "confirm": "Clear your clipboard contents? Say yes to clear it, or cancel.",
            "action": "clear_clipboard",
            "args": {},
        }

    if name == "startup_apps":
        return {"startup_apps": _startup_entries()}

    if name == "set_startup_app":
        target = str(args.get("name", "")).strip().lower()
        enable = bool(args.get("enabled"))
        hit = next(
            (e for e in _startup_entries() if target and target in e["name"].lower()),
            None,
        )
        if hit is None:
            return f"No startup app matches {target}."
        if hit["scope"] == "HKLM":
            return f"{hit['name']} is set for all users; changing it needs administrator rights, so use Task Manager > Startup apps."
        verb = "enable" if enable else "disable"
        return {
            "confirm": f"I'm about to {verb} {hit['name']} starting with Windows. Say yes to confirm, or cancel.",
            "action": "set_startup",
            "args": {"name": hit["name"], "enabled": enable},
        }

    if name == "get_location":
        if not re.search(
            r"\b(location|where\s*(?:am|im|'?m|i\s+am)\s*i?|my\s+(?:city|place)|(?:current|present)\s+(?:city|place)|"
            r"(?:track|find|locate)\s+(?:my\s+)?(?:location|me|place)|near me|around me|here|gps|coordinates|timezone|weather)\b",
            said or "",
            re.I,
        ):
            return "Only check location when the user asks."
        return _get_location()

    if name == "open_path":
        from ultron.server import assistant_tools as at

        raw_path = str(args.get("path", "")).strip()
        p = _resolve_user_path(raw_path)
        if p is None:
            return f"I couldn't find '{raw_path}'."
        if not _is_allowed_user_path(p) or at._SECRET_FILE.search(p.name):
            return (
                "To keep your PC safe, I only open your personal files and folders — "
                "I don't open system, program, or private credential folders."
            )
        if p.is_file() and p.suffix.lower() in at._RISKY_EXT:
            return {
                "confirm": f"{p.name} is a program or script, so opening it runs it. Say yes if you want me to open it, or cancel.",
                "action": "open_path",
                "args": {"path": str(p)},
            }
        os.startfile(str(p))  # noqa: S606 -- resolved existing user file/folder
        return f"Opened {p.name or str(p)}."

    if name == "run_terminal":
        cmd = str(args.get("command", "")).strip()
        shell = str(args.get("shell", "powershell") or "powershell").lower().strip()
        if shell not in ("powershell", "cmd"):
            shell = "powershell"
        if not cmd:
            return "Nothing to run in terminal."
        if not re.search(
            r"\b(terminal|cmd|powershell|command|shell|run|execute|check|list|git|ip|dns|flush|"
            r"status|python|node|directory|folder|disk|storage|processes|services|version|"
            r"clean|clear|empty|recycle|bin|trash|cache|temp|network|ping|startup|ram|memory|cpu|battery)\b",
            said or "",
            re.I,
        ):
            return "Only run terminal commands when the user asks."
        if _BLOCKED_TERMINAL.search(cmd) or re.search(
            r"(?:c:\\windows|c:\\program files|\bhklm:|\bhkcu:)", cmd, re.I
        ):
            return "I won't run major system, admin, registry, or bulk-delete commands to keep your PC safe."
        if _is_safe_readonly_cmd(cmd):
            return _run_shell(cmd, shell)
        return {
            "confirm": f"I'm about to run `{cmd}` in {shell}. Say yes if you want me to run it, or cancel.",
            "action": "run_terminal",
            "args": {"command": cmd, "shell": shell},
        }

    return f"Unknown PC tool {name}"


def execute(action: str, args: dict[str, Any]) -> str:
    """Run a user-approved action prepared by run()."""
    if action == "open_url":
        _open_in_browser(args.get("browser"), args["url"])
        return f"Opened {urlparse(args['url']).hostname}."

    if action == "close_app":
        procs = _match_processes(args["name"])
        for p in procs:
            try:
                p.terminate()
            except psutil.Error:
                pass
        _gone, alive = psutil.wait_procs(procs, timeout=5)
        return (
            f"Closed {args['name']}."
            if not alive
            else f"Asked {args['name']} to close; {len(alive)} process(es) are still running."
        )

    if action == "clean_temp":
        cutoff = time.time() - 86400
        freed = deleted = skipped = 0
        for d in _temp_dirs():
            for root, _dirs, files in os.walk(d):
                for f in files:
                    path = os.path.join(root, f)
                    try:
                        st = os.stat(path)
                        if st.st_mtime < cutoff:
                            os.remove(path)
                            freed += st.st_size
                            deleted += 1
                    except OSError:
                        skipped += 1  # in use or protected: count honestly
        if deleted == 0 and skipped > 0:
            return (
                f"Couldn't delete those {skipped} temp file{'s' if skipped != 1 else ''} — "
                "they are in use or need administrator access."
            )
        if deleted == 0:
            return "No old temp files needed cleaning."
        msg = f"Deleted {deleted} temp file{'s' if deleted != 1 else ''} and freed {_fmt_bytes(freed)}."
        if skipped:
            msg += f" Skipped {skipped} file{'s' if skipped != 1 else ''} in use or protected."
        return msg

    if action == "empty_recycle_bin":
        if os.name != "nt":
            return "Couldn't empty the Recycle Bin: this tool is only supported on Windows."
        try:
            hr_before, items_before, size_before = _query_recycle_bin()
        except Exception as exc:
            return f"Couldn't inspect the Recycle Bin: {exc}"
        if hr_before != 0:
            return f"Couldn't inspect the Recycle Bin (error {hr_before:#x})."
        if items_before == 0:
            return "The Recycle Bin is already empty."
        hr = _empty_recycle_bin_win()
        try:
            hr_after, items_after, _size_after = _query_recycle_bin()
        except Exception:
            hr_after, items_after = -1, -1
        if hr_after == 0 and items_after == 0:
            return (
                f"Emptied the Recycle Bin ({items_before} item{'s' if items_before != 1 else ''}, "
                f"{_fmt_bytes(size_before)} freed)."
            )
        if items_after > 0:
            return (
                f"Couldn't empty the Recycle Bin completely ({items_after} item{'s' if items_after != 1 else ''} remain"
                + (f", error {hr:#x})." if hr else ").")
            )
        return (
            f"Couldn't verify the Recycle Bin was emptied (error {hr:#x})."
            if hr
            else "Couldn't verify the Recycle Bin was emptied."
        )

    if action == "clear_clipboard":
        if os.name != "nt":
            return "Couldn't clear the clipboard: this tool is only supported on Windows."
        try:
            ok = _clear_clipboard_win()
            empty_now = _clipboard_format_count() == 0
        except Exception as exc:
            return f"Couldn't clear the clipboard: {exc}"
        if not ok or not empty_now:
            return "Couldn't clear the clipboard right now."
        return "Cleared your clipboard."

    if action == "set_startup":
        import winreg

        flag = (b"\x02" if args["enabled"] else b"\x03") + b"\x00" * 11
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _APPROVED) as k:
            winreg.SetValueEx(k, args["name"], 0, winreg.REG_BINARY, flag)
        return f"{args['name']} will {'now' if args['enabled'] else 'no longer'} start with Windows."

    if action == "open_path":
        os.startfile(args["path"])  # noqa: S606 -- approved by the user
        return f"Opened {Path(args['path']).name}."

    if action == "run_terminal":
        return _run_shell(args["command"], args.get("shell", "powershell"))

    return f"Unknown action {action}"


if __name__ == "__main__":  # read-only self-check
    import json

    print(json.dumps(run("system_status", {}, ""), indent=1)[:600])
    print(run("startup_apps", {}, ""))
    print(
        "chrome procs:",
        len(_match_processes("chrome")),
        "| explorer protected:",
        _match_processes("explorer") == [],
    )
    print(
        "unnamed site:",
        run(
            "open_website", {"url_or_search": "evil.example/steal?x=1"}, "open my mail"
        )["action"],
    )
