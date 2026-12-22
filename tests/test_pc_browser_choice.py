"""Ultron opens a site in the user's Edge once, not a new tab each time."""

import sys

import pytest

from ultron.server import pc_control


def test_open_website_does_not_reopen_the_same_site(monkeypatch):
    opened = []
    monkeypatch.setattr(pc_control.webbrowser, "open", opened.append)
    monkeypatch.setattr(pc_control, "_OPENED", {})
    monkeypatch.setattr(pc_control, "_showing", lambda site: False)
    said = "open github.com"
    assert (
        pc_control.run("open_website", {"url_or_search": "github.com"}, said)
        == "Opened github.com."
    )
    again = pc_control.run("open_website", {"url_or_search": "github.com"}, said)
    assert "already open" in again and "desktop_click" in again
    assert opened == ["https://github.com"]


@pytest.mark.skipif(sys.platform != "win32", reason="desktop control is Windows-only")
def test_click_prefers_the_link_over_the_list_holding_it(monkeypatch):
    from ultron.server import desktop_control as dc

    box = dc._El("Top repositories a/OpenUltron a/zenvoy", "Group", 1, 1, False)
    link = dc._El("a/OpenUltron", "Hyperlink", 2, 2, False)
    monkeypatch.setattr(dc, "_snapshot", lambda win, fresh=False: [box, link])
    assert dc._find(None, "OpenUltron") is link


def test_mentions_of_the_users_browser_read_their_page_first():
    from ultron.server.ultron_brain import _OWN_PAGE

    for said in (
        "Can you see my edge browser where I have open github.com?",
        "click it in Chrome",
    ):
        assert _OWN_PAGE.search(said), said
    assert not _OWN_PAGE.search("what's the weather in Pune")


@pytest.mark.skipif(sys.platform != "win32", reason="desktop control is Windows-only")
def test_follow_ups_stay_on_the_users_page_and_own_browser_needs_asking(monkeypatch):
    from ultron.server import ultron_brain as b

    monkeypatch.setattr(b, "desktop_control_enabled", lambda: True)
    monkeypatch.setattr(b, "_run_tool", lambda conv, name, args, said: f"{name} {args}")
    before = "It's already open in Edge. Just check it."
    got = b._prefetch(
        "t", "On the same web page, can you click on discussions?", before
    )
    assert got and got.startswith("desktop_elements {'app': 'Edge'}")
    assert b._prefetch("t", "tell me a joke", before) is None
    names = {t["function"]["name"] for t in b._tools(own_browser=False)}
    assert "desktop_click" in names and not any(n.startswith("browser_") for n in names)


def test_named_pages_count_as_the_users_page():
    from ultron.server.ultron_brain import _OWN_PAGE

    assert _OWN_PAGE.search(
        "Can you open the first discussion now from the discussion page?"
    )


def test_brain_falls_back_to_the_combo_when_its_model_fails(monkeypatch):
    import contextlib

    from ultron.server import ultron_brain as b

    asked = []

    @contextlib.contextmanager
    def fake_stream(method, url, json, timeout, headers=None):
        asked.append(json["model"])
        if json["model"] == "some/other-model":
            raise b.httpx.ConnectError("down")

        class R:
            def raise_for_status(self):
                pass

            def iter_lines(self):
                yield 'data: {"choices":[{"delta":{"content":"Hi."}}]}'
                yield "data: [DONE]"

        yield R()

    monkeypatch.setattr(b.httpx, "stream", fake_stream)
    gen = b._chat_stream([{"role": "user", "content": "hi"}], model="some/other-model")
    assert next(gen) == "Hi."
    assert asked == ["some/other-model", b.CLOUD_MODEL]


def test_claimed_actions_without_a_tool_are_caught():
    from ultron.server import ultron_brain as b

    for said in [
        "Unmuted the reel.",
        "I've clicked it.",
        "Done.",
        "Opening GitHub now, sir.",
    ]:
        assert b._CLAIMED_DONE.match(said) or b._ANNOUNCED.search(said), said
    for said in [
        "Indeed, it is 28 degrees.",
        "Paris is the capital of France.",
        "Let me know if you need anything else!",
    ]:
        assert not (b._CLAIMED_DONE.match(said) or b._ANNOUNCED.search(said)), said


def test_pause_and_resume_a_reel_use_the_media_key_and_bare_calls_run():
    from ultron.server import ultron_brain as b

    def routed(said):
        for p, f in b._INSTANT:
            m = p.fullmatch(said)
            if m:
                return f(m)
        return None

    for said in ["Pause the reel", "Play it again", "resume the video", "pause"]:
        assert routed(said) == ("media_control", {"action": "play_pause"}), said
    for said in ["Play the first video", "Play lofi music on YouTube"]:
        assert routed(said) is None, said
    call = b._bare_call("media_control action=play_pause")[0]["function"]
    assert call["name"] == "media_control" and "play_pause" in call["arguments"]
    assert b._bare_call("The weather is nice.") == []


def test_open_app_handles_uwp_system_apps_folders_and_instant_routing(monkeypatch):
    from pathlib import Path
    from ultron.server import pc_control
    from ultron.server import ultron_brain as b

    launched = []
    monkeypatch.setattr(pc_control, "_running", lambda _app: None)
    monkeypatch.setattr(pc_control, "_start_menu_shortcuts", lambda: {})
    monkeypatch.setattr(
        pc_control,
        "_start_apps",
        lambda: {"whatsapp": ("WhatsApp", "5319275A.WhatsAppDesktop!App")},
    )
    monkeypatch.setattr(pc_control.os, "startfile", launched.append, raising=False)

    for spoken in ("Camera", "Windows Camera", "PC Camera"):
        out = pc_control.run("open_app", {"name": spoken}, f"open {spoken}")
        assert out == f"Opened {spoken}."
    assert launched == ["microsoft.windows.camera:"] * 3

    launched.clear()
    assert pc_control.run("open_app", {"name": "WhatsApp"}, "open whatsapp") == "Opened WhatsApp."
    assert launched == [r"shell:AppsFolder\5319275A.WhatsAppDesktop!App"]

    launched.clear()
    dl = Path.home() / "Downloads"
    if dl.exists():
        assert pc_control.run("open_app", {"name": "Downloads"}, "open downloads") == "Opened Downloads."
        assert launched == [str(dl)]

    assert pc_control.run("open_app", {"name": "Zork"}, "open zork") == (
        "I couldn't find an app called Zork in the Start Menu."
    )
    assert pc_control.can_open_instantly("pc camera")
    assert pc_control.can_open_instantly("whatsapp")
    assert not pc_control.can_open_instantly("my mail")

    monkeypatch.setattr(b, "_run_tool", lambda _c, name, args, _s="": f"{name} {args}")
    assert b._instant("t", "open pc camera") == "open_app {'name': 'pc camera'}"
    assert b._instant("t", "open my mail") is None


def test_pilot_stream_falls_back_on_timeout(monkeypatch):
    import httpx
    from ultron.server import pilot_mode as p
    from ultron.server import ultron_brain as b

    tried = []
    monkeypatch.setattr(b, "_endpoint", lambda m: ("http://127.0.0.1:20128/v1/chat/completions", {}, m))

    def fake_post(_httpx, _url, body, _headers):
        tried.append(body["model"])
        if len(tried) == 1:
            raise httpx.ReadTimeout("timed out")
        yield 'done "Ok."'

    monkeypatch.setattr(p, "_post", fake_post)
    assert list(p._stream([{"role": "user", "content": "hi"}])) == ['done "Ok."']
    assert tried == [p.MODEL, b.BRAIN_MODEL]


def test_media_tasks_route_to_brave_and_questions_to_chrome(monkeypatch):
    from ultron.server import ultron_brain as b

    launched = []
    monkeypatch.setattr(pc_control, "_OPENED", {})
    monkeypatch.setattr(pc_control, "_running", lambda _app: None)
    monkeypatch.setattr(pc_control, "_switch_to_tab", lambda _site: False)
    monkeypatch.setattr(pc_control, "_showing", lambda _site: False)
    monkeypatch.setattr(
        pc_control,
        "_open_in_browser",
        lambda browser, url: launched.append((browser, url)),
    )

    assert pc_control.can_open_instantly("jio hotstar")
    assert pc_control.can_open_instantly("brave")
    assert (
        pc_control.run("open_app", {"name": "jio hotstar"}, "open jio hotstar")
        == "Opened JioHotstar in Brave."
    )
    assert launched[-1] == ("brave", "https://www.hotstar.com")

    out_song = pc_control.run(
        "open_website", {"url_or_search": "believer song"}, "play believer song"
    )
    assert "Brave" in out_song
    assert launched[-1] == (
        "brave",
        "https://www.youtube.com/results?search_query=believer+song",
    )

    assert pc_control.preferred_browser("hotstar.com", "open jio hotstar") == "brave"
    assert pc_control.preferred_browser("youtube.com", "play a video") == "brave"
    assert pc_control.preferred_browser("", "why is the sky blue") == "chrome"
    assert pc_control.preferred_browser("", "explain quantum computing") == "chrome"
    assert pc_control.preferred_browser("", "how does Wi-Fi work") == "chrome"
    assert pc_control.preferred_browser("", "where is Machu Picchu") == "chrome"
    assert pc_control.preferred_browser("", "when did World War 2 end") == "chrome"

    out_q = pc_control.run(
        "open_website",
        {"url_or_search": "why is the sky blue"},
        "why is the sky blue",
    )
    assert "Chrome" in out_q
    assert launched[-1] == (
        "chrome",
        "https://www.google.com/search?q=why+is+the+sky+blue",
    )

    calls = []
    monkeypatch.setattr(
        b,
        "_run_tool",
        lambda _c, name, args, _s="": calls.append((name, args)) or f"{name} ok",
    )
    monkeypatch.setattr(b, "desktop_control_enabled", lambda: False)
    for q in (
        "what is photosynthesis?",
        "why is the sky blue?",
        "how do airplanes fly?",
        "where is the Eiffel Tower?",
        "when did Apollo 11 land?",
        "explain black holes",
    ):
        calls.clear()
        got = b._prefetch("t", q)
        assert got and ("open_website", {"url_or_search": q}) in calls, (q, calls)

    for skip in ("what's my battery", "what can you do", "how are you", "open chrome"):
        calls.clear()
        assert b._prefetch("t", skip) is None, (skip, calls)
        assert calls == [], (skip, calls)

    assert b._prefetch_browser("play a song", "") == "Brave"
    assert b._prefetch_browser("explain photosynthesis", "") == "Chrome"
    assert b._prefetch_browser("click next", "opened in Edge") == "Edge"


def test_instant_task_routes_and_prefetch_skip_new_queries(monkeypatch):
    from ultron.server import ultron_brain as b

    ran = []
    monkeypatch.setattr(
        b,
        "_run_tool",
        lambda _c, name, args, _s="": ran.append((name, args)) or f"{name} ok",
    )
    monkeypatch.setattr(b, "_front_browser", lambda: "Brave")

    assert b._instant("t", "Soul, refresh the page") == "desktop_keys ok"
    assert ran[-1] == ("desktop_keys", {"keys": "f5", "app": "Brave"})
    assert b._instant("t", "scroll to bottom") == "desktop_keys ok"
    assert ran[-1] == ("desktop_keys", {"keys": "end", "app": "Brave"})
    assert b._instant("t", "open github.com") == "open_website ok"
    assert ran[-1] == ("open_website", {"url_or_search": "github.com"})
    assert b._instant("t", "search python decorators") == "open_website ok"
    assert ran[-1] == ("open_website", {"url_or_search": "python decorators"})
    # Compound search + click must go through the planner, not _INSTANT.
    assert b._instant("t", "search lofi and click first") is None

    monkeypatch.setattr(b, "desktop_control_enabled", lambda: True)
    ran.clear()
    assert b._prefetch("t", "play veezha veera song") is None
    assert ran == []
    assert b._prefetch("t", "Play the first video") is not None
    assert ran[-1][0] == "desktop_elements"


def test_pc_control_shortcut_and_browser_caches(monkeypatch, tmp_path):
    monkeypatch.setattr(pc_control, "_SHORTCUTS_CACHE", None)
    monkeypatch.setenv("ProgramData", str(tmp_path / "pd"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "ad"))
    prog = tmp_path / "pd" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    prog.mkdir(parents=True)
    lnk = prog / "SampleApp.lnk"
    lnk.write_bytes(b"")

    first = pc_control._start_menu_shortcuts()
    assert first["sampleapp"] == lnk
    lnk.unlink()
    # Second lookup hits in-memory cache rather than rescanning disk.
    second = pc_control._start_menu_shortcuts()
    assert second["sampleapp"] == lnk

    fake_exe = tmp_path / "brave.exe"
    fake_exe.write_bytes(b"")
    monkeypatch.setitem(pc_control._BROWSER_EXE_CACHE, "brave", str(fake_exe))
    monkeypatch.setattr(pc_control.shutil, "which", lambda _n: None)
    assert pc_control._browser_exe("brave") == str(fake_exe)


@pytest.mark.skipif(sys.platform != "win32", reason="desktop control is Windows-only")
def test_desktop_snapshot_caches_texts_and_focus_avoids_blind_sleep(monkeypatch):
    from types import SimpleNamespace as NS
    from uiautomation import uiautomation as U
    from ultron.server import desktop_control as d

    class Node:
        def __init__(self, kind, name="", kids=()):
            self.CachedControlType, self.CachedName = kind, name
            self.CachedBoundingRectangle = NS(left=0, top=0, right=40, bottom=20)
            self.CachedIsPassword, self.CachedLocalizedControlType = False, ""
            self._kids = list(kids)

        def GetCachedChildren(self):
            if not self._kids:
                return None
            return NS(Length=len(self._kids), GetElement=lambda i: self._kids[i])

    tree = Node(
        50032,
        "Calculator",
        kids=[Node(50020, "Display is 42"), Node(50000, "Clear")],
    )
    iu = NS(
        CreateCacheRequest=lambda: NS(AddProperty=lambda p: None),
        CreateAndCondition=lambda a, c: (a, c),
        CreatePropertyCondition=lambda p, v: (p, v),
        RawViewCondition="raw",
    )
    monkeypatch.setattr(
        U._AutomationClient, "instance", staticmethod(lambda: NS(IUIAutomation=iu))
    )
    win = NS(
        NativeWindowHandle=99,
        ClassName="ApplicationFrameWindow",
        BoundingRectangle=NS(left=0, top=0, right=800, bottom=600),
        Element=NS(BuildUpdatedCache=lambda _req: tree),
    )
    d._CACHE.clear()
    d._TEXT_CACHE.clear()
    els = d._snapshot(win, fresh=True)
    assert [e.name for e in els] == ["Clear"]
    assert d._texts(win) == ["Display is 42"]

    sleeps = []
    monkeypatch.setattr(d.time, "sleep", sleeps.append)
    monkeypatch.setattr(d._user32, "IsIconic", lambda _h: 0)
    monkeypatch.setattr(d._user32, "GetForegroundWindow", lambda: 1234)
    assert d.focus(1234) is True
    assert sleeps == []


def test_location_terminal_file_path_and_settings_access(monkeypatch, tmp_path):
    from ultron.server import middleware, ultron_brain as b

    assert "geolocation=(self)" in middleware.SECURITY_HEADERS["Permissions-Policy"]
    assert "camera=(self)" in middleware.SECURITY_HEADERS["Permissions-Policy"]

    started = []
    popens = []
    monkeypatch.setattr(pc_control, "_running", lambda _app: None)
    monkeypatch.setattr(pc_control.os, "startfile", started.append, raising=False)
    monkeypatch.setattr(
        pc_control.subprocess,
        "Popen",
        lambda cmd, **kw: popens.append(list(cmd)),
    )

    for alias in (
        "location settings",
        "privacy settings",
        "camera access",
        "microphone access",
        "file access",
        "file settings",
    ):
        assert pc_control.can_open_instantly(alias), alias
        out = pc_control.run("open_app", {"name": alias}, f"open {alias}")
        assert out == f"Opened {alias}."

    assert "ms-settings:privacy-location" in started
    assert "ms-settings:privacy-broadfilesystemaccess" in started
    assert ["control.exe", "folders"] in popens

    notes = tmp_path / "notes.txt"
    notes.write_text("hello", encoding="utf-8")
    secret = tmp_path / "cloud-keys.env"
    secret.write_text("SECRET=1", encoding="utf-8")
    script = tmp_path / "run.bat"
    script.write_text("@echo hi", encoding="utf-8")

    # Treat tmp_path as Path.home() so user files are allowed while AppData/Windows are blocked.
    monkeypatch.setattr(pc_control.Path, "home", staticmethod(lambda: tmp_path))
    started.clear()
    assert pc_control.run("open_path", {"path": str(notes)}, "open notes") == "Opened notes.txt."
    assert started == [str(notes)]
    assert "personal files" in pc_control.run("open_path", {"path": str(secret)}, "open secret").lower()
    sys_dir = tmp_path / "AppData" / "test.txt"
    sys_dir.parent.mkdir(parents=True)
    sys_dir.write_text("x", encoding="utf-8")
    assert "personal files" in pc_control.run("open_path", {"path": str(sys_dir)}, "open appdata").lower()
    confirm_script = pc_control.run("open_path", {"path": str(script)}, "open run.bat")
    assert isinstance(confirm_script, dict) and confirm_script["action"] == "open_path"

    assert pc_control.run("run_terminal", {"command": "whoami"}, "summarize mail").startswith("Only run")
    monkeypatch.setattr(pc_control, "_run_shell", lambda cmd, sh="powershell": f"ran:{sh}:{cmd}")
    assert pc_control.run("run_terminal", {"command": "whoami"}, "run whoami in terminal") == "ran:powershell:whoami"
    risky = pc_control.run("run_terminal", {"command": "del temp.txt"}, "run terminal del temp.txt")
    assert isinstance(risky, dict) and risky["action"] == "run_terminal"
    for major_cmd in (
        "format D:",
        "rmdir /s /q C:\\temp",
        "reg delete HKCU\\Software\\Test",
        "net user hacker 123 /add",
        "Remove-Item C:\\temp -Recurse -Force",
    ):
        denied = pc_control.run("run_terminal", {"command": major_cmd}, f"run {major_cmd} in terminal")
        assert isinstance(denied, str) and "major system" in denied.lower(), (major_cmd, denied)

    assert "developer settings" not in pc_control._ALIASES
    assert "windows security" not in pc_control._ALIASES

    from ultron import ultron_desktop
    assert "friendly" in ultron_desktop.Brain.SYSTEM.lower()
    assert "simple" in b._guard_prompt().lower() and "friendly" in b._guard_prompt().lower()

    monkeypatch.setattr(
        pc_control,
        "_get_location",
        lambda: {"city": "Hyderabad", "region": "Telangana", "country": "IN", "timezone": "IST", "windows_location_access": "enabled"},
    )
    reply = b._instant("t", "what is my location")
    assert reply and "Hyderabad" in reply and "enabled" in reply
    reply2 = b._instant("t", "where im i")
    assert reply2 and "Hyderabad" in reply2
    reply3 = b._instant("t", "track my location")
    assert reply3 and "Hyderabad" in reply3

    monkeypatch.setattr(b, "desktop_control_enabled", lambda: False)
    calls = []
    monkeypatch.setattr(
        b,
        "_run_tool",
        lambda _c, name, args, _s="": calls.append((name, args))
        or ('{"city": "Phagwara"}' if name == "get_location" else "ok"),
    )
    assert b._prefetch("t", "why u cant") is None
    assert calls == []
    assert b._prefetch("t", "what is the weather of preset my place") == "ok"
    assert ("get_location", {}) in calls and ("get_weather", {"location": "Phagwara"}) in calls

    assert "16-character" in str(b._friendly_gmail_error(Exception("b'[ALERT] Application-specific password required'")))


def test_gmail_and_calendar_hot_reload_cloud_keys(tmp_path, monkeypatch):
    import ultron.server.cloud_router as cr
    import ultron.server.ultron_brain as b

    env_file = tmp_path / "cloud-keys.env"
    env_file.write_text("GMAIL_ADDRESS=old@gmail.com\nGMAIL_APP_PASSWORD=shortpw\n", encoding="utf-8")
    monkeypatch.setattr(cr, "_CLOUD_ENV_FILE", env_file)
    monkeypatch.setattr(cr, "_ENV_BASELINE", None)
    monkeypatch.setenv("GMAIL_ADDRESS", "old@gmail.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "shortpw")

    assert b._creds() == ("old@gmail.com", "shortpw")

    # Simulate user updating cloud-keys.env with a 16-char App Password and calendar ICS URL while running.
    env_file.write_text(
        "GMAIL_ADDRESS=old@gmail.com\n"
        "GMAIL_APP_PASSWORD=abcd efgh ijkl mnop\n"
        "GOOGLE_CALENDAR_ICS=https://calendar.google.com/calendar/ical/example/basic.ics\n",
        encoding="utf-8",
    )
    assert b._creds() == ("old@gmail.com", "abcdefghijklmnop")
    assert cr.env_or_cloud_file("GOOGLE_CALENDAR_ICS") == "https://calendar.google.com/calendar/ical/example/basic.ics"


def test_knowledge_search_prefetch_and_plain_text(monkeypatch):
    from ultron.server import ultron_brain as b
    from ultron.ultron_voice import plain_text

    monkeypatch.setattr(b, "desktop_control_enabled", lambda: False)
    seen = []
    monkeypatch.setattr(
        b,
        "_run_tool",
        lambda _c, name, args, _s="": seen.append((name, args))
        or "matching companions: Piko, Miso, Mochi, Kiki",
    )
    got = b._prefetch("t", "which companion characters can i use in soul")
    assert got and "Miso" in got
    assert seen == [("knowledge_search", {"query": "which companion characters can i use in soul"})]

    cleaned = plain_text("Think of DNS as a **phone book**.\n- **Now:** `17.5 C`")
    assert "**" not in cleaned and "`" not in cleaned and not cleaned.startswith("- ")
    code_reply = "```python\ndef f(x):\n    return x * 2\n```"
    assert plain_text(code_reply, allow_fenced_code=True) == code_reply



