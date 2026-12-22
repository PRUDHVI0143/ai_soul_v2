"""Ultron desktop app: a tray icon that keeps Ultron running in the background
and always listening for "Ultron".

Run:  .venv\\Scripts\\pythonw.exe -m ultron.ultron_desktop
(the tray menu can also make it start with Windows).

Privacy by design:
- Microphone audio never leaves this PC. The wake word (openWakeWord) and
  speech-to-text (faster-whisper) both run locally. Only the sentence you say
  after "Ultron" is sent, as text, to the Ultron server on 127.0.0.1.
- After a reply Ultron listens for a follow-up for a few seconds only, so
  nearby conversation isn't transcribed and sent to the cloud.
- "Private voice" in the tray speaks with the offline Windows voice, so reply
  text isn't sent to Microsoft's online neural voice either.
- The mic pauses while the HUD page is listening (no double answers), and
  "Listening" in the tray turns it off completely.
"""

from __future__ import annotations

import collections
import ctypes
import json
import logging
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

import httpx
import numpy as np

from ultron import voice_id
from ultron.core.paths import get_config_dir

ROOT = Path(__file__).resolve().parents[2]
HOME_DIR = get_config_dir()
KEYS = HOME_DIR / "cloud-keys.env"
SETTINGS = HOME_DIR / "desktop.json"
API = "http://127.0.0.1:8000"
HUD_PORT = 5173  # ensure_services moves API/HUD to free ports if other apps hold these
HUD = "http://localhost:5173/ultron"  # vite binds IPv6 localhost; 127.0.0.1 gives a network error
SR = 16000
CHUNK = 1280  # 80 ms, openWakeWord's frame size
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

log = logging.getLogger("ultron.desktop")

_DEFAULTS = {
    "listening": True,
    "private_voice": False,
    "mic": "",
    "voice": "",  # "" = Ultron voice
    "wake_threshold": 0.5,
    "follow_up_s": 12,
    "pause_s": 1.4,
    "widget": True,
    "widget_style": "piko",
}
_HALLUCINATION = re.compile(
    r"^\W*(thank you( so much| very much)?|thanks( for watching)?|you|bye|\.+|okay)\W*$",
    re.I,
)
_STOP = re.compile(
    r"^\W*(stop|wait|enough|quiet|shut up|cancel|ruko|bas|chup)\b\W*$", re.I
)
# ponytail: speech-to-text spellings of "Soul" (plus legacy "Ultron" fallback).
_SOUL_WORDS = (
    r"(soul|souls|soul's|seoul|sol|sole|saul|sool|soal|sowl|"
    r"ultron|ultrons|iron ?tron|iron throne|ultran|ultrin|altron|alltron|all tron|ul tron|ultra on|ultraon|old ron|ultrón)"
)
_WAKE_PREFIX = re.compile(r"^\W*(hey|hi|he|okay|ok)?\W*" + _SOUL_WORDS + r"\b\W*", re.I)
_WAKE_ANY = re.compile(
    r"\b" + _SOUL_WORDS + r"\b", re.I
)  # detection: "Soul" anywhere in the burst
_STT_HINTS = (
    "Hey Soul. Open Brave, Chrome, JioHotstar, or YouTube. "
    "Play a song, pause, or answer a question."
)
_STT_HOTWORDS = (
    "Soul, Brave, Chrome, Edge, JioHotstar, Hotstar, YouTube, "
    "Pause, Resume, Play, Stop, Mute, Unmute, Volume, Brightness"
)
_VIRTUAL = re.compile(
    r"virtual|oculus|vad|stereo mix|sound mapper|hands-free|cable|voicemeeter", re.I
)


# -- settings / environment --------------------------------------------------------


def load_settings() -> dict:
    try:
        s = {**_DEFAULTS, **json.loads(SETTINGS.read_text(encoding="utf-8"))}
        if s["voice"] in ("en-GB-RyanNeural", "en-US-ChristopherNeural"):
            s["voice"] = ""
        return s
    except (OSError, ValueError):
        return dict(_DEFAULTS)


def save_settings(s: dict) -> None:
    SETTINGS.write_text(json.dumps(s, indent=1), encoding="utf-8")


def load_env() -> None:
    """Same environment as 'Start Ultron.cmd' (keys stay in memory, never logged)."""
    for k, v in {
        "OMNIROUTE_SERVER_HOST": "127.0.0.1",
        "ULTRON_NUM_CTX": "8192",
        "ULTRON_NUM_GPU": "999",
        "UV_NO_SYNC": "1",
    }.items():
        os.environ.setdefault(k, v)
    os.environ["PATH"] += os.pathsep + r"C:\Program Files\eSpeak NG"
    try:
        for line in KEYS.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ[k.strip()] = v.strip()
    except OSError:
        log.warning("No key file at %s", KEYS)


def _port_open(port: int) -> bool:
    # "localhost" resolves to both ::1 and 127.0.0.1, so this sees a server
    # bound to either family. Vite (the HUD) binds IPv6 localhost only, so a
    # 127.0.0.1-only check would wrongly report it down and open a dead URL.
    try:
        socket.create_connection(("localhost", port), 0.5).close()
        return True
    except OSError:
        return False


_CHILDREN: list[subprocess.Popen] = []


def _is_ultron(port: int) -> bool:
    try:
        return (
            "available"
            in httpx.get(f"http://127.0.0.1:{port}/v1/speech/health", timeout=2).json()
        )
    except (httpx.HTTPError, ValueError, TypeError):
        return False


def _is_omniroute_ready() -> bool:
    try:
        return httpx.get("http://127.0.0.1:20128/", timeout=1.5).status_code < 500
    except httpx.HTTPError:
        return False


def _is_hud(port: int) -> bool:
    try:
        text = httpx.get(f"http://localhost:{port}/", timeout=2).text
        return "<title>Soul</title>" in text or "<title>Ultron</title>" in text
    except httpx.HTTPError:
        return False


def _pick_port(first: int, ours, env: str) -> int:
    """`first`, unless another app already holds it: then the next free port. `env` pins it."""
    if os.environ.get(env, "").isdigit():
        return int(os.environ[env])
    for port in range(first, first + 10):
        if not _port_open(port) or ours(port):
            return port
    return first


def _api_port() -> int:
    return _pick_port(8000, _is_ultron, "ULTRON_API_PORT")


def _uses_local_omniroute() -> bool:
    """False when OMNIROUTE_URL points elsewhere or ULTRON_PROVIDER skips OmniRoute."""
    if os.environ.get("ULTRON_PROVIDER"):
        return False
    url = urlparse(os.environ.get("OMNIROUTE_URL", "http://127.0.0.1:20128"))
    return url.hostname in ("127.0.0.1", "localhost", "::1") and url.port == 20128


def ensure_services() -> None:
    """Start OmniRoute and the Ultron server (hidden) unless already running."""
    global API, HUD, HUD_PORT
    out = open(HOME_DIR / "desktop-services.log", "ab")  # noqa: SIM115 -- lives as long as the children
    wait_omni = _uses_local_omniroute()
    if wait_omni and not _port_open(20128):
        omni = Path(os.environ.get("APPDATA", "")) / "npm" / "omniroute.cmd"
        if omni.is_file():
            log.info("Starting OmniRoute")
            _CHILDREN.append(
                subprocess.Popen(
                    [str(omni), "--no-open"],  # nosemgrep
                    cwd=Path.home(),
                    stdout=out,
                    stderr=out,
                    creationflags=NOWIN,
                )
            )
        else:
            log.warning(
                "OmniRoute not found at %s; skipping OmniRoute startup", omni
            )
            wait_omni = False
    if not _port_open(11434) and (ollama := shutil.which("ollama.exe")):
        log.info("Starting Ollama")
        _CHILDREN.append(
            subprocess.Popen(
                [ollama, "serve"],  # nosemgrep
                cwd=Path.home(),
                stdout=out,
                stderr=out,
                creationflags=NOWIN,
            )
        )
        for _ in range(20):
            if _port_open(11434):
                break
            time.sleep(0.5)
    port = _api_port()
    API = f"http://127.0.0.1:{port}"
    HUD_PORT = _pick_port(5173, _is_hud, "ULTRON_HUD_PORT")
    HUD = f"http://localhost:{HUD_PORT}/ultron"
    if (port, HUD_PORT) != (8000, 5173):
        log.info(
            "Default ports are used by another app; Soul uses API %d, HUD %d",
            port,
            HUD_PORT,
        )
    if wait_omni:
        for _ in range(40):
            if _is_omniroute_ready():
                break
            time.sleep(0.5)
    # The server runs straight from Soul's own Python: `ultron gui` would start it
    # through `uv`, which isn't installed everywhere ("uv is required"), so the HUD
    # alone goes through `ultron gui --no-server`.
    if not _port_open(port):
        log.info("Starting Soul server")
        _CHILDREN.append(
            subprocess.Popen(
                [str(ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "ultron.cli"]
                + ["serve", "--port", str(port)],
                cwd=ROOT,
                stdout=out,
                stderr=out,
                creationflags=NOWIN,
            )
        )
        for _ in range(60):
            if _port_open(port):
                break
            time.sleep(0.5)
    if not _is_hud(HUD_PORT):
        log.info("Starting Soul HUD")
        _CHILDREN.append(
            subprocess.Popen(
                [
                    str(ROOT / ".venv" / "Scripts" / "ultron.exe"),
                    "gui",
                    "--no-browser",
                    "--no-server",
                    "--api-port",
                    str(port),
                    "--frontend-port",
                    str(HUD_PORT),
                ],
                cwd=ROOT,
                stdout=out,
                stderr=out,
                creationflags=NOWIN,
            )
        )
    for _ in range(180):
        if (not wait_omni or _port_open(20128)) and _port_open(port):
            return
        time.sleep(1)
    log.warning("Services did not come up in time")


def stop_server() -> None:
    """Stop Ultron's own server on its port (to load new code), whoever started it."""
    import psutil

    port = int(API.rsplit(":", 1)[1])
    for c in psutil.net_connections("tcp"):
        if c.laddr and c.laddr.port == port and c.status == "LISTEN" and c.pid:
            try:
                proc = psutil.Process(c.pid)
                if "ultron.cli" in " ".join(proc.cmdline()):  # never another app's
                    for parent in proc.parents():  # the venv launcher above it
                        if "ultron.cli" in " ".join(parent.cmdline()):
                            parent.terminate()
                    for child in proc.children(recursive=True):  # e.g. a self-dev agent
                        child.terminate()
                    proc.terminate()
            except psutil.Error:
                pass


def stop_services() -> None:
    import psutil

    for p in list(_CHILDREN):
        try:
            for c in psutil.Process(p.pid).children(recursive=True):
                c.terminate()
            p.terminate()
        except psutil.Error:
            pass


def set_autostart(on: bool) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            exe = ROOT / ".venv" / "Scripts" / "pythonw.exe"
            winreg.SetValueEx(
                k, "Ultron", 0, winreg.REG_SZ, f'"{exe}" -m ultron.ultron_desktop'
            )
        else:
            try:
                winreg.DeleteValue(k, "Ultron")
            except FileNotFoundError:
                pass


def autostart_on() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, "Ultron")
            return True
    except OSError:
        return False


# -- presence ------------------------------------------------------------------------------


def report_state(state: str) -> None:
    """Tell the API our voice state, so the humanoid look in the Ultron window follows it."""

    def post():
        try:
            httpx.post(f"{API}/v1/ultron/presence", json={"state": state}, timeout=2)
        except Exception:
            pass

    threading.Thread(target=post, daemon=True).start()


# -- voice out ------------------------------------------------------------------------

# PortAudio is reset after a mic error; playback must not run while that happens.
AUDIO_LOCK = threading.Lock()


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if len(w) > 2]


def is_echo(heard: str, said: list[str]) -> bool:
    """Most of what was heard is words Ultron just spoke."""
    words, spoken = _words(heard), set(_words(" ".join(said)))
    return len(words) >= 2 and sum(w in spoken for w in words) >= 0.7 * len(words)


def is_barge_in(heard: str, said: list[str]) -> bool:
    """The user talking over Ultron: 3+ real words, under 30% of them its own. Whisper
    invents words from short noise ("I'm sorry, I'm sorry"), so two isn't enough."""
    words, spoken = _words(heard), set(_words(" ".join(said)))
    return len(words) >= 3 and sum(w in spoken for w in words) < 0.3 * len(words)


class Mouth:
    """Speaks sentences in order on its own thread; stop() cuts it off at once."""

    def __init__(self, settings: dict):
        self.s = settings
        self.q: queue.Queue[tuple[int, str]] = queue.Queue()
        # Sentences are synthesized one ahead of playback, so there's no gap between them.
        self.ready: queue.Queue[tuple[int, str, object]] = queue.Queue()
        self.gen = 0
        self.busy = False
        self.last_spoke = 0.0
        self.said: collections.deque = collections.deque(maxlen=8)  # (time, sentence)
        self._sapi = None
        from ultron import ultron_voice

        ultron_voice.warm()  # so the first reply isn't held up by scipy's import
        threading.Thread(target=self._synth, daemon=True, name="ultron-voice").start()
        threading.Thread(target=self._loop, daemon=True, name="ultron-mouth").start()

    def say(self, text: str) -> None:
        if re.search(r"[a-z0-9]", text, re.I):
            self.q.put((self.gen, text))

    def stop(self) -> None:
        self.gen += 1
        if self._sapi is not None:
            try:
                self._sapi.Speak("", 3)  # SVSFlagsAsync | SVSFPurgeBeforeSpeak
            except Exception:
                pass

    def echo(self, heard: str) -> bool:
        """True when the mic only caught Ultron's own recent words (the desktop mic has no echo cancelling)."""
        return is_echo(heard, [t for at, t in self.said if time.time() - at < 20])

    @property
    def speaking(self) -> bool:
        return self.busy or not self.q.empty() or not self.ready.empty()

    def _edge(self, text: str) -> np.ndarray | None:
        from ultron import ultron_voice

        return ultron_voice.synth(text, self.s.get("voice") or None)

    def _local(self, text: str, gen: int) -> None:
        import comtypes.client

        if self._sapi is None:
            self._sapi = comtypes.client.CreateObject("SAPI.SpVoice")
            try:
                for v in self._sapi.GetVoices():
                    desc = v.GetDescription().lower()
                    if any(k in desc for k in ("zira", "hazel", "susan", "female")):
                        self._sapi.Voice = v
                        break
            except Exception:
                pass
        self._sapi.Speak(text, 1)  # async
        while gen == self.gen and not self._sapi.WaitUntilDone(100):
            pass

    def _synth(self) -> None:
        while True:
            gen, text = self.q.get()
            if gen != self.gen:
                continue
            audio = None
            if not self.s["private_voice"]:
                try:
                    audio = self._edge(text)
                except Exception as exc:
                    log.warning(
                        "Online voice failed (%s); using the offline voice",
                        type(exc).__name__,
                    )
            self.ready.put((gen, text, audio))

    def _loop(self) -> None:
        import comtypes
        import sounddevice as sd

        comtypes.CoInitialize()
        while True:
            gen, text, audio = self.ready.get()
            if gen != self.gen:
                continue
            self.busy = True
            self.said.append((time.time(), text))
            try:
                if gen == self.gen:
                    if audio is not None:
                        samples, sr = audio
                        arr = np.asarray(samples)
                        if arr.ndim == 1:
                            arr = arr.reshape(-1, 1)
                        channels = arr.shape[1]
                        step = max(int(sr) // 20, 1)
                        with AUDIO_LOCK:
                            with sd.OutputStream(
                                samplerate=int(sr),
                                channels=channels,
                                dtype=arr.dtype,
                            ) as out:
                                for i in range(0, len(arr), step):
                                    if gen != self.gen:
                                        break
                                    out.write(arr[i : i + step])
                    else:
                        self._local(text, gen)
            except Exception:
                log.warning("Speaking failed", exc_info=True)
            finally:
                self.busy = False
                self.last_spoke = time.time()


# -- brain --------------------------------------------------------------------------------


def _persona(text: str) -> str:
    from ultron.engine.openai_compat_engines import OmniRouteEngine
    from ultron.ultron_voice import plain_text

    text = plain_text(OmniRouteEngine._persona(text))
    creator = os.environ.get("ULTRON_CREATOR", "").strip()
    if creator:  # swapped in on this PC only, right before speaking
        text = re.sub(
            r"\bcreated by (my|your) creator\b",
            f"created by {creator}",
            text,
            flags=re.I,
        )
    return text


class Brain:
    SYSTEM = (
        "You are Soul, a warm, friendly personal companion and assistant created by your creator. "
        "Speak naturally like a kind, helpful friend — never stiff or overly formal, and do not call the user 'sir' unless they ask. "
        "Whenever the user asks a question or asks you to explain something, explain it in plain, simple everyday words "
        "with a clear example so it is easy for anyone to understand. "
        "You are speaking out loud: keep replies natural, clear, and conversational, with no markdown or lists."
    )

    _HTTP = httpx.Client(timeout=180)

    def __init__(self, mouth: Mouth):
        self.mouth = mouth
        self.history: list[dict] = []

    def ask(self, text: str, on_text=None) -> str:
        self.history.append({"role": "user", "content": text})
        messages = [
            {"role": "system", "content": self.SYSTEM},
            {"role": "user", "content": "Who are you, and are you made by NVIDIA?"},
            {
                "role": "assistant",
                "content": "Hi! I'm Soul, your friendly assistant created by my creator.",
            },
            *self.history[-12:],
        ]
        gen = self.mouth.gen
        full = pending = ""
        try:
            with self._HTTP.stream(
                "POST",
                f"{API}/v1/ultron/reply/stream",
                timeout=180,
                json={"conversation_id": "desktop", "messages": messages},
            ) as r:
                r.raise_for_status()
                for delta in r.iter_text():
                    if gen != self.mouth.gen:  # interrupted
                        break
                    full += delta
                    pending += delta
                    while m := re.match(r"^([\s\S]*?[.!?…।])(\s+)", pending):
                        self.mouth.say(_persona(m.group(1)))
                        pending = pending[m.end() :]
        except Exception as exc:
            log.warning("Brain request failed: %s", exc)
            full = full or "Sorry sir, I can't reach my brain right now."
            pending = pending or full
        if gen == self.mouth.gen:
            self.mouth.say(_persona(pending))
        # History goes back to the cloud, so it keeps "my creator" (no name).
        self.history.append({"role": "assistant", "content": full.strip()})
        return full


# -- ears ------------------------------------------------------------------------------------


def pick_mic(wanted: str) -> int | None:
    import sounddevice as sd

    mme = next(i for i, h in enumerate(sd.query_hostapis()) if h["name"] == "MME")
    mics = [
        (i, d["name"])
        for i, d in enumerate(sd.query_devices())
        if d["max_input_channels"] > 0 and d["hostapi"] == mme
    ]
    if wanted:
        hit = next((i for i, n in mics if wanted.lower() in n.lower()), None)
        if hit is not None:
            return hit
    default = sd.default.device[0]
    if (
        default is not None
        and default >= 0
        and not _VIRTUAL.search(sd.query_devices(default)["name"])
    ):
        return default
    return next((i for i, n in mics if not _VIRTUAL.search(n)), None)


def list_mics() -> list[str]:
    import sounddevice as sd

    mme = next(i for i, h in enumerate(sd.query_hostapis()) if h["name"] == "MME")
    return [
        d["name"]
        for d in sd.query_devices()
        if d["max_input_channels"] > 0
        and d["hostapi"] == mme
        and not _VIRTUAL.search(d["name"])
    ]


# "Learn my voice" opens the voice setup in the window (recording there, never by ear:
# by ear it learned Ultron's own prompts). The server answers it and "forget my voice".
_LEARN = re.compile(r"\b(learn|train on|record|set up|remember) my voice\b", re.I)


def _speech_thresholds(noise: float, echoing: bool = False) -> tuple[float, float, float]:
    """Return (trigger, burst_quiet, keep_listening) RMS thresholds from room noise floor."""
    trigger = max(noise * (6.0 if echoing else 3.2), 200.0)
    burst_quiet = max(noise * 1.8, 120.0)
    keep = max(noise * 2.2, 130.0)
    return trigger, burst_quiet, keep


def _has_speech(
    frames: list[np.ndarray], floor: float, min_ratio: float = 0.15
) -> bool:
    """Fast pure-NumPy energy gate so brief clicks don't trigger Whisper wake bursts."""
    if not frames:
        return False
    active = sum(
        1 for f in frames if float(np.sqrt(np.mean(f.astype(np.float32) ** 2))) > floor
    )
    return active >= 2 and (active / len(frames)) >= min_ratio


class _AudioQueue:
    """Continuously buffers mic chunks on a daemon thread so STT never starves PortAudio."""

    def __init__(self, stream, maxsize: int = 40) -> None:
        self._stream = stream
        self._stop = threading.Event()
        self._q: queue.Queue = queue.Queue(maxsize=maxsize)
        self._err: BaseException | None = None
        self._thread = threading.Thread(
            target=self._run, name="ultron-mic-reader", daemon=True
        )

    def start(self) -> "_AudioQueue":
        self._thread.start()
        return self

    def _push(self, item) -> None:
        if self._q.full():
            try:
                self._q.get_nowait()
            except queue.Empty:
                pass
        try:
            self._q.put_nowait(item)
        except queue.Full:
            pass

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                data, _ = self._stream.read(CHUNK)
                chunk = np.array(data[:, 0], copy=True)
            except BaseException as exc:
                if not self._stop.is_set():
                    self._err = exc
                    self._push(None)
                break
            self._push(chunk)

    def get(self, timeout: float = 0.5) -> np.ndarray | None:
        while not self._stop.is_set():
            if self._err is not None:
                raise self._err
            try:
                item = self._q.get(timeout=timeout)
            except queue.Empty:
                if self._err is not None:
                    raise self._err
                return None
            if item is None:
                if self._err is not None:
                    raise self._err
                return None
            return item
        return None

    def flush(self, keep: int = 0) -> None:
        """Drop stale backlog (e.g. captured while STT blocked) while keeping optional tail."""
        items = []
        while True:
            try:
                item = self._q.get_nowait()
            except queue.Empty:
                break
            if item is not None:
                items.append(item)
        if keep > 0:
            for item in items[-keep:]:
                self._push(item)

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=0.5)


def _next_chunk(source, timeout: float = 0.5) -> np.ndarray | None:
    if hasattr(source, "get"):
        return source.get(timeout=timeout)
    return source.read(CHUNK)[0][:, 0]


def _normalize_audio(audio: np.ndarray, target_peak: float = 0.55, max_gain: float = 8.0) -> np.ndarray:
    """Boost quiet microphone recordings before Whisper without clipping loud speech."""
    if len(audio) == 0:
        return audio
    peak = float(np.max(np.abs(audio)))
    if peak < 0.008 or peak >= target_peak:
        return audio
    gain = min(max_gain, target_peak / peak)
    return np.clip(audio * gain, -0.98, 0.98).astype(np.float32)


class Ears:
    def __init__(self, app: UltronApp):
        self.app = app
        self.restart = threading.Event()

    def _models(self):
        from faster_whisper import WhisperModel

        # No ready-made offline "Ultron" detector exists, so a tiny Whisper model checks the
        # first moment of every burst of speech (~0.3 s on an idle CPU), then base.en hears the rest.
        wake = WhisperModel("tiny.en", device="cpu", compute_type="int8", cpu_threads=2)
        stt = WhisperModel(
            os.environ.get("ULTRON_DESKTOP_STT", "base.en"),
            device="cpu",
            compute_type="int8",
        )
        return wake, stt

    @staticmethod
    def burst_text(wake, audio: np.ndarray) -> str:
        norm = _normalize_audio(audio)
        segs, _ = wake.transcribe(
            norm,
            language="en",
            beam_size=1,
            vad_filter=False,
            initial_prompt="Soul.",
            hotwords="Soul",
            condition_on_previous_text=False,
            no_speech_threshold=0.65,
            without_timestamps=True,
        )
        heard = " ".join(seg.text for seg in segs)
        log.info("Burst: %r", heard.strip()[:80])
        return heard

    def run(self) -> None:
        import sounddevice as sd

        wake, stt = self._models()
        log.info("Ears ready")
        voice_id.ensure_model()  # first start: fetch it now, for the voice setup
        while True:
            self.restart.clear()
            dev = pick_mic(self.app.s["mic"])
            try:
                with sd.InputStream(
                    samplerate=SR,
                    channels=1,
                    dtype="int16",
                    blocksize=CHUNK,
                    device=dev,
                ) as stream:
                    log.info(
                        "Listening on %s",
                        sd.query_devices(dev)["name"]
                        if dev is not None
                        else "default mic",
                    )
                    q_stream = _AudioQueue(stream).start()
                    try:
                        self._loop(q_stream, wake, stt)
                    finally:
                        q_stream.close()
            except Exception:
                log.warning("Microphone error; retrying in 5 s", exc_info=True)
                self.app.set_state("error")
                time.sleep(5)
                # A dead stream (device reset, sleep, a mic unplugged) leaves PortAudio in a bad
                # state; reopening on top of it can corrupt memory and kill the app. Start it fresh.
                try:
                    with AUDIO_LOCK:
                        sd._terminate()
                        sd._initialize()
                except Exception:
                    log.warning("Audio reset failed", exc_info=True)

    def _loop(self, stream, wake, stt) -> None:
        s = self.app.s
        mouth = self.app.mouth
        noise = 100.0
        # Up to 0.8 s before a trigger (soft starts + rolling tail of missed bursts).
        pre: collections.deque = collections.deque(maxlen=10)
        while not self.restart.is_set():
            chunk = _next_chunk(stream)
            if chunk is None:
                continue
            if not s["listening"] or self.app.hud_listening:
                pre.clear()
                if hasattr(stream, "flush"):
                    stream.flush(0)
                self.app.set_state("paused")
                continue
            level = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
            follow = (
                not mouth.speaking
                and time.time() - mouth.last_spoke < s["follow_up_s"]
                and self.app.conversing
            )
            # While Soul talks (and for the room's echo just after) its own voice reaches the
            # mic, so only a much louder voice counts.
            echoing = mouth.speaking or time.time() - mouth.last_spoke < 0.6
            trigger_bar, burst_quiet, _ = _speech_thresholds(noise, echoing)
            loud = level > trigger_bar
            if follow and loud:
                self.app.set_state("hearing")
                self._hear(stream, stt, [*pre, chunk], noise, wake_word=False)
                pre.clear()
            elif loud:
                frames, quiet, peak = [chunk], 0, level
                # Up to 1.6 s, or until 0.48 s of silence. Staying in needs a lower bar than
                # getting in: a quiet laptop mic dips below the trigger level mid-word.
                while len(frames) < 20 and quiet < 6 and not self.restart.is_set():
                    c = _next_chunk(stream)
                    if c is None:
                        continue
                    frames.append(c)
                    lv = float(np.sqrt(np.mean(c.astype(np.float32) ** 2)))
                    peak = max(peak, lv)
                    quiet = quiet + 1 if lv < burst_quiet else 0
                if not _has_speech(frames, burst_quiet):
                    pre.extend(frames[-6:])
                    continue
                audio = np.concatenate([*pre, *frames]).astype(np.float32) / 32768.0
                audio = np.concatenate(
                    [audio, np.zeros(SR // 4, np.float32)]
                )  # Whisper mishears clipped endings
                log.info(
                    "Wake burst %.2fs, peak %.0f, noise %.0f",
                    len(audio) / SR,
                    peak,
                    noise,
                )
                frames = [*pre, *frames]
                pre.clear()
                heard = self.burst_text(wake, audio)
                if _WAKE_ANY.search(heard) and voice_id.is_owner(audio):
                    mouth.stop()
                    self.app.set_state("hearing")
                    has_tail = bool(_WAKE_PREFIX.sub("", heard).strip())
                    self._hear(
                        stream,
                        stt,
                        frames,
                        noise,
                        wake_word=True,
                        await_command=not has_tail,
                    )
                elif (
                    mouth.speaking
                    and not _HALLUCINATION.match(heard.strip())
                    and is_barge_in(
                        heard, [t for at, t in mouth.said if time.time() - at < 20]
                    )
                    and voice_id.is_owner(audio)
                ):
                    # You talked over Soul: stop and listen, no wake word needed.
                    log.info("Barge-in")
                    mouth.stop()
                    self.app.set_state("hearing")
                    self._hear(stream, stt, frames, noise, wake_word=False)
                else:
                    pre.extend(frames[-6:])
            else:
                pre.append(chunk)
                noise = min(noise * 0.98 + level * 0.02, 1200.0) if not mouth.speaking else noise
                self.app.set_state(
                    "speaking" if mouth.speaking else "follow" if follow else "idle"
                )

    def _hear(
        self,
        stream,
        stt,
        frames,
        noise,
        wake_word: bool,
        await_command: bool = False,
    ) -> None:
        try:
            self._hear_body(stream, stt, frames, noise, wake_word, await_command)
        finally:
            if hasattr(stream, "flush"):
                stream.flush(0)

    def _hear_body(
        self,
        stream,
        stt,
        frames,
        noise,
        wake_word: bool,
        await_command: bool = False,
    ) -> None:
        s = self.app.s
        _, _, keep_bar = _speech_thresholds(noise)
        start = last_voice = time.time()
        voiced = bool(frames) and not await_command
        while time.time() - start < 20 and not self.restart.is_set():
            chunk = _next_chunk(stream)
            if chunk is not None:
                frames.append(chunk)
                if float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2))) > keep_bar:
                    last_voice, voiced = time.time(), True
            if voiced and time.time() - last_voice > s["pause_s"]:
                break
            # After bare "Soul", give the user up to ~2.6s to begin their command before timing out.
            if not voiced and time.time() - start > max(s["pause_s"] + 1.2, 2.6):
                self.app.set_state("idle")
                if wake_word:
                    self.app.mouth.say("Yes? I'm listening.")
                    self.app.conversing = True
                return
        audio = np.concatenate(frames).astype(np.float32) / 32768.0
        self.app.set_state("thinking")
        # beam 3 + hotwords: faster CPU decode with fewer mishearings on apps and controls.
        segs, _ = stt.transcribe(
            _normalize_audio(audio),
            language="en",
            beam_size=3,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 350, "speech_pad_ms": 200},
            initial_prompt=_STT_HINTS,
            hotwords=os.environ.get("ULTRON_STT_HOTWORDS", "").strip() or _STT_HOTWORDS,
        )
        text = " ".join(seg.text for seg in segs).strip()
        text = _WAKE_PREFIX.sub("", text).strip()
        log.info("Heard: %s", text[:200])
        if not text or _HALLUCINATION.match(text):
            if wake_word:
                self.app.mouth.say("Yes? I'm listening.")
                self.app.conversing = True
            return
        if not voice_id.is_owner(audio):
            log.info("Ignored: not the owner's voice")
            return
        if _LEARN.search(text):
            open_hud()
        if self.app.mouth.echo(text):
            log.info("Ignored: Soul's own voice")
            return
        if _STOP.match(text):
            self.app.mouth.stop()
            self.app.conversing = False
            return
        self.app.conversing = True
        threading.Thread(target=self.app.brain.ask, args=(text,), daemon=True).start()


# -- HUD window + floating widget ------------------------------------------------------------------

EDGE = next(
    (
        p
        for p in (
            Path(os.environ.get("ProgramFiles(x86)", ""))
            / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("ProgramFiles", ""))
            / "Microsoft/Edge/Application/msedge.exe",
        )
        if p.is_file()
    ),
    None,
)


def _hud_window() -> int:
    """The open HUD app window (Edge, titled "Soul" or "Ultron"), or 0."""
    from ctypes import wintypes

    user32, found = ctypes.windll.user32, []

    def check(hwnd, _):
        title, cls = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(hwnd, title, 64)
        user32.GetClassNameW(hwnd, cls, 64)
        if title.value in ("Soul", "Ultron") and cls.value == "Chrome_WidgetWin_1":
            found.append(hwnd)
        return True

    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(check)
    user32.EnumWindows(proc, 0)
    return found[0] if found else 0


def open_hud() -> None:
    """Open the HUD in its own app window (no tabs, no address bar) once the web server
    is up, or bring the one already open to the front."""
    if hwnd := _hud_window():
        user32 = ctypes.windll.user32
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        # Windows only lets a background app raise a window right after a key press.
        user32.keybd_event(0x12, 0, 0, 0)  # Alt down
        user32.keybd_event(0x12, 0, 2, 0)  # Alt up
        user32.SetForegroundWindow(hwnd)
        return

    def go():
        # Wait for Ultron's own HUD. Another app (e.g. a different vite site) may hold
        # the default port, so check the page itself, not just that the port is open.
        url = HUD
        for _ in range(120):
            env = os.environ.get("ULTRON_HUD_PORT", "")
            ports = [int(env)] if env.isdigit() else range(5173, 5183)
            port = next((p for p in ports if _is_hud(p)), None)
            if port:
                url = (
                    f"http://localhost:{port}/ultron?app=1"  # app=1: the page can float
                )
                break
            time.sleep(1)
        if EDGE:  # fixed exe paths, arg lists, no shell (semgrep false positive)
            subprocess.Popen(
                [str(EDGE), f"--app={url}", "--window-size=1280,820"],  # nosemgrep
                creationflags=NOWIN,
            )
        else:
            webbrowser.open(url)

    threading.Thread(target=go, daemon=True, name="ultron-open-hud").start()


_HUD_RECT: list[int] = []  # where the HUD window was before it floated


def float_hud(on: bool) -> None:
    """Vision mode while Ultron works on the PC: shrink the HUD window to a small camera
    that stays on top of every app (drag it by its title bar), then put it back."""
    from ctypes import wintypes

    user32, hwnd = ctypes.windll.user32, _hud_window()
    if not hwnd or on == bool(_HUD_RECT):
        return
    flags = 0x0010 | 0x0040  # SWP_NOACTIVATE | SWP_SHOWWINDOW: never steal focus
    pos = (
        ctypes.WINFUNCTYPE(  # typed, so HWND_TOPMOST (-1) reaches Windows as a pointer
            wintypes.BOOL,
            wintypes.HWND,
            wintypes.HWND,
            *[ctypes.c_int] * 4,
            wintypes.UINT,
        )(("SetWindowPos", user32))
    )
    if on:
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        _HUD_RECT[:] = [r.left, r.top, r.right - r.left, r.bottom - r.top]
        user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE: un-maximize first
        work = wintypes.RECT()
        user32.SystemParametersInfoW(0x30, 0, ctypes.byref(work), 0)  # SPI_GETWORKAREA
        k = user32.GetDpiForSystem() / 96
        w, h = round(400 * k), round(290 * k)
        x, y = work.right - w - round(16 * k), work.bottom - h - round(16 * k)
        pos(hwnd, -1, x, y, w, h, flags)  # HWND_TOPMOST
    else:
        pos(hwnd, -2, *_HUD_RECT, flags)  # HWND_NOTOPMOST
        _HUD_RECT.clear()


def soul_emblem(
    size: int,
    rgb: tuple[int, int, int] = (255, 48, 38),
    *,
    rounded_bg: bool = False,
):
    """Crisp, supersampled glowing Soul orb emblem with orbital arc rings."""
    from PIL import Image, ImageDraw, ImageFilter

    hi = max(256, size * 4)
    c = hi / 2.0
    yy, xx = np.mgrid[0:hi, 0:hi].astype(np.float32)
    dx = (xx + 0.5 - c) / (hi / 2.0)
    dy = (yy + 0.5 - c) / (hi / 2.0)
    dist = np.sqrt(dx * dx + dy * dy)
    angle = np.arctan2(dy, dx)

    r_col, g_col, b_col = rgb
    canvas = np.zeros((hi, hi, 4), dtype=np.float32)

    if rounded_bg:
        pad, rad = 0.96, 0.24
        ax = np.maximum(np.abs(dx) - (pad - rad), 0.0)
        ay = np.maximum(np.abs(dy) - (pad - rad), 0.0)
        sd = np.sqrt(ax * ax + ay * ay) - rad
        bg_a = np.clip(0.5 - sd * (hi * 0.35), 0.0, 1.0)
        canvas[:, :, 0] = 8.0 + r_col * 0.08 * np.exp(-dist * dist * 2.5)
        canvas[:, :, 1] = 4.0 + g_col * 0.05 * np.exp(-dist * dist * 2.5)
        canvas[:, :, 2] = 7.0 + b_col * 0.06 * np.exp(-dist * dist * 2.5)
        canvas[:, :, 3] = bg_a * 255.0
    else:
        badge_a = np.clip((0.93 - dist) * (hi * 0.14), 0.0, 1.0)
        canvas[:, :, 0] = 10.0 + r_col * 0.08
        canvas[:, :, 1] = 5.0 + g_col * 0.05
        canvas[:, :, 2] = 8.0 + b_col * 0.06
        canvas[:, :, 3] = badge_a * 248.0

    img = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), "RGBA")

    wave = 0.92 + 0.08 * np.sin(angle * 5.0 + dist * 9.0) * np.cos(angle * 3.0 - dist * 6.0)
    core_dist = np.sqrt((dx + 0.04) ** 2 + (dy + 0.04) ** 2)
    outer_halo = np.exp(-((dist / 0.54) ** 2.4)) * 0.60
    sphere = np.exp(-((dist / 0.27) ** 3.2)) * wave
    hot_spot = np.exp(-((core_dist / 0.13) ** 2.0)) * 0.92

    glow = np.zeros((hi, hi, 4), dtype=np.float32)
    glow[:, :, 0] = np.clip(r_col * (outer_halo + sphere * 1.15) + 255.0 * hot_spot, 0, 255)
    glow[:, :, 1] = np.clip(g_col * (outer_halo + sphere * 1.05) + 185.0 * hot_spot, 0, 255)
    glow[:, :, 2] = np.clip(b_col * (outer_halo + sphere * 1.05) + 170.0 * hot_spot, 0, 255)
    glow_a = np.clip(outer_halo * 170.0 + sphere * 245.0 + hot_spot * 255.0, 0, 255)
    if not rounded_bg:
        glow_a *= np.clip((0.95 - dist) * 18.0, 0.0, 1.0)
    glow[:, :, 3] = glow_a
    img = Image.alpha_composite(img, Image.fromarray(glow.astype(np.uint8), "RGBA"))

    ring_layer = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    d = ImageDraw.Draw(ring_layer)
    accent = (min(255, r_col + 25), min(255, g_col + 45), min(255, b_col + 40), 235)
    soft = (r_col, g_col, b_col, 150)
    r1 = hi * 0.405
    w1 = max(2, round(hi * 0.032))
    d.arc((c - r1, c - r1, c + r1, c + r1), start=212, end=32, fill=accent, width=w1)
    d.arc((c - r1, c - r1, c + r1, c + r1), start=56, end=186, fill=soft, width=max(2, round(w1 * 0.65)))
    r2 = hi * 0.325
    w2 = max(2, round(hi * 0.018))
    for deg in range(0, 360, 30):
        d.arc((c - r2, c - r2, c + r2, c + r2), start=deg + 4, end=deg + 20, fill=(255, 170, 160, 175), width=w2)

    ring_glow = ring_layer.filter(ImageFilter.GaussianBlur(radius=max(1, hi * 0.02)))
    img = Image.alpha_composite(img, ring_glow)
    img = Image.alpha_composite(img, ring_layer)
    return img.resize((size, size), Image.LANCZOS)


def _to_premultiplied_bgra(im) -> bytes:
    """Pack PIL RGBA image into premultiplied 32-bit BGRA bytes for UpdateLayeredWindow."""
    arr = np.asarray(im.convert("RGBA"), dtype=np.uint16)
    a = arr[:, :, 3]
    bgra = np.empty((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    bgra[:, :, 0] = (arr[:, :, 2] * a) // 255
    bgra[:, :, 1] = (arr[:, :, 1] * a) // 255
    bgra[:, :, 2] = (arr[:, :, 0] * a) // 255
    bgra[:, :, 3] = a
    return bgra.tobytes()


_WIDGET_RING_COLORS = {
    "idle": (255, 52, 42),
    "follow": (255, 110, 56),
    "hearing": (255, 82, 58),
    "thinking": (255, 168, 46),
    "speaking": (255, 44, 34),
    "error": (198, 52, 232),
    "starting": (165, 170, 180),
    "paused": (165, 170, 180),
}


def orb_frames(state: str, size: int) -> list[bytes]:
    """Floating orb frames: smooth circular glass + vivid plasma + holographic ring (premultiplied BGRA)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageSequence

    look = {"follow": "hearing", "starting": "idle", "paused": "idle"}.get(state, state)
    rc = _WIDGET_RING_COLORS.get(state, (255, 52, 42))

    # Build the static translucent dark obsidian backing and crisp outer HUD ring once per state.
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dist = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (size / 2.0)

    radial = np.clip((0.78 - dist) / 0.18, 0.0, 1.0)
    radial = radial * radial * (3.0 - 2.0 * radial)

    glass_a = np.clip((0.83 - dist) / 0.06, 0.0, 1.0)
    glass_a = glass_a * glass_a * (3.0 - 2.0 * glass_a) * 0.90
    glass_arr = np.zeros((size, size, 4), dtype=np.uint8)
    glass_arr[:, :, 0] = 10 + round(rc[0] * 0.04)
    glass_arr[:, :, 1] = 4 + round(rc[1] * 0.03)
    glass_arr[:, :, 2] = 6 + round(rc[2] * 0.03)
    glass_arr[:, :, 3] = np.clip(glass_a * 255.0, 0, 255).astype(np.uint8)
    glass_img = Image.fromarray(glass_arr, "RGBA")

    hi = max(256, size * 2)
    ring_c = hi / 2.0
    ring = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    d = ImageDraw.Draw(ring)
    r_outer, r_inner = hi * 0.455, hi * 0.408
    w_outer, w_inner = max(2, round(hi * 0.018)), max(1, round(hi * 0.012))
    d.arc((ring_c - r_outer, ring_c - r_outer, ring_c + r_outer, ring_c + r_outer), start=205, end=35, fill=(*rc, 235), width=w_outer)
    d.arc((ring_c - r_outer, ring_c - r_outer, ring_c + r_outer, ring_c + r_outer), start=55, end=185, fill=(*rc, 130), width=w_outer)
    d.ellipse((ring_c - r_inner, ring_c - r_inner, ring_c + r_inner, ring_c + r_inner), outline=(*rc, 140), width=w_inner)
    ring_glow = ring.filter(ImageFilter.GaussianBlur(radius=max(1, hi * 0.012)))
    ring_full = Image.alpha_composite(ring_glow, ring).resize((size, size), Image.LANCZOS)

    frames: list[bytes] = []
    with Image.open(Path(__file__).with_name("widget_orb") / f"{look}.webp") as im:
        for f in ImageSequence.Iterator(im):
            arr = np.asarray(f.convert("RGBA").resize((size, size), Image.LANCZOS), dtype=np.float32)
            rgb = arr[:, :, :3]
            alpha = arr[:, :, 3] / 255.0
            pure_rgb = np.clip(rgb / np.maximum(alpha, 0.14)[:, :, None], 0.0, 255.0)
            vivid = np.clip(pure_rgb * 1.42, 0.0, 255.0)
            if state in ("starting", "paused"):
                g = vivid[:, :, 0] * 0.3 + vivid[:, :, 1] * 0.59 + vivid[:, :, 2] * 0.11
                vivid = np.stack([g, g, g], axis=2)
            clean_a = np.clip((alpha - 0.03) / 0.65, 0.0, 1.0)
            new_a = np.clip(clean_a * radial * 1.35, 0.0, 1.0)
            orb_im = Image.fromarray(np.dstack([vivid, new_a * 255.0]).astype(np.uint8), "RGBA")
            comp = Image.alpha_composite(Image.alpha_composite(glass_img, orb_im), ring_full)
            frames.append(_to_premultiplied_bgra(comp))
    return frames


class _LayeredBlitter:
    """Per-pixel alpha blitter for Win32 UpdateLayeredWindow (sharp anti-aliased widgets)."""

    def __init__(self, size: int):
        from ctypes import wintypes

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class BLENDFUNCTION(ctypes.Structure):
            _fields_ = [
                ("BlendOp", wintypes.BYTE),
                ("BlendFlags", wintypes.BYTE),
                ("SourceConstantAlpha", wintypes.BYTE),
                ("AlphaFormat", wintypes.BYTE),
            ]

        self.size = size
        self._u32 = ctypes.windll.user32
        self._g32 = ctypes.windll.gdi32
        self._u32.GetDC.argtypes = [wintypes.HWND]
        self._u32.GetDC.restype = wintypes.HDC
        self._u32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        self._u32.ReleaseDC.restype = ctypes.c_int
        self._u32.UpdateLayeredWindow.argtypes = [
            wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
            ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
            wintypes.COLORREF, ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD,
        ]
        self._u32.UpdateLayeredWindow.restype = wintypes.BOOL
        self._g32.CreateCompatibleDC.argtypes = [wintypes.HDC]
        self._g32.CreateCompatibleDC.restype = wintypes.HDC
        self._g32.DeleteDC.argtypes = [wintypes.HDC]
        self._g32.DeleteDC.restype = wintypes.BOOL
        self._g32.CreateDIBSection.argtypes = [
            wintypes.HDC, ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
        ]
        self._g32.CreateDIBSection.restype = wintypes.HBITMAP
        self._g32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        self._g32.SelectObject.restype = wintypes.HGDIOBJ
        self._g32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        self._g32.DeleteObject.restype = wintypes.BOOL

        self._pt_src = wintypes.POINT(0, 0)
        self._pt_dst = wintypes.POINT(0, 0)
        self._sz = wintypes.SIZE(size, size)
        self._blend = BLENDFUNCTION(0, 0, 255, 1)

        screen_dc = self._u32.GetDC(0)
        self._mem_dc = self._g32.CreateCompatibleDC(screen_dc)
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = size
        bmi.biHeight = -size  # top-down DIB
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        self._bits = ctypes.c_void_p()
        self._hbmp = self._g32.CreateDIBSection(screen_dc, ctypes.byref(bmi), 0, ctypes.byref(self._bits), None, 0)
        self._old_bmp = self._g32.SelectObject(self._mem_dc, self._hbmp) if self._hbmp else None
        self._u32.ReleaseDC(0, screen_dc)

    def blit(self, hwnd: int, bgra: bytes, x: int, y: int, opacity: float) -> bool:
        if not self._bits or not self._bits.value:
            return False
        ctypes.memmove(self._bits, bgra, len(bgra))
        self._pt_dst.x = int(x)
        self._pt_dst.y = int(y)
        self._blend.SourceConstantAlpha = max(1, min(255, round(255 * opacity)))
        screen_dc = self._u32.GetDC(0)
        try:
            return bool(
                self._u32.UpdateLayeredWindow(
                    hwnd,
                    screen_dc,
                    ctypes.byref(self._pt_dst),
                    ctypes.byref(self._sz),
                    self._mem_dc,
                    ctypes.byref(self._pt_src),
                    0,
                    ctypes.byref(self._blend),
                    2,  # ULW_ALPHA
                )
            )
        finally:
            self._u32.ReleaseDC(0, screen_dc)

    def close(self) -> None:
        if self._old_bmp:
            self._g32.SelectObject(self._mem_dc, self._old_bmp)
            self._old_bmp = None
        if self._hbmp:
            self._g32.DeleteObject(self._hbmp)
            self._hbmp = None
        if self._mem_dc:
            self._g32.DeleteDC(self._mem_dc)
            self._mem_dc = None


PIKO_DIR = Path(__file__).with_name("piko")
COMPANION_STYLES = {
    "piko": "Piko Play (Panda)",
    "miso": "Miso (Reaper)",
    "mochi": "Mochi Motion (Shiba)",
    "kiki": "Kiki Pose (Kitten)",
}
_PIKO_MODES = {
    "idle": "idle",
    "error": "idle",
    "hearing": "listening",
    "follow": "listening",
    "thinking": "thinking",
    "speaking": "speaking",
    "paused": "sleeping",
    "starting": "sleeping",
}


def _piko_mode(state: str, hud_listening: bool = False) -> str:
    """Map Soul voice state to the Piko panda companion's animation mode."""
    if hud_listening and state in ("idle", "paused", "starting"):
        return "listening"
    return _PIKO_MODES.get(state, "idle")


class _PikoController:
    """Manage the floating Electron companion (Piko, Miso, Mochi, Kiki) alongside Soul."""

    def __init__(self, piko_dir: Path = PIKO_DIR):
        self.dir = piko_dir
        self.electron = (
            piko_dir / "node_modules" / "electron" / "dist" / "electron.exe"
        )
        self._proc: subprocess.Popen | None = None
        self._last_mode = ""
        self._last_char = ""
        self._signals: dict[str, str] = {}
        self._crashes = 0
        self._retry_at = 0.0

    def available(self) -> bool:
        return self.electron.is_file() and (self.dir / "main.js").is_file()

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _read_signal(self, name: str) -> str:
        try:
            return (self.dir / name).read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def set_mode(self, mode: str) -> None:
        if mode == self._last_mode:
            return
        self._last_mode = mode
        try:
            (self.dir / "state.txt").write_text(mode, encoding="utf-8")
        except OSError:
            pass

    def selected_character(self) -> str:
        val = self._read_signal("character.txt").lower()
        return val if val in COMPANION_STYLES else "piko"

    def set_character(self, character: str) -> None:
        chosen = character if character in COMPANION_STYLES else "piko"
        if chosen == self._last_char:
            return
        self._last_char = chosen
        try:
            (self.dir / "character.txt").write_text(chosen, encoding="utf-8")
        except OSError:
            pass

    def start(self, mode: str = "idle", character: str = "piko") -> bool:
        if (
            self.running
            or not self.available()
            or self._crashes >= 3
            or time.time() < self._retry_at
        ):
            return self.running
        self._last_mode = ""
        self._last_char = ""
        self.set_mode(mode)
        self.set_character(character)
        for sig in ("tap.txt", "open.txt", "hide.txt", "char.txt"):
            self._signals[sig] = self._read_signal(sig)
        env = os.environ.copy()
        env.pop("ELECTRON_RUN_AS_NODE", None)
        try:
            with open(HOME_DIR / "piko.log", "ab") as out:
                self._proc = subprocess.Popen(
                    [str(self.electron), "."],  # nosemgrep
                    cwd=self.dir,
                    env=env,
                    stdout=out,
                    stderr=out,
                    creationflags=NOWIN,
                )
            _CHILDREN.append(self._proc)
            return True
        except OSError:
            log.exception("Failed to start Piko widget")
            self._proc = None
            return False

    def stop(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        if proc in _CHILDREN:
            _CHILDREN.remove(proc)
        if proc.poll() is None:
            try:
                import psutil

                for child in psutil.Process(proc.pid).children(recursive=True):
                    child.terminate()
                proc.terminate()
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass

    def poll(self) -> str | None:
        """Return 'open' or 'hide' when the user interacts with Piko or closes it."""
        for sig, action in (
            ("open.txt", "open"),
            ("tap.txt", "open"),
            ("char.txt", "character"),
            ("hide.txt", "hide"),
        ):
            val = self._read_signal(sig)
            if val and val != self._signals.get(sig, ""):
                self._signals[sig] = val
                return action
        if self._proc is not None and self._proc.poll() is not None:
            rc = self._proc.returncode
            if self._proc in _CHILDREN:
                _CHILDREN.remove(self._proc)
            self._proc = None
            if rc == 0:
                return "hide"
            self._crashes += 1
            self._retry_at = time.time() + 3.0
            log.warning("Piko exited with code %s (attempt %d/3)", rc, self._crashes)
            if self._crashes >= 3:
                return "fallback"
        return None


class Widget:
    """Small always-on-top desktop companion (Piko panda or Soul orb). Click = open Soul, drag = move."""

    KEY = "#010203"  # used by Pilot mode's pill
    ALPHA = {
        "idle": 0.92,
        "follow": 1.0,
        "hearing": 1.0,
        "thinking": 1.0,
        "speaking": 1.0,
        "paused": 0.60,
        "error": 0.92,
        "starting": 0.65,
    }
    ACTIVE = ("hearing", "thinking", "speaking", "follow")
    SIZE = 96

    def __init__(self, app: UltronApp):
        import tkinter as tk

        self.app = app
        self.SIZE = round(
            96 * ctypes.windll.user32.GetDpiForSystem() / 96
        )  # same look at any display scale
        self.root = tk.Tk()
        self.root.withdraw()
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.canvas = tk.Canvas(
            self.win,
            width=self.SIZE,
            height=self.SIZE,
            bg="#000000",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, y = app.s.get("widget_pos") or (sw - self.SIZE - 24, sh - self.SIZE - 90)
        # keep it on screen, counting every monitor (the virtual desktop)
        m = ctypes.windll.user32.GetSystemMetrics
        vx, vy, vw, vh = m(76), m(77), m(78), m(79)
        x, y = (
            min(max(vx, x), vx + vw - self.SIZE),
            min(max(vy, y), vy + vh - self.SIZE),
        )
        self.wx, self.wy = x, y
        self.win.geometry(f"{self.SIZE}x{self.SIZE}+{x}+{y}")
        self.win.update_idletasks()
        user32 = ctypes.windll.user32
        self._hwnd = user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
        ex = user32.GetWindowLongW(self._hwnd, -20)  # GWL_EXSTYLE
        user32.SetWindowLongW(self._hwnd, -20, ex | 0x80000)  # WS_EX_LAYERED
        self._blitter = _LayeredBlitter(self.SIZE)
        self._last_bgra: bytes | None = None

        self.frames: dict[str, list[bytes]] = {}
        self.tick, self.press = 0, None
        self.pil: dict[str, list[bytes]] = {}
        self._orb_started = False
        self._piko = _PikoController()
        self.win.withdraw()
        self.shown = False
        self._pill_init(tk, sw)
        self.menu = tk.Menu(self.win, tearoff=0)
        self.menu.add_command(label="Open Soul", command=open_hud)
        self.menu.add_command(label="Hide this widget", command=app.toggle_widget)
        for ev, fn in (
            ("<ButtonPress-1>", self._down),
            ("<B1-Motion>", self._drag),
            ("<ButtonRelease-1>", self._up),
            ("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root)),
        ):
            self.canvas.bind(ev, fn)
        self._frame()

    def _pill_init(self, tk, sw: int) -> None:  # noqa: ANN001
        """Pilot mode's pill (drawn by pilot_pill): top centre, see-through to clicks."""
        from ultron import pilot_pill

        self.pill_k = self.SIZE / 96
        w, h = round(pilot_pill.W * self.pill_k), round(pilot_pill.H * self.pill_k)
        self.pill = tk.Toplevel(self.root)
        self.pill.overrideredirect(True)
        self.pill.attributes("-topmost", True, "-transparentcolor", self.KEY)
        self.pill.configure(bg=self.KEY)
        self.pill_label = tk.Label(self.pill, bg=self.KEY, bd=0, highlightthickness=0)
        self.pill_label.pack()
        self.pill.geometry(f"{w}x{h}+{(sw - w) // 2}+{round(10 * self.pill_k)}")
        self.pill.withdraw()
        self.pill_shown = False
        self.pill_last: tuple = ()
        self.pill.update_idletasks()
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(self.pill.winfo_id())
        ex = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE: layered, click-through
        user32.SetWindowLongW(hwnd, -20, ex | 0x80000 | 0x20)

    def _pill_frame(self) -> None:
        from PIL import ImageTk

        from ultron import pilot_pill

        status, info = self.app.pilot, self.app.pilot_info
        if bool(status) != self.pill_shown:
            (self.pill.deiconify if status else self.pill.withdraw)()
            self.pill_shown = bool(status)
        if not status:
            return
        working = pilot_pill.mood(status) == "busy" and status != "ready"
        secs = (
            time.time() - info["since"] if working and info["since"] else info["took"]
        )
        frame = (status, info["step"], round(secs, 1), self.tick if working else 0)
        if frame == self.pill_last:  # idle: nothing moves, nothing to draw
            return
        self.pill_last = frame
        self.pill.attributes("-topmost", True)
        img = pilot_pill.render(status, info["step"], secs, self.tick, self.pill_k)
        self.pill_img = ImageTk.PhotoImage(img)  # kept: Tk drops unreferenced images
        self.pill_label.configure(image=self.pill_img)

    def _down(self, e):
        self.press = [e.x_root, e.y_root, self.wx, self.wy, False]

    def _drag(self, e):
        x0, y0, wx, wy, moved = self.press
        dx, dy = e.x_root - x0, e.y_root - y0
        if moved or abs(dx) + abs(dy) > 4:
            self.press[4] = True
            self.wx, self.wy = wx + dx, wy + dy
            self.win.geometry(f"+{self.wx}+{self.wy}")
            if self._last_bgra is not None:
                state = self.app.state or "idle"
                self._blitter.blit(self._hwnd, self._last_bgra, self.wx, self.wy, self.ALPHA[state])

    def _up(self, _e):
        if self.press and self.press[4]:
            self.app.s["widget_pos"] = [self.wx, self.wy]
            save_settings(self.app.s)
        else:
            open_hud()
        self.press = None

    def _start_orb_render(self) -> None:
        if self._orb_started:
            return
        self._orb_started = True

        def render():
            try:
                for st in (
                    "idle",
                    "starting",
                    "paused",
                    "hearing",
                    "speaking",
                    "thinking",
                    "follow",
                    "error",
                ):
                    self.pil[st] = orb_frames(st, self.SIZE)
            except Exception:
                log.exception("Orb rendering failed")

        threading.Thread(target=render, daemon=True, name="ultron-orb").start()

    def _frame(self):
        if self.app.done:
            self._piko.stop()
            self._blitter.close()
            self.root.destroy()
            return
        self._pill_frame()
        self.app.sync_tray()
        state = self.app.state or "starting"
        visible = self.app.s.get("widget", True)
        style = self.app.s.get("widget_style", "piko")
        use_piko = (
            visible
            and style in COMPANION_STYLES
            and self._piko.available()
        )
        if use_piko:
            if self.shown:
                self.win.withdraw()
                self.shown = False
            mode = _piko_mode(state, self.app.hud_listening)
            self._piko.set_character(style)
            self._piko.set_mode(mode)
            if not self._piko.running:
                self._piko.start(mode, style)
            act = self._piko.poll()
            if act == "open":
                open_hud()
            elif act == "character":
                chosen = self._piko.selected_character()
                self._piko._last_char = chosen
                if chosen != self.app.s.get("widget_style"):
                    self.app.s["widget_style"] = chosen
                    save_settings(self.app.s)
            elif act == "hide":
                self._piko.stop()
                self.app.s["widget"] = False
                save_settings(self.app.s)
            elif act == "fallback":
                self._piko.stop()
                self.app.s["widget_style"] = "orb"
                save_settings(self.app.s)
        else:
            self._piko.stop()
            self._piko._crashes = 0
            self._piko._retry_at = 0.0
            if visible != self.shown:
                (self.win.deiconify if visible else self.win.withdraw)()
                self.shown = visible
            if visible:
                self._start_orb_render()
                self.win.attributes("-topmost", True)
                for st in (
                    state,
                    "idle",
                ):  # the idle look stands in until this state's frames are drawn
                    if st not in self.frames and st in self.pil:
                        self.frames[st] = self.pil[st]
                frames = self.frames.get(state) or self.frames.get("idle")
                if frames:
                    self.tick += 1
                    i = (
                        self.tick if state in self.ACTIVE else self.tick // 2
                    )  # calm states turn slowly
                    bgra = frames[i % len(frames)]
                    self._last_bgra = bgra
                    self._blitter.blit(
                        self._hwnd, bgra, self.wx, self.wy, self.ALPHA[state]
                    )
        self.root.after(70, self._frame)

    def run(self):
        self.root.mainloop()


# -- tray app -----------------------------------------------------------------------------------


class UltronApp:
    COLORS = {
        "idle": (255, 40, 30),
        "follow": (255, 90, 40),
        "hearing": (255, 70, 50),
        "thinking": (255, 150, 30),
        "speaking": (255, 30, 20),
        "paused": (110, 110, 110),
        "error": (180, 0, 200),
        "starting": (110, 110, 110),
    }
    TIPS = {
        "idle": 'Soul: say "Soul"',
        "follow": "Soul: listening for your follow-up",
        "hearing": "Soul: hearing you",
        "thinking": "Soul: thinking",
        "speaking": "Soul: speaking",
        "paused": "Soul: microphone off",
        "error": "Soul: microphone problem (see desktop.log)",
        "starting": "Soul: starting up",
    }

    def __init__(self):
        self.started = time.time()
        self.s = load_settings()
        self.mouth = Mouth(self.s)
        self.brain = Brain(self.mouth)
        self.ears = Ears(self)
        self.hud_listening = False
        self.pilot = ""  # Pilot mode's status while it is on ("" = off)
        self.pilot_info = {"step": 0, "since": 0.0, "took": 0.0}
        self.conversing = False
        self.state = ""
        self._tray_state = ""
        self.icon = None
        self.done = False

    def _image(self, rgb):
        return soul_emblem(64, rgb, rounded_bg=False)

    def set_state(self, state: str) -> None:
        if state == self.state or self.icon is None:
            return
        self.state = state
        report_state(state)

    def sync_tray(self) -> None:
        if self.icon is None:
            return
        state = self.state
        if state == getattr(self, "_tray_state", "") or state not in self.COLORS:
            return
        self._tray_state = state
        self.icon.icon = self._image(self.COLORS[state])
        self.icon.title = self.TIPS[state]

    def _events(self) -> None:
        """Speak reminders / morning brief and pause while the HUD listens."""
        vision = False
        while True:
            try:
                d = httpx.get(
                    f"{API}/v1/ultron/events", params={"client": "desktop"}, timeout=5
                ).json()
                self.hud_listening = bool(d.get("hud_listening"))
                vision = bool(d.get("vision_on"))
                float_hud(vision and bool(d.get("vision_mini")))
                self.pilot = (
                    (d.get("pilot_status") or "ready") if d.get("pilot_on") else ""
                )
                self.pilot_info = {
                    k: d.get(f"pilot_{k}") or 0 for k in ("step", "since", "took")
                }
                if d.get("restart_at", 0) > self.started:  # "Ultron, restart yourself"
                    self._restart()
                for ev in d.get("events", []):
                    if (
                        time.time() - ev.get("ts", 0) < 600
                    ):  # don't read out stale reminders
                        self.mouth.say(_persona(ev["text"]))
                        if self.icon is not None:
                            self.icon.notify(ev["text"][:250], "Soul")
            except Exception:
                pass
            # the float and Pilot's pill follow quickly
            time.sleep(1 if vision or self.pilot else 2)

    def _restart(self) -> None:
        """Finish speaking, stop the services this app started, and exit: the watchdog
        starts a fresh copy, which starts the server again on the current code.
        ponytail: a server this app didn't start keeps running its old code."""
        end = time.time() + 15
        while self.mouth.speaking and time.time() < end:
            time.sleep(0.2)
        log.info("Restarting on request")
        stop_services()
        stop_server()
        os._exit(3)  # nonzero: the watchdog restarts us

    def _set_pilot(self, on: bool) -> None:
        try:
            r = httpx.post(f"{API}/v1/ultron/pilot", params={"on": on}, timeout=5)
            self.pilot = ("ready" if r.json().get("on") else "") if r.is_success else ""
            self.mouth.say(r.json().get("say", ""))
        except Exception:
            log.warning("Couldn't switch Pilot mode", exc_info=True)

    def _toggle(self, key: str):
        def fn(_icon, _item):
            self.s[key] = not self.s[key]
            save_settings(self.s)
            if key == "listening" and not self.s[key]:
                self.mouth.stop()

        return fn

    def _set_mic(self, name: str):
        def fn(_icon, _item):
            self.s["mic"] = name
            save_settings(self.s)
            self.ears.restart.set()

        return fn

    def menu(self):
        import pystray
        from pystray import MenuItem as Item

        mics = [
            Item(
                n,
                self._set_mic(n),
                checked=lambda _i, n=n: self.s["mic"] == n,
                radio=True,
            )
            for n in list_mics()
        ]
        return pystray.Menu(
            Item("Open Soul", lambda *_: open_hud(), default=True),
            Item(
                "Floating widget",
                lambda *_: self.toggle_widget(),
                checked=lambda _i: self.s.get("widget", True),
            ),
            Item(
                "Widget style",
                pystray.Menu(
                    *[
                        Item(
                            label,
                            lambda *_, st=style_id: self._set_widget_style(st),
                            checked=lambda _i, st=style_id: (
                                self.s.get("widget_style", "piko") == st
                            ),
                            radio=True,
                        )
                        for style_id, label in COMPANION_STYLES.items()
                    ],
                    Item(
                        "Soul orb",
                        lambda *_: self._set_widget_style("orb"),
                        checked=lambda _i: self.s.get("widget_style", "piko") == "orb",
                        radio=True,
                    ),
                ),
            ),
            Item(
                'Listening ("Soul")',
                self._toggle("listening"),
                checked=lambda _i: self.s["listening"],
            ),
            Item(
                "Private voice (offline, robotic)",
                self._toggle("private_voice"),
                checked=lambda _i: self.s["private_voice"],
            ),
            Item("Microphone", pystray.Menu(*mics)),
            Item(
                "Start with Windows",
                lambda *_: set_autostart(not autostart_on()),
                checked=lambda _i: autostart_on(),
            ),
            Item(
                "Pilot mode (I drive the PC)",
                lambda *_: self._set_pilot(not self.pilot),
                checked=lambda _i: bool(self.pilot),
            ),
            pystray.Menu.SEPARATOR,
            Item("Quit Soul", self.quit),
        )

    def toggle_widget(self) -> None:
        self.s["widget"] = not self.s.get("widget", True)
        save_settings(self.s)

    def _set_widget_style(self, style: str) -> None:
        self.s["widget_style"] = style
        self.s["widget"] = True
        save_settings(self.s)

    def quit(self, icon, _item) -> None:
        self.mouth.stop()
        stop_services()
        self.done = True
        icon.stop()

    def _boot(self) -> None:
        self.set_state("starting")
        ensure_services()
        # Online as soon as the brain answers; the voice models keep loading in the background.
        self.set_state("idle")
        threading.Thread(target=self._events, daemon=True, name="ultron-events").start()
        threading.Thread(target=self.ears.run, daemon=True, name="ultron-ears").start()
        self.mouth.say("Soul online.")

    def run(self) -> None:
        import pystray

        self.icon = pystray.Icon(
            "soul",
            self._image(self.COLORS["starting"]),
            "Soul: starting up",
            self.menu(),
        )
        threading.Thread(target=self._boot, daemon=True, name="ultron-boot").start()
        self.icon.run_detached()  # tray runs in the background; the widget needs the main thread
        Widget(self).run()


def watchdog() -> None:
    """Run the app in a child process and start it again if it crashes.

    The audio and tray libraries are native code; a crash there (Windows heap corruption)
    can't be caught in Python. Quit from the tray exits with 0 and ends this too.
    """
    args = [a for a in sys.argv[1:] if a != "--child"]
    crashes: list[float] = []
    if "--console" in args:
        print("Soul running in terminal mode (press Ctrl+C or Tray -> Quit Soul to stop).")
    while True:
        try:
            rc = subprocess.call(
                [sys.executable, "-m", "ultron.ultron_desktop", "--child", *args]
            )
        except KeyboardInterrupt:
            return
        if (rc & 0xFFFFFFFF) in (0, 0xC000013A):  # clean exit or Ctrl+C console close
            return
        now = time.time()
        crashes = [t for t in crashes if now - t < 300] + [now]
        log.error("Soul desktop exited with code %#x; restarting", rc & 0xFFFFFFFF)
        if len(crashes) > 5:  # crashing over and over: stop instead of looping forever
            log.error("Soul desktop keeps crashing; giving up")
            return
        time.sleep(3)


def main() -> None:
    HOME_DIR.mkdir(exist_ok=True)
    handlers: list[logging.Handler] = [
        logging.FileHandler(HOME_DIR / "desktop.log", encoding="utf-8")
    ]
    console = "--console" in sys.argv
    if console and "--child" in sys.argv:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except (AttributeError, OSError):
                    pass
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # no line per 4-second poll
    if "--child" not in sys.argv:
        watchdog()
        return
    # One copy only (a second one would answer every question twice).
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\UltronDesktop")
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        if console:
            print(
                "Soul desktop is already running in the background. "
                "Use `soul desktop --restart` to attach it to this terminal."
            )
        if "--open" in sys.argv:  # already running: the shortcut just opens the window
            open_hud()
            time.sleep(3)
        return
    try:  # draw the orb at real pixels (sharp) instead of letting Windows stretch it
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    load_env()
    if "--no-open" not in sys.argv:
        open_hud()  # always show the window with the orb, also after a restart
    try:
        UltronApp().run()
    except KeyboardInterrupt:
        stop_services()
    except Exception:
        log.exception("Soul desktop crashed")
        raise


if __name__ == "__main__":
    if "--check" in sys.argv:  # quick self-check, no mic or tray
        assert (
            _WAKE_PREFIX.sub("", "Hey Soul, what's the time?").strip()
            == "what's the time?"
        )
        assert (
            _WAKE_PREFIX.sub("", "Hey Ultron, what's the time?").strip()
            == "what's the time?"
        )
        assert (
            _WAKE_PREFIX.match(" Hey Soul")
            and _WAKE_PREFIX.match(" He Ultron")
            and _WAKE_PREFIX.match("Altron.")
            and not _WAKE_PREFIX.match("Ultraviolet light")
        )
        assert _HALLUCINATION.match("Thank you.") and not _HALLUCINATION.match(
            "thank you for the help"
        )
        assert _STOP.match("stop") and not _STOP.match("stop the music")
        print("mic:", pick_mic(""), list_mics())
        print("desktop checks ok")
    else:
        main()
