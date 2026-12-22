"""Soul terminal interface: fast CLI command runner, chat REPL, and console desktop mode."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any

import httpx

from ultron.core.paths import get_config_dir

EVENT_MARK = "\x1e"
_HTTP = httpx.Client(timeout=180)
_HELP = """Soul Terminal commands:
  soul                     Start interactive Soul prompt (You>)
  soul <prompt>            Run any Soul command or question directly
  soul desktop [--open]    Run the full Soul desktop service in this terminal (--restart to take over)
  soul status              Check running services, model latency, and companion
  soul location            Show approximate city, timezone, and Windows location permission status
  soul access [area]       Open Windows permissions/settings (location, files, file-settings, camera, mic, privacy)
  soul open [path|app]     Open Soul HUD, or a local file/folder/settings page directly
  soul companion [name]    View or switch companion (piko, miso, mochi, kiki, orb)
  soul --voice ...         Speak replies aloud in terminal chat/one-shot mode

In interactive mode:
  /status  /location  /access [area]  /companion <name>  /voice  /open [target]  /desktop  /clear  /help  exit
"""
_ACCESS_TARGETS = {
    "": "privacy settings",
    "privacy": "privacy settings",
    "location": "location settings",
    "files": "file system access",
    "file": "file settings",
    "file-settings": "file settings",
    "folders": "folder options",
    "camera": "camera access",
    "mic": "microphone access",
    "microphone": "microphone access",
    "documents": "documents access",
    "downloads": "downloads access",
    "pictures": "pictures access",
    "storage": "storage settings",
    "apps": "apps settings",
    "notifications": "notification settings",
}


def _home_dir() -> Path:
    return get_config_dir()


def _api_base() -> str:
    env_port = os.environ.get("ULTRON_API_PORT", "").strip()
    if env_port.isdigit():
        return f"http://127.0.0.1:{env_port}"
    srv = _home_dir() / "server.json"
    try:
        data = json.loads(srv.read_text(encoding="utf-8"))
        host = data.get("host") or "127.0.0.1"
        port = int(data.get("port") or 8000)
        return f"http://{host}:{port}"
    except (OSError, ValueError, TypeError):
        return "http://127.0.0.1:8000"


def _hud_port() -> int:
    env_port = os.environ.get("ULTRON_HUD_PORT", "").strip()
    if env_port.isdigit():
        return int(env_port)
    fe = _home_dir() / "frontend.json"
    try:
        return int(json.loads(fe.read_text(encoding="utf-8")).get("port") or 5173)
    except (OSError, ValueError, TypeError):
        return 5173


def _port_open(port: int) -> bool:
    for host in ("127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), timeout=0.4):
                return True
        except OSError:
            pass
    return False


def _server_up(api: str) -> bool:
    try:
        r = _HTTP.get(f"{api}/v1/speech/health", timeout=1.5)
        return r.status_code == 200
    except httpx.HTTPError:
        return False


def parse_stream_events(chunks: Iterable[str]) -> Iterator[tuple[str, Any]]:
    """Split a Soul text+event stream into ('text', str) and ('event', dict) tuples."""
    in_event = False
    buf = ""
    for raw in chunks:
        if not raw:
            continue
        pos = 0
        n = len(raw)
        while pos < n:
            if in_event:
                nl = raw.find("\n", pos)
                if nl == -1:
                    buf += raw[pos:]
                    break
                buf += raw[pos:nl]
                in_event = False
                pos = nl + 1
                try:
                    yield ("event", json.loads(buf))
                except ValueError:
                    pass
                buf = ""
            else:
                idx = raw.find(EVENT_MARK, pos)
                if idx == -1:
                    yield ("text", raw[pos:])
                    break
                if idx > pos:
                    yield ("text", raw[pos:idx])
                in_event = True
                buf = ""
                pos = idx + 1


def _stream_remote(api: str, conv: str, messages: list[dict[str, str]]) -> Iterator[tuple[str, Any]]:
    with _HTTP.stream(
        "POST",
        f"{api}/v1/ultron/reply/stream",
        json={"conversation_id": conv, "messages": messages, "events": True},
        timeout=180,
    ) as r:
        r.raise_for_status()
        yield from parse_stream_events(r.iter_text())


def _stream_local(conv: str, messages: list[dict[str, str]]) -> Iterator[tuple[str, Any]]:
    from ultron import ultron_desktop
    from ultron.server import ultron_brain

    ultron_desktop.load_env()
    for item in ultron_brain.reply_events(conv, messages):
        if isinstance(item, str):
            yield ("text", item)
        elif isinstance(item, dict):
            yield ("event", item)


def ask_soul(
    prompt: str,
    history: list[dict[str, str]] | None = None,
    *,
    conv: str = "terminal",
    api: str | None = None,
    on_text: Callable[[str], None] | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> str:
    """Send *prompt* to Soul (live local server, falling back to in-process Brain)."""
    base = api or _api_base()
    msgs = [*(history or [])[-10:], {"role": "user", "content": prompt}]
    events_iter = (
        _stream_remote(base, conv, msgs)
        if _server_up(base)
        else _stream_local(conv, msgs)
    )
    parts: list[str] = []
    for kind, payload in events_iter:
        if kind == "text":
            parts.append(payload)
            if on_text is not None:
                on_text(payload)
        elif kind == "event" and on_event is not None:
            on_event(payload)
    return "".join(parts).strip()


def _speak_reply(api: str, text: str) -> None:
    if not text:
        return
    try:
        from ultron import ultron_desktop

        ultron_desktop.load_env()
        from ultron import ultron_voice
        import sounddevice as sd

        samples, sr = ultron_voice.synth(text)
        sd.play(samples, sr)
        sd.wait()
    except Exception:
        pass


def show_location() -> str:
    from ultron.server import pc_control, ultron_brain

    data = pc_control.run("get_location", {}, "what is my location")
    return ultron_brain._format_location_reply(
        json.dumps(data) if isinstance(data, dict) else str(data)
    )


def open_access_settings(area: str = "") -> str:
    from ultron.server import pc_control

    key = area.strip().lower()
    target = _ACCESS_TARGETS.get(key)
    if target is None:
        return (
            f"Unknown access area '{area}'. Try: "
            + ", ".join(k for k in _ACCESS_TARGETS if k)
        )
    out = pc_control.run("open_app", {"name": target}, f"open {target}")
    loc_state = pc_control._windows_location_enabled()
    loc_str = {True: "enabled", False: "disabled", None: "unknown"}[loc_state]
    return f"{out} (Windows location permission: {loc_str})"


def open_target(target: str = "") -> str:
    if not target.strip():
        from ultron import ultron_desktop

        ultron_desktop.open_hud()
        return "Opening Soul HUD..."
    from ultron.server import pc_control

    if pc_control._resolve_user_path(target) is not None:
        res = pc_control.run("open_path", {"path": target}, f"open {target}")
        if isinstance(res, dict) and "confirm" in res:
            try:
                ans = input(f"{res['confirm']} (yes/no)> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return "Cancelled."
            if ans in ("y", "yes", "ok", "run"):
                return pc_control.execute(res["action"], res["args"])
            return "Cancelled."
        return str(res)
    return str(pc_control.run("open_app", {"name": target}, f"open {target}"))


def set_companion(target: str) -> str:
    """Switch the floating companion style ('piko', 'miso', 'mochi', 'kiki', 'orb')."""
    from ultron import ultron_desktop

    key = target.strip().lower()
    valid = {*ultron_desktop.COMPANION_STYLES, "orb"}
    if key not in valid:
        names = ", ".join([*ultron_desktop.COMPANION_STYLES, "orb"])
        return f"Unknown companion '{target}'. Choose one of: {names}"
    settings = ultron_desktop.load_settings()
    settings["widget_style"] = key
    settings["widget"] = True
    ultron_desktop.save_settings(settings)
    if key in ultron_desktop.COMPANION_STYLES:
        try:
            pdir = ultron_desktop.PIKO_DIR
            (pdir / "character.txt").write_text(key, encoding="utf-8")
            (pdir / "char.txt").write_text(str(int(time.time() * 1000)), encoding="utf-8")
        except OSError:
            pass
    label = ultron_desktop.COMPANION_STYLES.get(key, "Soul orb")
    return f"Companion set to {label}."


def status_summary() -> str:
    from ultron import ultron_desktop

    api = _api_base()
    s = ultron_desktop.load_settings()
    style = s.get("widget_style", "piko")
    label = ultron_desktop.COMPANION_STYLES.get(style, style)
    hud_port = _hud_port()
    ports = {
        "OmniRoute (20128)": _port_open(20128),
        "Ollama (11434)": _port_open(11434),
        "Soul API": _server_up(api),
        f"HUD ({hud_port})": _port_open(hud_port),
    }
    lines = [
        f"Soul API: {api} ({'online' if ports['Soul API'] else 'offline - runs locally in-process'})",
        f"Companion: {label} (visible={'on' if s.get('widget', True) else 'off'})",
        f"Mic listening: {'on' if s.get('listening', True) else 'off'}",
        "Ports: " + ", ".join(f"{k}={'up' if v else 'down'}" for k, v in ports.items()),
    ]
    if ports["Soul API"]:
        try:
            st = _HTTP.get(f"{api}/v1/ultron/status", timeout=2).json()
            if st.get("model"):
                lines.append(f"Model: {st['model']} ({st.get('ms', 0)} ms)")
        except (httpx.HTTPError, ValueError):
            pass
    return "\n".join(lines)


def _stop_running_desktop() -> None:
    import psutil

    me = os.getpid()
    for proc in psutil.process_iter(["pid", "cmdline"]):
        if proc.pid == me:
            continue
        cmd = " ".join(proc.info.get("cmdline") or []).lower()
        if any(
            k in cmd
            for k in (
                "ultron.ultron_desktop",
                "ultron.cli",
                "omniroute",
                "\\ultron\\piko",
                "frontend\\node_modules\\vite",
            )
        ):
            try:
                proc.terminate()
            except psutil.Error:
                pass
    time.sleep(0.6)


def run_desktop_console(*, open_hud: bool = False, restart: bool = False) -> int:
    if restart:
        _stop_running_desktop()
    args = [
        sys.executable,
        "-m",
        "ultron.ultron_desktop",
        "--console",
        "--open" if open_hud else "--no-open",
    ]
    try:
        return subprocess.call(args)
    except KeyboardInterrupt:
        return 0


def _ask_and_print(
    prompt: str,
    history: list[dict[str, str]],
    *,
    voice: bool = False,
    show_tools: bool = True,
) -> str:
    sys.stdout.write("Soul> ")
    sys.stdout.flush()
    wrote_text = False
    open_tool = False

    def on_text(chunk: str) -> None:
        nonlocal wrote_text, open_tool
        if open_tool:
            sys.stdout.write("\nSoul> ")
            open_tool = False
        sys.stdout.write(chunk)
        sys.stdout.flush()
        wrote_text = True

    def on_event(ev: dict[str, Any]) -> None:
        nonlocal open_tool
        if show_tools and ev.get("type") == "tool" and ev.get("phase") == "start":
            if wrote_text:
                sys.stdout.write("\n")
            sys.stdout.write(f"[{ev.get('name', 'tool')}] ")
            sys.stdout.flush()
            open_tool = True

    api = _api_base()
    reply = ask_soul(
        prompt, history, conv="terminal", api=api, on_text=on_text, on_event=on_event
    )
    if open_tool and not wrote_text:
        sys.stdout.write("\nSoul> ")
    if not wrote_text and reply:
        sys.stdout.write(reply)
    sys.stdout.write("\n")
    sys.stdout.flush()
    if reply:
        history.append({"role": "user", "content": prompt})
        history.append({"role": "assistant", "content": reply})
    if voice and reply:
        _speak_reply(api, reply)
    return reply


def run_repl(*, voice: bool = False) -> int:
    api = _api_base()
    mode = "live server" if _server_up(api) else "standalone mode"
    print(f"Soul Terminal ({mode}) — type anything, /desktop for full console, /help for commands, exit to quit.")
    history: list[dict[str, str]] = []
    speak_on = voice
    while True:
        try:
            line = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            return 0
        if not line:
            continue
        low = line.lower()
        if low in ("exit", "quit", "/exit", "/quit"):
            return 0
        if low in ("/help", "help"):
            print(_HELP)
            continue
        if low == "/clear":
            history.clear()
            print("Conversation cleared.")
            continue
        if low == "/status":
            print(status_summary())
            continue
        if low == "/location":
            print(show_location())
            continue
        if low.startswith("/access"):
            area = line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ""
            print(open_access_settings(area))
            continue
        if low == "/open" or low.startswith("/open "):
            target = line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ""
            print(open_target(target))
            continue
        if low == "/voice":
            speak_on = not speak_on
            print(f"Terminal voice output: {'on' if speak_on else 'off'}")
            continue
        if low == "/desktop":
            run_desktop_console(open_hud=False, restart=False)
            continue
        if low.startswith("/companion"):
            parts = line.split(None, 1)
            if len(parts) < 2:
                from ultron import ultron_desktop

                cur = ultron_desktop.load_settings().get("widget_style", "piko")
                print(f"Active companion: {cur}. Options: piko, miso, mochi, kiki, orb")
            else:
                print(set_companion(parts[1]))
            continue
        _ask_and_print(line, history, voice=speak_on)


def _configure_stdio() -> None:
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except (AttributeError, OSError):
                    pass


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = list(sys.argv[1:] if argv is None else argv)
    voice = False
    open_flag = False
    restart_flag = False
    cleaned: list[str] = []
    for a in args:
        if a == "--voice":
            voice = True
        elif a == "--open":
            open_flag = True
        elif a == "--no-open":
            open_flag = False
        elif a == "--restart":
            restart_flag = True
        else:
            cleaned.append(a)
    if not cleaned or cleaned[0] == "chat":
        return run_repl(voice=voice)
    cmd = cleaned[0].lower()
    if cmd in ("-h", "--help", "help"):
        print(_HELP)
        return 0
    if cmd in ("desktop", "console", "start", "run"):
        return run_desktop_console(open_hud=open_flag, restart=restart_flag)
    if cmd == "status":
        print(status_summary())
        return 0
    if cmd == "location":
        print(show_location())
        return 0
    if cmd in ("access", "permissions"):
        area = " ".join(cleaned[1:]) if len(cleaned) > 1 else ""
        print(open_access_settings(area))
        return 0
    if cmd == "open":
        target = " ".join(cleaned[1:]) if len(cleaned) > 1 else ""
        print(open_target(target))
        return 0
    if cmd == "companion":
        if len(cleaned) < 2:
            print(status_summary())
            return 0
        print(set_companion(cleaned[1]))
        return 0
    prompt = " ".join(cleaned[1:] if cmd == "ask" else cleaned).strip()
    if not prompt:
        return run_repl(voice=voice)
    _ask_and_print(prompt, [], voice=voice, show_tools=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
