"""(0.10.7) Kurooto's senses: the desktop's session found when it started at boot (core/session_env.py), a screen
reading's two rows, a place's direction, the dropped senses, and whether each sense is alive (senses/liveness.py)."""

import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import pytest

from kurooto import mind
from kurooto.core import idle, opener, session_env
from kurooto.mind import console, stimulation
from kurooto.mind.senses import activity, liveness, phone, store
from kurooto.modules import study
from kurooto.modules.base import Incoming

SESSION = session_env.session  # (tests/conftest.py stubs it: these put it back)


# ------------------------------------------------------------------------------------------------- the session
class Desk:
    """A runtime folder of its own, with sockets as a compositor leaves them."""

    def __init__(self):
        self.run = Path(tempfile.mkdtemp(prefix="k", dir="/tmp"))  # noqa: S108 (a unix socket's path is short)
        self.socks = []

    def sock(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        s = socket.socket(socket.AF_UNIX)
        s.bind(str(path))
        self.socks.append(s)

    def hypr(self, sig: str, wayland: str = "wayland-1", pid: int | None = None) -> Path:
        d = self.run / "hypr" / sig
        self.sock(d / ".socket.sock")
        (d / "hyprland.lock").write_text(f"{pid or os.getpid()}\n{wayland}\n")
        if not (self.run / wayland).exists():
            self.sock(self.run / wayland)
        return d

    def close(self):
        for s in self.socks:
            s.close()
        shutil.rmtree(self.run, ignore_errors=True)


@pytest.fixture
def desk():
    if not hasattr(socket, "AF_UNIX") or os.name == "nt":
        pytest.skip("Linux's session sockets")
    d = Desk()
    yield d
    d.close()


def systemd(**env):
    def run(args):
        assert args == ["systemctl", "--user", "show-environment"]
        return "".join(f"{k}={v}\n" for k, v in {"HOME": "/srv/sam", "TOKEN": "x", **env}.items())

    return run


def find(own, run=lambda a: "", systemctl=True):
    which = (lambda n: "/usr/bin/systemctl") if systemctl else (lambda n: None)
    return session_env.find(own, run=run, which=which, x11="/nonexistent")


def test_own_variables_are_kept_while_their_sockets_are_there(desk):
    desk.hypr("sig1")
    own = {"XDG_RUNTIME_DIR": str(desk.run), "HYPRLAND_INSTANCE_SIGNATURE": "sig1", "WAYLAND_DISPLAY": "wayland-1"}
    assert find(own, run=lambda a: pytest.fail("not asked")) == {}


def test_started_at_boot_systemd_says_and_only_the_display_variables_are_taken(desk):
    desk.hypr("sig1")
    got = find(
        {"XDG_RUNTIME_DIR": str(desk.run)},
        run=systemd(HYPRLAND_INSTANCE_SIGNATURE="sig1", WAYLAND_DISPLAY="wayland-1"),
    )
    assert got == {"HYPRLAND_INSTANCE_SIGNATURE": "sig1", "WAYLAND_DISPLAY": "wayland-1"}  # no HOME, no TOKEN


def test_a_stale_signature_gives_way_to_the_new_login(desk):
    desk.hypr("new")
    own = {"XDG_RUNTIME_DIR": str(desk.run), "HYPRLAND_INSTANCE_SIGNATURE": "old", "WAYLAND_DISPLAY": "wayland-1"}
    old_still = systemd(HYPRLAND_INSTANCE_SIGNATURE="old")  # systemd remembers the last login's too
    assert find(own, run=old_still)["HYPRLAND_INSTANCE_SIGNATURE"] == "new"  # ...so the folder is read


def test_without_systemd_the_newest_live_folder_counts(desk):
    a, b = desk.hypr("a"), desk.hypr("b", "wayland-2")
    os.utime(a, (time.time() - 100, time.time() - 100))
    own = {"XDG_RUNTIME_DIR": str(desk.run)}
    assert find(own, systemctl=False) == {
        "HYPRLAND_INSTANCE_SIGNATURE": "b",
        "WAYLAND_DISPLAY": "wayland-2",
        "XDG_CURRENT_DESKTOP": "Hyprland",
    }
    (b / "hyprland.lock").write_text("999999999\nwayland-2\n")  # it crashed: its folder stayed
    assert find(own, systemctl=False)["HYPRLAND_INSTANCE_SIGNATURE"] == "a"


def test_nothing_found_changes_nothing_and_never_raises(desk, monkeypatch):
    assert find({"XDG_RUNTIME_DIR": str(desk.run)}) == {}
    monkeypatch.setattr(session_env, "session", SESSION)
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr(session_env, "find", lambda own: 1 / 0)
    session_env.forget()
    assert session_env.session() == {} and session_env.env() is None
    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr(session_env, "find", lambda own: pytest.fail("Linux only"))
    assert session_env.env() is None


def test_a_new_login_is_looked_up_again(desk, monkeypatch):
    monkeypatch.setattr(session_env, "session", SESSION)
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr(session_env.shutil, "which", lambda n: None)
    for n in session_env.VARS:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(desk.run))
    monkeypatch.setenv("SWAYSOCK", str(desk.run / "gone.sock"))  # an old login's, to be dropped
    first = desk.hypr("first")
    session_env.forget()
    assert session_env.env()["HYPRLAND_INSTANCE_SIGNATURE"] == "first" and "SWAYSOCK" not in session_env.env()
    shutil.rmtree(first)  # you logged out, and in again
    desk.hypr("second")
    assert session_env.env()["HYPRLAND_INSTANCE_SIGNATURE"] == "second"
    assert "HYPRLAND_INSTANCE_SIGNATURE" not in os.environ  # this process's own is never changed
    session_env.forget()


# ------------------------------------------------------------------------------------------------- the callers
FOUND = {"PATH": "/bin", "HYPRLAND_INSTANCE_SIGNATURE": "sig9"}


def programs(monkeypatch, out: str) -> list:
    """Every program answers `out`; returns [(its arguments, the environment it got)]."""
    ran = []

    def run(args, **kw):
        ran.append((list(args), kw.get("env")))
        return subprocess.CompletedProcess(args, 0, out, "")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr(shutil, "which", lambda n, *a, **kw: f"/usr/bin/{n}" if n == "hyprctl" else None)
    monkeypatch.setattr(session_env, "env", lambda: dict(FOUND))
    return ran


def test_activity_asks_hyprctl_on_your_session(monkeypatch):
    ran = programs(monkeypatch, '{"class": "Kitty", "title": "notes", "pid": 4}')
    assert activity.active_window() == ("kitty", "notes", 4)
    assert ran == [(["hyprctl", "activewindow", "-j"], FOUND)]


def test_the_study_tracker_asks_on_your_session(monkeypatch):
    ran = programs(monkeypatch, '{"title": "algebra.pdf"}')
    assert study.active_title() == "algebra.pdf" and ran[0][1] == FOUND


def test_the_idle_probe_reads_the_cursor_on_your_session(monkeypatch):
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr(session_env, "env", lambda: dict(FOUND))
    seen = []

    def run(args, **kw):
        seen.append((args, kw.get("env")))
        return type("R", (), {"ok": True, "out": "1, 2"})()

    monkeypatch.setattr(idle.proc, "run", run)
    probe = idle.IdleProbe(platform="linux", read=lambda p: "")
    assert probe.env["HYPRLAND_INSTANCE_SIGNATURE"] == "sig9"
    assert probe._watch(None) == 0 and seen == [(["hyprctl", "cursorpos"], FOUND)]


def test_the_browser_opens_on_your_session(monkeypatch):
    spawned = []
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr(session_env, "env", lambda: dict(FOUND))
    monkeypatch.setattr(opener, "which", lambda n: "/usr/bin/xdg-open")
    monkeypatch.setattr(opener, "spawn", lambda argv: spawned.append(argv))
    assert opener.open_url("https://example.org/") == (True, "") and spawned == [["xdg-open", "https://example.org/"]]


# ------------------------------------------------------------------------------------------------- the phone
def on(app, *sensors):
    for s in sensors:
        app.settings.set(f"mind.senses.phone.{s}", True)


@pytest.fixture
def app(env, monkeypatch):
    monkeypatch.setattr(mind, "on", lambda a: True)
    return env.app


def ms(ago: float = 0.0) -> int:
    return int((time.time() - ago) * 1000)


def row(app, sid: str, **kw) -> dict:
    return next(r for r in console.senses(app, **kw)["rows"] if r["id"] == sid)


def test_a_screen_reading_is_two_rows_counted_once(app):
    on(app, "screen")
    phone.ingest(app, {"bins": [{"s": "screen", "t": ms(), "unlocks": 3, "on_min": 15}]})
    rows = store.events(app, "phone:screen")
    assert sorted((r["kind"], r["n"]) for r in rows) == [("on_min", 15.0), ("unlocks", 3.0)]
    assert store.events(app, "phone:screen", kind="unlocks")[0]["n"] == 3  # the pickups breaks and touch read
    screen = row(app, "phone:screen")
    assert screen["today"] == 1 and screen["value"] == "used 15 min in the last 15, 3 unlocks"
    assert screen["state"] == "working"
    copy = row(app, "phone:screen", values=False)
    assert "value" not in copy and copy["state"] == "working"  # the phone's copy: never what was read


def test_a_place_keeps_its_direction_and_label(app):
    on(app, "places")
    phone.ingest(app, {"bins": [{"s": "places", "t": ms(60), "event": "arrive", "label": "Home"}]})
    phone.ingest(app, {"bins": [{"s": "places", "t": ms(), "event": "leave", "label": "Home"}]})
    got = [(r["kind"], r["target"]) for r in store.events(app, "phone:places")]
    assert got == [("arrive", "Home"), ("leave", "Home")]
    x = {}
    stimulation._phone(app, time.time(), x)
    assert x["place"] == 0.0  # leaving home isn't being home


def test_dropped_senses_are_ignored_not_refused(app):
    on(app, "charging")
    for s in ("steps", "usage", "wifi"):
        app.settings.set(f"mind.senses.phone.{s}", True)  # left over from before
    code, out = phone.ingest(
        app,
        {"bins": [{"s": "steps", "t": ms(), "total": 9}, {"s": "usage", "t": ms(), "min": 9},
                  {"s": "wifi", "t": ms(), "id": "a1b2c3d4e5f6"}, {"s": "charging", "t": ms(), "on": 1}]},
    )  # fmt: skip
    assert code == 200 and out == {"ok": True, "kept": 1}
    assert not store.events(app, "phone:steps") and not store.events(app, "phone:wifi")
    said = app.modules["mind"].senses_cmd(Incoming("/senses", via="terminal"), "")
    assert "steps" not in said and "wifi" not in said
    old = time.time() - 9 * 86400
    store.add(app, "phone:wifi", "id", "a1b2c3d4e5f6", t=old)
    store.rollup(app)
    day = time.strftime("%Y-%m-%d", time.localtime(old))
    assert store.totals(app, "phone:wifi", day) == {} and not store.events(app, "phone:wifi")  # expired, not folded


def notified(app) -> int:
    return len([e for e in app.events.tail(500) if e.get("kind") == "notified"])


def test_a_quiet_sense_says_so_once(app):
    on(app, "light", "charging", "motion")
    app.enable("mind")
    old = time.time() - 3 * 86400
    store.add(app, "phone:light", "band", "dim", t=old)  # from before 0.10.7: only its rows
    states = liveness.states(app)
    assert states["phone:light"]["state"] == "quiet" and states["phone:motion"]["state"] == "never"
    assert liveness.quiet_line(app) == ""  # the phone itself has said nothing: its senses aren't judged
    phone.ingest(app, {"bins": [{"s": "charging", "t": ms(), "on": 0}]})
    line = liveness.quiet_line(app)
    assert line.startswith("gone quiet: phone light (since ") and "motion" not in line  # it never worked
    check = app.modules["mind"].health_check()
    assert check.probe(False) == (False, line) and not check.urgent and not check.deadlines
    said, _ = app.health.command("")
    assert said.count("gone quiet") == 1
    sent = notified(app)
    for _ in range(2):
        assert app.health.decide(app.health.evaluate(only="mind"))["told"] == []  # never a message of its own
    assert notified(app) == sent
    app.settings.set("mind.senses.quiet_line", False)
    assert app.modules["mind"].health_check() is None


def test_nothing_happening_is_a_reading_not_silence(app):
    on(app, "screen", "headphones", "alarm")
    for t in (ms(2 * 86400), ms()):  # no unlocks, nothing plugged in, no alarm set: the readings still arrive
        bins = [
            {"s": "screen", "t": t, "unlocks": 0, "on_min": 0},
            {"s": "headphones", "t": t, "on": 0},
            {"s": "alarm", "t": t, "at": 0},
        ]
        phone.ingest(app, {"bins": bins})
    assert {r["state"] for k, r in liveness.states(app).items() if k.startswith("phone:")} == {"working"}
    assert "phone" not in liveness.quiet_line(app)


def test_places_without_a_crossing_is_working_not_quiet(app):
    on(app, "places", "charging")
    phone.ingest(app, {"bins": [{"s": "places", "t": ms(2.5 * 86400), "event": "arrive", "label": "Library"}]})
    phone.ingest(app, {"bins": [{"s": "status", "t": ms(), "places": "ok"}, {"s": "charging", "t": ms(), "on": 1}]})
    got = liveness.states(app)["phone:places"]
    assert got["state"] == "working" and liveness.words(got).startswith("working: no crossing since ")
    assert liveness.quiet_line(app) == ""
    time.sleep(0.01)
    phone.ingest(app, {"bins": [{"s": "status", "t": ms(), "places": "location"}]})
    got = liveness.states(app)["phone:places"]
    assert got["state"] == "needs" and "location allowed all the time" in liveness.words(got)
    line = liveness.quiet_line(app)
    assert "phone places (needs a permission: location" in line and "Library" not in line
    time.sleep(0.01)
    phone.ingest(app, {"bins": [{"s": "status", "t": ms(), "places": "ok"}]})
    assert liveness.states(app)["phone:places"]["state"] == "working"


def test_places_never_crossed_and_from_an_old_days_total(app):
    on(app, "places")
    assert liveness.words(liveness.states(app)["phone:places"]) == "never"
    phone.ingest(app, {"bins": [{"s": "status", "t": ms(), "places": "ok"}]})
    assert liveness.words(liveness.states(app)["phone:places"]) == "working: no crossing yet"
    store.forget(app, "phone:places", today_only=False)
    store.bump(app, "2026-12-01", "phone:places", "event:Library", 1)  # only a day's total is left
    assert liveness.words(liveness.states(app)["phone:places"]) == "no crossing since Tue 01 Dec"


def test_needs_a_permission_until_the_phone_stops_saying_so(app):
    on(app, "motion", "light")
    phone.ingest(app, {"bins": [{"s": "status", "t": ms(), "motion": "activity", "light": "nonsense"}]})
    got = liveness.states(app)
    assert got["phone:motion"]["state"] == "needs" and "physical activity" in liveness.words(got["phone:motion"])
    assert got["phone:light"]["state"] == "never"
    time.sleep(0.01)
    phone.ingest(app, {"bins": [{"s": "motion", "t": ms(), "state": "still", "min": 15}]})
    assert liveness.states(app)["phone:motion"]["state"] == "working"


def test_latest_readings_are_only_on_the_dashboard(app):
    on(app, "light")
    phone.ingest(app, {"bins": [{"s": "light", "t": ms(), "band": "dark"}]})
    assert row(app, "phone:light")["value"] == "dark"
    cmd = app.modules["mind"].senses_cmd
    for via in ("terminal", "setup", "telegram", "app", "voice"):  # a reply can be kept in a chat the AI reads
        said = cmd(Incoming("/senses", via=via), "")
        assert "phone light: on: working" in said and "dark" not in said, via
    app.settings.set("mind.senses.state", False)
    assert "working" not in cmd(Incoming("/senses", via="terminal"), "")
    assert "state" not in console.senses(app)["rows"][0]


def test_your_activity_is_quiet_only_with_a_session(app, monkeypatch):
    app.settings.set("mind.senses.activity", True)
    store.mark(app, "activity", time.time() - 2 * 86400, "kitty")
    monkeypatch.setattr(app.health, "awake_s", lambda a, b: b - a)
    monkeypatch.setattr(liveness, "_session", lambda: False)
    assert "your activity" not in liveness.quiet_line(app)
    monkeypatch.setattr(liveness, "_session", lambda: True)
    assert "your activity" in liveness.quiet_line(app)
    monkeypatch.setattr(app.health, "awake_s", lambda a, b: 3600.0)  # the computer was off: nothing to report
    assert "your activity" not in liveness.quiet_line(app)


def test_turning_its_own_machine_off_forgets_only_that(app):
    on(app, "charging")
    phone.ingest(app, {"bins": [{"s": "charging", "t": ms(), "on": 1}]})
    app.modules["mind"].senses_cmd(Incoming("/senses", via="terminal"), "off intero")
    assert store.events(app, "phone:charging")  # (it used to wipe every sense's readings)
