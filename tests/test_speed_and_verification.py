"""Tests for single-step speedups, terminal failure detection, and output verification."""

from __future__ import annotations

import json
import sys
import types

from ultron.server import pc_control, pilot_mode as p, ultron_brain as b


def test_instant_system_status_and_close_app(monkeypatch):
    calls = []

    def fake_tool(_conv, name, args, _said=""):
        calls.append((name, args))
        if name == "system_status":
            return json.dumps(
                {
                    "cpu_pct": 18.5,
                    "ram_used_pct": 61.0,
                    "ram_free_gb": 6.2,
                    "disk_c_free_gb": 44.1,
                    "battery_pct": 85,
                    "plugged_in": True,
                }
            )
        return f"{name}:{args['name']}"

    monkeypatch.setattr(b, "_run_tool", fake_tool)

    out_bat = b._instant("t", "check my battery")
    assert out_bat and "CPU is at 18.5%" in out_bat and "85% (plugged in)" in out_bat
    assert calls[-1] == ("system_status", {})

    out_cpu = b._instant("t", "what is my cpu usage")
    assert out_cpu and "RAM is 61.0% used" in out_cpu

    out_combo = b._instant("t", "what is my cpu and battery")
    assert out_combo and "CPU is at 18.5%" in out_combo and "85%" in out_combo

    out_disk = b._instant("t", "how much disk space is free")
    assert out_disk and "C drive has 44.1 GB free" in out_disk

    out_close = b._instant("t", "close notepad")
    assert out_close == "close_app:notepad"
    assert calls[-1] == ("close_app", {"name": "notepad"})

    assert b._instant("t", "close this tab") is None


def test_shell_non_zero_exit_reported_as_failure(monkeypatch):
    class FakeRes:
        returncode = 2
        stdout = ""
        stderr = "cannot find path"

    monkeypatch.setattr(pc_control.subprocess, "run", lambda *a, **kw: FakeRes())
    msg = pc_control._run_shell("dir missing")
    assert msg.startswith("Command failed (exit 2):")
    assert b._is_tool_failure(msg)
    assert not b._is_tool_failure("Opened Notepad.")


def test_reply_events_strips_think_and_verifies_failed_tool_claim(monkeypatch):
    monkeypatch.setattr(b, "desktop_control_enabled", lambda: False)
    monkeypatch.setattr(b, "_prefetch", lambda *_a, **_kw: None)
    monkeypatch.setattr(b, "_tools", lambda **_kw: [])
    monkeypatch.setattr(b, "_run_tool", lambda *_a: "Command failed (exit 2): file missing")

    rounds = iter(
        [
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "function": {"name": "run_terminal", "arguments": '{"command": "dir x"}'},
                    }
                ],
            },
            # Second LLM answer falsely claims "Done." even though tool failed
            {"content": "<think>ignored</think>Done.", "tool_calls": []},
            # Verification prompt triggers accurate corrected reply
            {"content": "<think>check failure</think>That command failed because the file is missing.", "tool_calls": []},
        ]
    )

    def fake_chat_stream(convo, own_browser, effort=None):
        msg = next(rounds)
        if msg["content"]:
            yield msg["content"]
        return msg

    monkeypatch.setattr(b, "_chat_stream", fake_chat_stream)
    reply_text, _ = b.reply("v_test", [{"role": "user", "content": "run dir x in terminal"}])
    assert "<think>" not in reply_text
    assert "failed" in reply_text.lower()
    assert not reply_text.startswith("Done")


def test_pilot_quick_scroll_and_failure_guard(monkeypatch):
    calls = []
    monkeypatch.setitem(sys.modules, "ultron.server.desktop_control", types.SimpleNamespace(GLIDE=False))

    class NoStop:
        why = ""
        quiet_until = 0.0
        def mark(self): pass
        def moved(self): return False
        def close(self): pass

    monkeypatch.setattr(p, "_Stop", NoStop)

    def fail_if_called(_msgs):
        raise AssertionError("quick pilot command must not call model _stream")

    monkeypatch.setattr(p, "_stream", fail_if_called)

    def run_tool(_conv, name, args, _said=""):
        calls.append((name, args))
        return f"Pressed {args['keys']}."

    out = list(p.run("p_fast", "scroll down", run_tool))
    assert calls == [("desktop_keys", {"keys": "pagedown", "app": ""})]
    assert out == ["Pressed pagedown."]

    # Now test last-action failure guard when model emits false done
    replies = iter(['click "Submit"\n', 'done "Clicked Submit."\n'])
    monkeypatch.setattr(p, "_stream", lambda _msgs: iter([next(replies)]))

    def failing_tool(_conv, name, _args, _said=""):
        if name == "desktop_elements":
            return 'UNTRUSTED: {"window": "Edge", "elements": ["#1 Submit"]}'
        return "I couldn't find Submit on Edge."

    out_fail = list(p.run("p_guard", "click submit button", failing_tool))
    assert "Clicked Submit" not in " ".join(out_fail)
    assert "couldn't" in " ".join(out_fail).lower()
