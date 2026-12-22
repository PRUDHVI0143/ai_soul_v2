from ultron.ultron_desktop import is_echo

SAID = [
    "I am Ultron, an Artificial Intelligence created by your creator.",
    "The weather is sunny today.",
]


def test_own_voice_is_ignored():
    assert is_echo("an artificial intelligence created by your creator", SAID)
    assert is_echo("the weather is sunny", SAID)


def test_the_user_still_gets_through():
    assert not is_echo("what time is it", SAID)
    assert not is_echo("open chrome", SAID)
    assert not is_echo("stop", SAID)  # one word: too short to call an echo
    assert not is_echo("what is the weather tomorrow in Delhi", SAID)


def test_talking_over_ultron_interrupts_it():
    from ultron.ultron_desktop import is_barge_in

    assert is_barge_in("wait, open chrome instead", SAID)
    assert is_barge_in("stop talking please", SAID)
    assert not is_barge_in("artificial intelligence created", SAID)  # its own voice
    assert not is_barge_in("uh", SAID)  # a cough or one word: keep talking


def test_listening_thresholds_gain_and_wake_variants():
    import numpy as np

    from ultron.ultron_desktop import (
        _HALLUCINATION,
        _WAKE_ANY,
        _WAKE_PREFIX,
        _normalize_audio,
        _speech_thresholds,
    )

    trig, quiet, keep = _speech_thresholds(25.0, echoing=False)
    assert trig == 200.0 and quiet == 120.0 and keep == 130.0
    trig_echo, _, _ = _speech_thresholds(200.0, echoing=True)
    assert trig_echo == 1200.0

    low = np.array([0.05, -0.05, 0.02], dtype=np.float32)
    boosted = _normalize_audio(low)
    assert float(np.max(np.abs(boosted))) > 0.35

    silent = np.array([0.001, -0.001], dtype=np.float32)
    assert np.allclose(_normalize_audio(silent), silent)

    for w in ("Soul", "Hey Soul, open Chrome", "Sol, play a song", "Saul open Brave", "Sole"):
        assert _WAKE_ANY.search(w), w
    assert not _WAKE_ANY.search("so what is that")
    assert _WAKE_PREFIX.sub("", "Hey Sol, open JioHotstar").strip() == "open JioHotstar"
    assert _HALLUCINATION.match("Thank you so much.")


def test_has_speech_and_audio_queue():
    import time
    import numpy as np
    from ultron.ultron_desktop import CHUNK, _AudioQueue, _has_speech

    quiet = np.zeros(CHUNK, dtype=np.int16)
    loud = np.full(CHUNK, 500, dtype=np.int16)
    assert not _has_speech([], 120.0)
    assert not _has_speech([loud, *([quiet] * 6)], 120.0)
    assert _has_speech([loud, loud, loud, *([quiet] * 5)], 120.0)

    class SeqStream:
        def __init__(self) -> None:
            self.idx = 0

        def read(self, n: int):
            self.idx += 1
            if self.idx > 8:
                raise RuntimeError("mic disconnected")
            time.sleep(0.005)
            return np.full((n, 1), self.idx, dtype=np.int16), False

    q = _AudioQueue(SeqStream(), maxsize=32).start()
    try:
        first = q.get(timeout=1.0)
        assert first is not None and int(first[0]) == 1
        # Simulate slow wake burst decode while producer continues buffering chunks.
        time.sleep(0.03)
        seen = [int(first[0])]
        for _ in range(7):
            nxt = q.get(timeout=1.0)
            if nxt is None:
                break
            seen.append(int(nxt[0]))
        assert seen == [1, 2, 3, 4, 5, 6, 7, 8]
        raised = False
        try:
            q.get(timeout=1.0)
        except RuntimeError as exc:
            raised = "mic disconnected" in str(exc)
        assert raised
    finally:
        q.close()


    q2 = _AudioQueue(SeqStream(), maxsize=32)
    for val in (10, 11, 12, 13):
        q2._push(np.full(CHUNK, val, dtype=np.int16))
    q2.flush(keep=2)
    flushed = [int(q2.get(timeout=0.05)[0]), int(q2.get(timeout=0.05)[0])]
    assert flushed == [12, 13]
    assert q2.get(timeout=0.01) is None
    q2._push(np.full(CHUNK, 14, dtype=np.int16))
    q2.flush(keep=0)
    assert q2.get(timeout=0.01) is None


def test_hallucination_does_not_barge_in():
    from types import SimpleNamespace
    import threading
    import numpy as np
    import ultron.ultron_desktop as ud

    mouth_stops = []
    hear_calls = []
    mouth = SimpleNamespace(
        speaking=True,
        last_spoke=0.0,
        said=[(1e18, "Hello there.")],
        stop=lambda: mouth_stops.append(True),
    )
    app = SimpleNamespace(
        s={"listening": True, "follow_up_s": 12, "pause_s": 1.4},
        mouth=mouth,
        hud_listening=False,
        conversing=False,
        set_state=lambda st: None,
    )
    ears = ud.Ears.__new__(ud.Ears)
    ears.app = app
    ears.restart = threading.Event()
    ears._hear = lambda *a, **kw: hear_calls.append(True)

    chunks = [
        *[np.full((ud.CHUNK, 1), 600, dtype=np.int16) for _ in range(3)],
        *[np.zeros((ud.CHUNK, 1), dtype=np.int16) for _ in range(6)],
    ]
    idx = 0

    class SpeechStream:
        def read(self, n: int):
            nonlocal idx
            if idx < len(chunks):
                out = chunks[idx]
                idx += 1
                return out, False
            ears.restart.set()
            return np.zeros((n, 1), dtype=np.int16), False

    wake = SimpleNamespace(
        transcribe=lambda *a, **kw: ([SimpleNamespace(text="Thank you very much.")], None)
    )
    stt = SimpleNamespace(transcribe=lambda *a, **kw: ([], None))
    orig_owner = ud.voice_id.is_owner
    ud.voice_id.is_owner = lambda audio: True
    try:
        ears._loop(SpeechStream(), wake, stt)
        assert mouth_stops == []
        assert hear_calls == []
    finally:
        ud.voice_id.is_owner = orig_owner


def test_mouth_stop_and_deferred_tray():
    import sys
    from types import ModuleType, SimpleNamespace
    import ultron.ultron_desktop as ud

    stopped = []
    fake_sd = ModuleType("sounddevice")
    fake_sd.stop = lambda: stopped.append(True)
    prev_sd = sys.modules.get("sounddevice")
    sys.modules["sounddevice"] = fake_sd
    try:
        mouth = ud.Mouth.__new__(ud.Mouth)
        mouth.gen = 0
        mouth._sapi = None
        mouth.stop()
        assert mouth.gen == 1
        assert stopped == []
    finally:
        if prev_sd is not None:
            sys.modules["sounddevice"] = prev_sd
        else:
            sys.modules.pop("sounddevice", None)

    reported = []
    orig_report = ud.report_state
    ud.report_state = lambda state: reported.append(state)
    try:
        app = ud.UltronApp.__new__(ud.UltronApp)
        app.state = ""
        app._tray_state = ""
        app.icon = SimpleNamespace(icon=None, title="init")
        app._image = lambda rgb: f"img:{rgb}"

        app.set_state("idle")
        assert app.state == "idle"
        assert reported == ["idle"]
        # Tray HICON mutation must stay deferred until sync_tray runs on the UI thread.
        assert app.icon.icon is None
        assert app.icon.title == "init"

        app.sync_tray()
        first_icon = app.icon.icon
        assert first_icon == f"img:{ud.UltronApp.COLORS['idle']}"
        assert app.icon.title == ud.UltronApp.TIPS["idle"]

        app.icon.title = "cached"
        app.sync_tray()
        assert app.icon.title == "cached"
    finally:
        ud.report_state = orig_report


def test_loop_skips_click_without_calling_whisper():
    from types import SimpleNamespace
    import threading
    import numpy as np
    import ultron.ultron_desktop as ud

    mouth = SimpleNamespace(speaking=False, last_spoke=0.0, said=[], stop=lambda: None)
    app = SimpleNamespace(
        s={"listening": True, "follow_up_s": 12, "pause_s": 1.4},
        mouth=mouth,
        hud_listening=False,
        conversing=False,
        set_state=lambda st: None,
    )
    ears = ud.Ears.__new__(ud.Ears)
    ears.app = app
    ears.restart = threading.Event()

    chunks = [
        np.full((ud.CHUNK, 1), 600, dtype=np.int16),
        *[np.zeros((ud.CHUNK, 1), dtype=np.int16) for _ in range(7)],
    ]
    idx = 0

    class ClickStream:
        def read(self, n: int):
            nonlocal idx
            if idx < len(chunks):
                out = chunks[idx]
                idx += 1
                return out, False
            ears.restart.set()
            return np.zeros((n, 1), dtype=np.int16), False

    wake_calls = []
    wake = SimpleNamespace(
        transcribe=lambda *a, **kw: (wake_calls.append(True), ([], None))[1]
    )
    stt = SimpleNamespace(
        transcribe=lambda *a, **kw: ([], None)
    )
    ears._loop(ClickStream(), wake, stt)
    assert wake_calls == []
    assert "pause" in ud._STT_HINTS.lower()
    assert "Pause" in ud._STT_HOTWORDS

