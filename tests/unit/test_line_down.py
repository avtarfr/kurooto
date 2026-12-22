# ruff: noqa: F811 (the shared fixtures are imported by name)
"""The call line down (0.10.8, modules/calls/outage.py): told on this computer after calls.line_warn_min minutes, one
line when it's back, messages for the phone kept and sent in order, and an alarm ringing here."""

from __future__ import annotations

import time

import pytest

from kurooto.core.state import jload, jsave
from kurooto.modules.calls import outage as om
from tests.unit.test_app_first import nobot, wait_for  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (which it is built on)

PLAY = om.play  # the real one (tests/conftest.py silences it)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        return self.t


@pytest.fixture
def line(nobot, monkeypatch):  # noqa: F811
    """The line can be taken down and brought back; desktop pop-ups are kept in line.pops."""
    app, calls = nobot.app, nobot.calls
    clock = Clock()
    monkeypatch.setattr(om.time, "monotonic", clock.monotonic)
    pops: list = []
    monkeypatch.setattr(app.notifier, "_desktop", lambda msg: pops.append(msg))
    up = calls.connector.admin_later

    def down():
        calls.connector.ws = None
        calls.connector.admin_later = lambda op, then=None, **kw: False
        monkeypatch.setattr(calls, "send_phones", lambda fields: False)

    def back():
        calls.connector.ws = object()
        calls.connector.admin_later = up

    def minutes(n: int):
        for _ in range(n):
            clock.t += 60
            calls.outage.watch()

    nobot.pops, nobot.down, nobot.back, nobot.minutes, nobot.clock = pops, down, back, minutes, clock
    return nobot


def test_told_once_after_the_set_minutes_and_once_when_it_is_back(line):
    app, calls = line.app, line.calls
    line.down()
    calls.outage.watch()  # the first look: down since now
    line.minutes(9)
    assert not line.pops and calls.outage.notice() is None
    line.minutes(1)
    assert [m.local for m in line.pops] == [True]
    text = line.pops[0].text
    assert text.startswith("Your phone can't be reached: the call line is down since ")
    assert text.endswith("Messages wait and go out when it's back.")
    assert calls.outage.notice() == text
    assert app.ask.ask("Still on for lunch?", why="asked")
    line.minutes(30)
    assert len([m for m in line.pops if m.why == "calls.line_down"]) == 1
    line.ops.clear()
    line.back()
    calls.state_message()  # what the connector sends on connecting
    assert line.pops[-1].text == "Your phone can be reached again. 1 message that waited went out."
    assert calls.outage.notice() is None
    calls.state_message()
    assert line.pops[-1].text.startswith("Your phone can be reached") and len(line.pops) < 5


def test_a_short_drop_says_nothing(line):
    calls = line.calls
    line.down()
    calls.outage.watch()
    line.minutes(5)
    line.back()
    calls.state_message()
    calls.outage.watch()
    assert not line.pops


@pytest.mark.parametrize("how", ["off", "paused", "restart", "never deployed"])
def test_no_notice_when(line, how):
    app, calls = line.app, line.calls
    if how == "off":
        app.settings.set("calls.line_warn_min", 0)
    elif how == "paused":
        app.power.current = "paused"
    elif how == "restart":
        app.restart_requested = True
    else:
        app.settings.set("calls.worker", {"url": ""})
    line.down()
    calls.outage.watch()
    line.minutes(20)
    assert not line.pops


def test_after_being_held_the_count_starts_again(line):
    calls = line.calls
    line.down()
    calls.outage.watch()
    line.clock.t += 3600  # the watch didn't run (paused): that hour isn't counted
    calls.outage.watch()
    line.minutes(5)
    assert not line.pops


def test_what_was_for_the_phone_goes_in_order_however_long_the_line_was_down(line):
    app, calls = line.app, line.calls
    line.down()
    for n in (1, 2, 3):
        app.notify(f"message {n}", kind="info", why="asked")
    app.notify("first question", kind="question", map_kind="fakeq", map_ref="a")
    app.notify("second question", kind="question", map_kind="fakeq", map_ref="b")
    ago = time.time() - 5 * 3600  # down for five hours: before 0.10.8, only the last hour's went
    for f, key in ((calls.chat.file, "msgs"), (calls.phone.file, "items")):
        d = jload(f, {})
        for x in d[key]:
            x["at"] = ago
        jsave(f, d)
    line.ops.clear()
    line.back()
    calls.state_message()
    assert [kw["msg"]["text"] for op, kw in line.ops if op == "chat-say"] == ["message 1", "message 2", "message 3"]
    asked = [kw["item"]["text"] for op, kw in line.ops if op == "notify"]
    assert asked == ["first question", "second question"]


def test_a_file_that_waited_for_the_line_comes_as_a_link(line, tmp_path, monkeypatch):
    calls = line.calls
    line.down()
    f = tmp_path / "plot.pdf"
    f.write_bytes(b"%PDF made up")
    calls.chat.send_file(f, "The plot", wait=True)
    said = calls.chat._load()[-1]
    assert "stays on your computer" in said["text"] and "when your call line is back" in said["text"]
    line.back()
    monkeypatch.setattr(calls.chat, "to_line", lambda path: ("https://line.example/file/x", ""))
    assert calls.chat.flush_files() == 1
    assert calls.chat._load()[-1]["buttons"][0]["url"] == "https://line.example/file/x"
    assert calls.chat.flush_files() == 0


def test_an_alarm_while_the_line_is_down_shows_and_rings_here(line, monkeypatch):
    calls = line.calls
    rang: list = []
    monkeypatch.setattr(om, "play", lambda app: rang.append(1))
    line.down()
    calls.ring("Wake up", alarm=True, key="alarm:x")
    here = [m for m in line.pops if m.why == "calls.line_down"]
    assert here and here[0].title == "Wake-up call" and here[0].text.startswith("Wake up")
    assert wait_for(lambda: rang) == [1]
    line.app.settings.set("calls.line_down_ring", False)
    line.pops.clear()
    calls.ring("Wake up", alarm=True, key="alarm:x")
    assert not [m for m in line.pops if m.why == "calls.line_down"] and rang == [1]


def test_a_call_the_phone_got_another_way_does_not_ring_here(line, monkeypatch):
    """The line's own connection dropped briefly, but the push reached the phone over HTTPS: only an alarm rings."""
    calls = line.calls
    rang: list = []
    monkeypatch.setattr(om, "play", lambda app: rang.append(1))
    line.down()
    monkeypatch.setattr(calls, "send_phones", lambda fields: True)
    calls.ring("A quick question", key="call:x")
    assert not rang and not [m for m in line.pops if m.why == "calls.line_down"]
    calls.ring("Wake up", alarm=True, key="alarm:x")
    assert wait_for(lambda: rang) == [1]


def test_a_call_with_the_line_up_does_not_ring_here(line, monkeypatch):
    rang: list = []
    monkeypatch.setattr(om, "play", lambda app: rang.append(1))
    line.back()
    line.calls.ring("Wake up", alarm=True, key="alarm:x")
    assert not rang and not [m for m in line.pops if m.why == "calls.line_down"]


def test_the_ring_plays_through_the_computers_player(line, monkeypatch):
    from kurooto.modules.voice import audio

    played: list = []

    class Player:
        how = "fake"

        def __init__(self, backend):
            pass

        def play(self, pcm, sr):
            played.append((len(pcm), sr))
            line.clock.t += 30  # longer than the ring

    monkeypatch.setattr(audio, "Player", Player)
    PLAY(line.app)
    assert played == [(len(om.tone()), 16000)]
    monkeypatch.setenv("KUROOTO_NO_DESKTOP", "1")
    PLAY(line.app)
    assert len(played) == 1


def test_the_board_carries_the_banner(line):
    from kurooto.web.live import Vitals

    board = Vitals.__new__(Vitals)
    board.app = line.app
    assert board._line_down() is None
    line.down()
    line.calls.outage.watch()
    line.minutes(11)
    assert board._line_down() == line.calls.outage.notice() is not None


def test_the_connector_looks_after_each_try(line, monkeypatch):
    """Nothing schedules the watch: the connector, which keeps trying, does it."""
    import asyncio

    from kurooto.modules.calls import connector as cn

    calls = line.calls
    line.down()
    looked: list = []
    stop = asyncio.Event()
    monkeypatch.setattr(calls.outage, "watch", lambda: looked.append(1) or stop.set())
    monkeypatch.setattr(cn.egress, "allow", lambda *a, **kw: (_ for _ in ()).throw(OSError("no network")))

    async def go():
        await asyncio.wait_for(cn.Connector(calls).run(stop), 10)

    asyncio.run(go())
    assert looked == [1]
