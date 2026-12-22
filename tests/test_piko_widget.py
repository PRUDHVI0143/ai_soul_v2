"""Piko-Normal floating desktop widget integration tests."""

from __future__ import annotations

from unittest.mock import patch

import pytest

ultron_desktop = pytest.importorskip("ultron.ultron_desktop")


@pytest.mark.parametrize(
    ("state", "hud_listening", "expected"),
    [
        ("idle", False, "idle"),
        ("error", False, "idle"),
        ("hearing", False, "listening"),
        ("follow", False, "listening"),
        ("thinking", False, "thinking"),
        ("speaking", False, "speaking"),
        ("paused", False, "sleeping"),
        ("starting", False, "sleeping"),
        ("idle", True, "listening"),
        ("paused", True, "listening"),
        ("starting", True, "listening"),
        ("speaking", True, "speaking"),
    ],
)
def test_piko_mode_mapping(state, hud_listening, expected):
    assert ultron_desktop._piko_mode(state, hud_listening) == expected


def test_default_widget_style_is_piko():
    assert ultron_desktop._DEFAULTS["widget"] is True
    assert ultron_desktop._DEFAULTS["widget_style"] == "piko"
    assert set(ultron_desktop.COMPANION_STYLES) == {"piko", "miso", "mochi", "kiki"}


def test_piko_play_assets_present():
    piko_dir = ultron_desktop.PIKO_DIR
    panda_js = (piko_dir / "panda.js").read_text(encoding="utf-8")
    reaper_js = (piko_dir / "reaper.js").read_text(encoding="utf-8")
    shiba_js = (piko_dir / "shiba.js").read_text(encoding="utf-8")
    kitten_js = (piko_dir / "kitten.js").read_text(encoding="utf-8")
    main_js = (piko_dir / "main.js").read_text(encoding="utf-8")
    index_html = (piko_dir / "index.html").read_text(encoding="utf-8")
    for move in ("Dance", "Bounce", "Peekaboo", "Jumping jacks", "Butterfly", "Nap"):
        assert move in panda_js
    assert "class Reaper" in reaper_js and "Magic orb" in reaper_js and "Swoop" in reaper_js
    assert "class Shiba" in shiba_js and "Ball" in shiba_js and "Stretch" in shiba_js
    assert "class Kitten" in kitten_js and "Yarn" in kitten_js and "Wave" in kitten_js
    assert "Play a move" in main_js and "Play after 15 seconds" in main_js
    assert "Companion" in main_js and "character.txt" in main_js
    assert "event==='play'" in index_html and "event==='auto'" in index_html
    assert "event==='character'" in index_html
    for char_id in ("piko", "miso", "mochi", "kiki"):
        assert char_id in main_js and char_id in index_html


def test_piko_controller_state_and_signals(tmp_path):
    electron = tmp_path / "node_modules" / "electron" / "dist" / "electron.exe"
    electron.parent.mkdir(parents=True)
    electron.write_bytes(b"")
    (tmp_path / "main.js").write_text("// stub", encoding="utf-8")
    (tmp_path / "tap.txt").write_text("100", encoding="utf-8")
    (tmp_path / "hide.txt").write_text("", encoding="utf-8")

    ctrl = ultron_desktop._PikoController(tmp_path)
    assert ctrl.available() is True

    ctrl.set_mode("thinking")
    assert (tmp_path / "state.txt").read_text(encoding="utf-8") == "thinking"

    ctrl.set_character("miso")
    assert ctrl.selected_character() == "miso"
    assert (tmp_path / "character.txt").read_text(encoding="utf-8") == "miso"
    ctrl.set_character("unknown")
    assert ctrl.selected_character() == "piko"

    with patch.dict(ultron_desktop.os.environ, {"ELECTRON_RUN_AS_NODE": "1"}):
        with patch.object(ultron_desktop.subprocess, "Popen") as popen:
            popen.return_value.poll.return_value = None
            popen.return_value.pid = 99999
            assert ctrl.start("idle", "kiki") is True
            assert ctrl.running is True
            assert ctrl.selected_character() == "kiki"
            assert "ELECTRON_RUN_AS_NODE" not in popen.call_args.kwargs["env"]
            # Existing tap.txt timestamp should not fire immediately on startup.
            assert ctrl.poll() is None

            (tmp_path / "tap.txt").write_text("200", encoding="utf-8")
            assert ctrl.poll() == "open"
            assert ctrl.poll() is None

            (tmp_path / "character.txt").write_text("mochi", encoding="utf-8")
            (tmp_path / "char.txt").write_text("250", encoding="utf-8")
            assert ctrl.poll() == "character"
            assert ctrl.selected_character() == "mochi"

            (tmp_path / "open.txt").write_text("300", encoding="utf-8")
            assert ctrl.poll() == "open"

            (tmp_path / "hide.txt").write_text("400", encoding="utf-8")
            assert ctrl.poll() == "hide"

            ctrl.stop()
            assert ctrl.running is False


def test_piko_controller_crash_backoff(tmp_path):
    electron = tmp_path / "node_modules" / "electron" / "dist" / "electron.exe"
    electron.parent.mkdir(parents=True)
    electron.write_bytes(b"")
    (tmp_path / "main.js").write_text("// stub", encoding="utf-8")

    ctrl = ultron_desktop._PikoController(tmp_path)
    with patch.object(ultron_desktop.subprocess, "Popen") as popen:
        proc = popen.return_value
        proc.pid = 99999
        proc.poll.return_value = 1
        proc.returncode = 1
        for attempt in range(2):
            ctrl._retry_at = 0.0
            assert ctrl.start("idle") is True
            assert ctrl.poll() is None
            assert ctrl._crashes == attempt + 1
            # Immediate retry before backoff window elapses is blocked.
            assert ctrl.start("idle") is False

        ctrl._retry_at = 0.0
        assert ctrl.start("idle") is True
        assert ctrl.poll() == "fallback"
        assert ctrl.start("idle") is False


def test_piko_drag_keeps_fixed_size():
    main_js = (ultron_desktop.PIKO_DIR / "main.js").read_text(encoding="utf-8")
    assert "setPosition(" not in main_js
    assert "minWidth:init.size" in main_js and "maxHeight:init.size" in main_js
    assert "win.setBounds({" in main_js and "width:n,height:n" in main_js
    assert "getContentBounds()" in main_js
