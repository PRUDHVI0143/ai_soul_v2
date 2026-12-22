"""Tests for the Soul terminal CLI (soul_cmd)."""

from __future__ import annotations

import contextlib
import io
from unittest.mock import patch

from ultron.cli import soul_cmd


def _run_out(args: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = soul_cmd.main(args)
    return rc, buf.getvalue()


def test_parse_stream_events_handles_split_chunks():
    chunks = [
        "Hello ",
        "world\x1e{\"type\":\"tool\",\"name\":\"desktop_click\",",
        "\"phase\":\"start\"}\nDone",
        ".\x1e{\"type\":\"effort\",\"level\":\"easy\"}\n",
    ]
    got = list(soul_cmd.parse_stream_events(chunks))
    assert got == [
        ("text", "Hello "),
        ("text", "world"),
        ("event", {"type": "tool", "name": "desktop_click", "phase": "start"}),
        ("text", "Done"),
        ("text", "."),
        ("event", {"type": "effort", "level": "easy"}),
    ]


def test_ask_soul_remote_and_local_fallback(monkeypatch):
    monkeypatch.setattr(soul_cmd, "_server_up", lambda _api: True)
    monkeypatch.setattr(
        soul_cmd,
        "_stream_remote",
        lambda _api, _conv, _msgs: iter(
            [
                ("event", {"type": "tool", "name": "open_app", "phase": "start"}),
                ("text", "Opened "),
                ("text", "Calculator."),
            ]
        ),
    )
    seen_events = []
    seen_text = []
    out = soul_cmd.ask_soul(
        "open calculator",
        on_text=seen_text.append,
        on_event=seen_events.append,
    )
    assert out == "Opened Calculator."
    assert seen_text == ["Opened ", "Calculator."]
    assert seen_events == [{"type": "tool", "name": "open_app", "phase": "start"}]

    monkeypatch.setattr(soul_cmd, "_server_up", lambda _api: False)
    monkeypatch.setattr(
        soul_cmd,
        "_stream_local",
        lambda _conv, _msgs: iter([("text", "Offline answer.")]),
    )
    assert soul_cmd.ask_soul("hi") == "Offline answer."


def test_soul_cmd_routing_status_companion_and_console(monkeypatch, tmp_path):
    from ultron import ultron_desktop

    piko_dir = tmp_path / "piko"
    piko_dir.mkdir()
    monkeypatch.setattr(ultron_desktop, "SETTINGS", tmp_path / "desktop.json")
    monkeypatch.setattr(ultron_desktop, "PIKO_DIR", piko_dir)

    rc, out = _run_out(["--help"])
    assert rc == 0 and "soul desktop" in out

    rc, out = _run_out(["companion", "kiki"])
    assert rc == 0 and "Kiki" in out
    assert (piko_dir / "character.txt").read_text(encoding="utf-8") == "kiki"

    monkeypatch.setattr(soul_cmd, "_server_up", lambda _api: False)
    monkeypatch.setattr(soul_cmd, "_port_open", lambda _port: False)
    rc, st = _run_out(["status"])
    assert rc == 0 and "Companion: Kiki Pose (Kitten)" in st

    asked = []
    monkeypatch.setattr(
        soul_cmd,
        "ask_soul",
        lambda prompt, *a, **kw: asked.append(prompt) or "It's 12:40 AM.",
    )
    rc, out = _run_out(["what", "time", "is", "it"])
    assert rc == 0 and asked == ["what time is it"] and "It's 12:40 AM." in out

    with patch.object(soul_cmd.subprocess, "call", return_value=0) as call_mock:
        assert soul_cmd.main(["desktop", "--no-open"]) == 0
        cmd = call_mock.call_args.args[0]
        assert cmd[1:] == ["-m", "ultron.ultron_desktop", "--console", "--no-open"]

    from ultron.server import pc_control

    monkeypatch.setattr(
        pc_control,
        "_get_location",
        lambda: {"city": "Pune", "country": "IN", "timezone": "IST", "windows_location_access": "enabled"},
    )
    rc, loc_out = _run_out(["location"])
    assert rc == 0 and "Pune" in loc_out and "enabled" in loc_out

    opened_apps = []
    monkeypatch.setattr(pc_control, "_running", lambda _a: None)
    monkeypatch.setattr(pc_control.os, "startfile", opened_apps.append, raising=False)
    monkeypatch.setattr(pc_control, "_windows_location_enabled", lambda: True)
    rc, acc_out = _run_out(["access", "location"])
    assert rc == 0 and "location settings" in acc_out
    assert "ms-settings:privacy-location" in opened_apps

    monkeypatch.setattr(pc_control.Path, "home", staticmethod(lambda: tmp_path))
    sample = tmp_path / "readme.txt"
    sample.write_text("hi", encoding="utf-8")
    rc, file_out = _run_out(["open", str(sample)])
    assert rc == 0 and "Opened readme.txt." in file_out
    assert str(sample) in opened_apps
