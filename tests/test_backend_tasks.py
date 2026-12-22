"""Tests for Windows backend maintenance tasks (Recycle Bin, temp cleanup, DNS, clipboard, confirmations)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from ultron.server import pc_control, ultron_brain as b, vision_mode


def test_recycle_bin_check_confirm_and_verified_empty(monkeypatch):
    monkeypatch.setattr(os, "name", "nt")
    state = {"items": 12, "size": 5 * 2**20}
    monkeypatch.setattr(
        pc_control, "_query_recycle_bin", lambda: (0, state["items"], state["size"])
    )

    # Check only does not prompt or delete.
    chk = pc_control.run("empty_recycle_bin", {"check_only": True}, "check recycle bin")
    assert "12 items" in chk and "5.0 MB" in chk

    # Clean prepares confirmation with exact count and size.
    prep = pc_control.run("empty_recycle_bin", {}, "clean recycle bin")
    assert isinstance(prep, dict) and prep["action"] == "empty_recycle_bin"
    assert "12 items" in prep["confirm"] and "5.0 MB" in prep["confirm"]

    # Verified empty succeeds only when re-query confirms 0 items.
    def fake_empty():
        state["items"] = 0
        state["size"] = 0
        return 0

    monkeypatch.setattr(pc_control, "_empty_recycle_bin_win", fake_empty)
    done = pc_control.execute("empty_recycle_bin", {})
    assert "Emptied the Recycle Bin (12 items, 5.0 MB freed)." == done

    # Already empty skips confirmation immediately.
    assert pc_control.run("empty_recycle_bin", {}, "clean the bin") == "The Recycle Bin is already empty."

    # Partial / failed empty reports honestly (and triggers _is_tool_failure).
    state["items"] = 4
    state["size"] = 2048
    monkeypatch.setattr(pc_control, "_empty_recycle_bin_win", lambda: -2147024891)
    fail = pc_control.execute("empty_recycle_bin", {})
    assert "Couldn't empty the Recycle Bin completely" in fail
    assert "4 items remain" in fail
    assert b._is_tool_failure(fail)


def test_instant_routing_and_yes_shorthands(monkeypatch):
    calls = []

    def fake_run(name, args, said=""):
        calls.append((name, args))
        if name == "empty_recycle_bin":
            return {
                "confirm": "The Recycle Bin has 3 items (1.2 MB). Permanently empty it? Say yes to confirm, or cancel.",
                "action": "empty_recycle_bin",
                "args": {},
            }
        if name == "startup_apps":
            return {"startup_apps": [{"name": "Discord", "enabled": True}, {"name": "Steam", "enabled": False}]}
        if name == "system_status":
            return {
                "cpu_pct": 12.0,
                "ram_used_pct": 70.0,
                "ram_free_gb": 4.8,
                "disk_c_free_gb": 120.0,
                "top_apps_by_memory": [{"app": "chrome", "ram_mb": 1200}, {"app": "code", "ram_mb": 800}],
            }
        return f"{name}:ok"

    monkeypatch.setattr(pc_control, "run", fake_run)
    executed = []
    monkeypatch.setattr(
        pc_control,
        "execute",
        lambda action, args: executed.append((action, args)) or "Emptied the Recycle Bin (3 items, 1.2 MB freed).",
    )

    for phrase in ("clean recycle bin", "clean the bin", "empty trash", "clear the recycle bin"):
        msg = b._instant("rb_test", phrase)
        assert "Recycle Bin has 3 items" in msg, (phrase, msg)
        assert calls[-1] == ("empty_recycle_bin", {})

    # Common confirmation shorthands ("s", "y", "yes", "clean it", "proceed") execute pending action.
    for yes_word in ("s", "y", "yes", "proceed", "clean it", "empty it"):
        b._DRAFTS["rb_yes"] = {
            "ts": 1e18,
            "kind": "pc",
            "mod": "ultron.server.pc_control",
            "say": "Permanently empty it?",
            "action": "empty_recycle_bin",
            "args": {},
        }
        res = b._approved("rb_yes", b._DRAFTS.pop("rb_yes"), yes_word)
        assert res == "Emptied the Recycle Bin (3 items, 1.2 MB freed).", yes_word

    assert len(executed) == 6
    assert b._instant("rb_chk", "check recycle bin") is not None
    assert calls[-1] == ("empty_recycle_bin", {"check_only": True})
    assert b._instant("tmp_t", "clean temp files") == "clean_temp_files:ok"
    assert b._instant("dns_t", "flush dns cache") == "flush_dns:ok"
    assert b._instant("clip_t", "clear clipboard") == "clear_clipboard:ok"

    st_out = b._instant("su_t", "show startup apps")
    assert "Enabled (1): Discord" in st_out and "Disabled (1): Steam" in st_out

    ram_out = b._instant("sys_t", "what is using my ram")
    assert "chrome (1200 MB)" in ram_out and "code (800 MB)" in ram_out

    assert pc_control.can_open_instantly("recycle bin")
    assert vision_mode.is_command("clean the bin")
    assert vision_mode.is_command("empty recycle bin")
    assert vision_mode.is_command("flush dns")
    assert vision_mode.is_command("clear clipboard")


def test_clean_temp_files_reports_locked_files_honestly(monkeypatch, tmp_path=None):
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        f = p / "locked.tmp"
        f.write_bytes(b"x" * 2048)
        old = 1000.0
        os.utime(f, (old, old))
        monkeypatch.setattr(pc_control, "_temp_dirs", lambda: [p])

        def fail_rm(_path):
            raise PermissionError("in use")

        monkeypatch.setattr(pc_control.os, "remove", fail_rm)
        out = pc_control.execute("clean_temp", {})
        assert "Couldn't delete those 1 temp file" in out
        assert not out.startswith("Done.")
        assert b._is_tool_failure(out)


def test_flush_dns_and_clear_clipboard_and_terminal_gate(monkeypatch):
    monkeypatch.setattr(os, "name", "nt")
    monkeypatch.setattr(
        pc_control,
        "_run_shell",
        lambda cmd, shell="cmd": "Command failed (exit 1): The requested operation requires elevation.",
    )
    dns_fail = pc_control.run("flush_dns", {}, "flush dns")
    assert "administrator rights" in dns_fail.lower() and b._is_tool_failure(dns_fail)

    monkeypatch.setattr(pc_control, "_run_shell", lambda cmd, shell="cmd": "Done (exit 0).")
    assert pc_control.run("flush_dns", {}, "flush dns") == "Flushed the DNS cache."

    monkeypatch.setattr(pc_control, "_clipboard_format_count", lambda: 0)
    assert pc_control.run("clear_clipboard", {}, "clear clipboard") == "Your clipboard is already empty."

    monkeypatch.setattr(pc_control, "_clipboard_format_count", lambda: 2)
    clip_prep = pc_control.run("clear_clipboard", {}, "clear clipboard")
    assert isinstance(clip_prep, dict) and clip_prep["action"] == "clear_clipboard"

    monkeypatch.setattr(pc_control, "_clear_clipboard_win", lambda: True)
    monkeypatch.setattr(pc_control, "_clipboard_format_count", lambda: 0)
    assert pc_control.execute("clear_clipboard", {}) == "Cleared your clipboard."

    # Safe maintenance commands pass the read-only/allowlist check, destructive ones remain blocked.
    assert pc_control._is_safe_readonly_cmd("ipconfig /flushdns")
    assert pc_control._is_safe_readonly_cmd("ping -n 2 8.8.8.8")
    assert not pc_control._is_safe_readonly_cmd("del /s /q C:\\*")
    assert not pc_control._is_safe_readonly_cmd("ping 8.8.8.8 && calc")
