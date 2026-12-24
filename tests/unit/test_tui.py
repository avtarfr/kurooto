"""Kurooto's screen in the terminal (kurooto/tui): what its pages say, the brain, and the screen itself driven through
Textual's test pilot with a stand-in for the running Kurooto. No network, no real terminal."""

import asyncio
import json
import time

import pytest
from textual.widgets import Button, Input, Markdown, OptionList, Static

from kurooto.core import palette
from kurooto.tui import pages
from kurooto.tui.app import Ask, Composer, EyeView, Home, Page, Pick, Said, parts, pasted_file, soft, tones
from kurooto.tui.brain import WORK, Brain, work_of
from kurooto.tui.client import Client, Offline, guide
from kurooto.tui.eyes import Eyes


class Fake(Client):
    """Answers as the dashboard's API does, and keeps what was posted."""

    def __init__(self, up=True):
        super().__init__("http://127.0.0.1:1/", "k")
        self.up, self.posts, self.refuse, self.working = up, [], "", []
        self.msgs = [
            {"id": "a1", "from": "you", "text": "hi", "at": time.time(), "session": "main"},
            {
                "id": "a2",
                "from": "kurooto",
                "text": "[Claude Code · low] hi\nSee notes.md\nClaude Code · sonnet · 2 s · did nothing",
                "at": time.time(),
                "buttons": [{"label": "Undo"}],
                "session": "main",
            },
        ]
        self.sessions = [{"id": "main", "title": "Kurooto"}, {"id": "b" * 16, "title": "Glaciers", "unread": 3}]

    def listen(self, got):
        got({"t": "line", "up": self.up})

    def ask(self, path, body=None, timeout=30):
        if not self.up:
            raise Offline
        if body is not None:
            self.posts.append((path, body))
            if self.refuse:
                return {"ok": False, "note": self.refuse}
            if path == "modules/enable":
                return {"results": {i: {"ok": True, "message": "Quiz is on"} for i in body["ids"]}}
            if path == "chat/op" and body["op"] == "session.new":
                self.sessions.append({"id": body["session"], "title": ""})
            return {"ok": True}
        if path.startswith("chat/thread"):
            return {"ok": True, "msgs": self.msgs if path.endswith("=main") else []}
        return {
            "chat": {"sessions": self.sessions, "name": "Kurooto", "fresh": True, "tools": {}, "working": self.working},
            "chat/commands": {"commands": [{"name": "ring", "help": "a panel"}, {"name": "help", "help": "all"}]},
            "state": {"modules": [{"id": "quiz", "title": "Quiz", "description": "Asks you.", "privacy": "Stays."}]},
            "settings": {
                "sections": [
                    {
                        "section": "terminal",
                        "values": {"font_size": 11, "screen": True, "top": "tab"},
                        "defaults": {"font_size": 11},
                        "choices": {"top": [["tab", "a tab"], ["off", "off"]]},
                    }
                ]
            },
        }.get(path, {})


def drive(steps, fake=None, size=(150, 44), **kw):
    """Run the screen and hand it to steps(app, pilot)."""
    fake = fake or Fake()
    app = Home(fake, **kw)

    async def go():
        async with app.run_test(size=size) as p:
            await settle(p)
            await steps(app, p)

    asyncio.run(go())
    return fake


async def settle(p):
    for _ in range(4):
        await p.pause(0.05)
    await p.app.workers.wait_for_complete([w for w in p.app.workers if w.group in ("list", "thread", "page", "send")])
    await p.pause(0.05)


# --------------------------------------------------------------------------------------------------- the pages
def test_every_page_has_a_letter_of_its_own_in_its_word():
    letters = [k for _, _, k in pages.PAGES]
    assert len(set(letters)) == len(letters) and all(k in says for _, says, k in pages.PAGES)
    assert set(pages.EMPTY) == {key for key, _, _ in pages.PAGES} - {"chat", "today"}


def test_settings_say_their_values_and_are_a_to_z():
    secs = [
        {
            "section": "terminal",
            "values": {"tabs": ["home"], "font_size": 11, "screen": True, "top": "tab", "secret_new": 1},
            "defaults": {"font_size": 11},
            "choices": {"top": [["tab", "a tab"]]},
        }
    ]
    rows = pages.settings(secs, guide())
    assert [r.title for r in rows] == sorted((r.title for r in rows), key=str.lower) and len(rows) == 4
    by = {r.id: r for r in rows}
    assert "terminal.secret_new" not in by  # nothing explains it
    assert by["terminal.screen"].acts[0].body == {"key": "terminal.screen", "value": False}
    assert by["terminal.top"].acts[0].pick and by["terminal.font_size"].acts[0].kind == "number"
    assert by["terminal.tabs"].acts[0].kind == "json" and "**Values**" in by["terminal.tabs"].detail
    assert [a.label for a in by["terminal.font_size"].acts] == ["Change", "Reset"]


def test_search_puts_what_is_named_so_first():
    rows = [pages.Row("h", "Heading", head=True), pages.Row("a", "Apple", detail="like a pear"), pages.Row("b", "Pear")]
    assert [r.id for r in pages.match(rows, "PEAR")] == ["b", "a"]
    assert pages.match(rows, " ") == rows and pages.match(rows, "plum") == []


def test_chats_are_grouped_as_on_the_dashboard():
    lst = {
        "tools": {"agent": True},
        "projects": [{"slug": "ice", "title": "Ice", "threads": True}, {"slug": "x", "title": "X"}],
        "working": ["t1"],
        "sessions": [
            {"id": "main", "title": "Kurooto"},
            {"id": "m", "project": "ice", "role": "main"},
            {"id": "t1", "project": "ice", "role": "thread", "title": "Read", "state": "ready"},
            {"id": "t2", "project": "ice", "role": "thread", "title": "Old", "state": "done"},
            {"id": "c", "title": "Loose", "project": "x", "unread": 200},
            {"id": "z", "title": "Away", "archived": True},
        ],
    }
    rows = pages.chats(lst)
    assert [r.id for r in rows] == ["boss:", "h-ice", "m", "t1", "h-chats", "main", "c"]
    assert rows[3].mark == "◐" and rows[-1].note == "99"


def test_waiting_has_a_button_for_each_answer():
    chat = {"waiting": [{"id": "q", "title": "Kurooto", "text": "Tea?", "buttons": [{"label": "Yes"}], "reply": True}]}
    rows = pages.waiting(chat, {"proposals": 1, "held": [{"text": "later"}]})
    assert rows[0].title == "Tea?" and [a.label for a in rows[0].acts] == ["Yes", "Reply", "Dismiss"]
    assert rows[0].acts[0].body == {"item": "q", "button": 0}
    assert rows[1].title == "1 change to look at" and rows[2].note == "held"


def test_pages_take_what_is_missing():
    assert pages.features({}) == pages.jobs({}) == pages.schedule({}) == pages.memory({}) == pages.plugins({}, {}) == []
    assert "Nothing is planned" in pages.today({}, {})
    assert pages.projects({"projects": [{"slug": "a", "title": "A", "memory": 2}]}, [])[0].detail.endswith(
        "2 things remembered"
    )


def test_your_own_text_cannot_change_a_page():
    row = pages.projects({"projects": [{"slug": "a", "title": "[x](http://e.example) *b*"}]}, [])[0]
    assert "\\[x\\]" in row.detail and "\\*b\\*" in row.detail


# --------------------------------------------------------------------------------------------------- the brain
def test_the_brain_is_drawn_and_lights_up_only_where_something_happened():
    b = Brain()
    assert len(b.points) > 10_000
    calm = b.rows(3, 44, 17, now=100.0)
    assert len(calm) == 17 and all(sum(len(t) for t, _ in r) == 44 for r in calm)
    assert sum(ch not in " " for r in calm for t, _ in r for ch in t) > 200
    b.spark("think", 100.0)
    b.spark("nonsense", 100.0)
    assert b.rows(3, 44, 17, now=100.5) != calm and b.rows(3, 44, 17, now=120.0) == calm
    assert b.rows(3, 0, 0, now=1.0) == []


def test_what_happens_has_its_place():
    assert work_of("job_done") == "think" and work_of("notes_synced") == "memory" and work_of("x") == "feel"
    assert all(len(v) == 3 for v in WORK.values())


# ------------------------------------------------------------------------------------------------ small things
def test_an_answer_shows_without_its_label_and_with_its_receipt_apart():
    text, receipt = parts("[Claude Code · low] hi\nYes.\n\nClaude Code · sonnet · low · 2 s · did nothing")
    assert text == "Yes." and receipt.startswith("Claude Code")
    assert parts("a · b") == ("a · b", "") and parts("[x] only line") == ("[x] only line", "")


def test_line_breaks_stay():
    assert soft("a\nb\n\nc") == "a  \nb\n\nc" and soft("|a|\n|b|") == "|a|\n|b|"
    fence = chr(96) * 3
    assert soft(f"{fence}\na\nb\n{fence}") == f"{fence}\na\nb\n{fence}"


def test_a_dropped_file_is_told_from_text(tmp_path):
    f = tmp_path / "my notes.pdf"
    f.write_bytes(b"x")
    for said in (str(f), f"'{f}'", str(f).replace(" ", "\\ "), "file://" + str(f).replace(" ", "%20")):
        assert pasted_file(said) == f
    assert pasted_file("hello") is None and pasted_file(f"{f}\nmore") is None and pasted_file("/no/such") is None


@pytest.mark.parametrize("sent", ["\x1b{}", "\x1b[{n};3u"])
def test_every_alt_letter_arrives_in_old_and_new_terminals(sent):
    from textual import _xterm_parser as xp

    from kurooto.tui.app import plain_alt

    plain_alt()
    for _, _, k in pages.PAGES:
        p = xp.XTermParser()
        got = list(p.feed(sent.format(k, n=ord(k))))
        time.sleep(0.12)
        got += list(p.tick())
        assert [e.key for e in got] == [f"alt+{k}"]


# -------------------------------------------------------------------------------------------------- the screen
def test_you_talk_to_kurooto():
    async def steps(app, p):
        assert app.focused is app.query_one(Composer) and len(app.query(Said)) == 2
        await p.press("h", "e", "y", "shift+enter", "u", "enter")
        await settle(p)
        assert app.query_one(Composer).text == ""
        app.client.working = ["main"]
        app.live({"t": "chat", "kind": "status", "session": "main", "state": "working", "job": "7"})
        app.live({"t": "chat", "kind": "stream", "session": "main", "text": "So"})
        await p.pause(0.7)
        assert app.query("#live") and app.query_one("#live").text == "So"
        app.client.working = []
        app.live({"t": "chat", "kind": "status", "session": "main", "state": "idle"})
        app.live({"t": "chat", "kind": "msg", "msg": {"id": "a3", "from": "kurooto", "text": "Hey", "session": "main"}})
        await settle(p)
        assert not app.query("#live") and [w.m["id"] for w in app.query(Said)] == ["a1", "a2", "a3"]
        app.live({"t": "chat", "kind": "msg", "msg": {"id": "a2", "deleted": True, "session": "main"}})
        await settle(p)
        assert [w.m["id"] for w in app.query(Said)] == ["a1", "a3"]

    sent = [b for path, b in drive(steps).posts if path == "chat/send"]
    assert sent == [{"session": "main", "text": "hey\nu", "reply": ""}]


def test_nothing_typed_is_lost_when_it_does_not_go_through():
    async def steps(app, p):
        app.client.refuse = "The chat is off."
        await p.press("h", "i", "enter")
        await settle(p)
        assert app.query_one(Composer).text == "hi" and app.query_one("#say").display

    drive(steps)


def test_slash_lists_every_command_and_fills_it_in():
    async def steps(app, p):
        menu = app.query_one("#slash", OptionList)
        await p.press("slash")
        assert menu.display and menu.option_count == 2
        await p.press("r", "enter")
        assert app.query_one(Composer).text == "/ring " and not menu.display

    assert not [1 for path, _ in drive(steps).posts if path == "chat/send"]


def test_a_button_under_a_message_and_a_new_chat():
    async def steps(app, p):
        app.query_one("#b-a2-0", Button).press()
        await settle(p)
        await p.press("ctrl+n")
        await settle(p)
        await p.pause(0.2)
        assert len(app.sid) == 16 and app.query("#hello")

    posts = drive(steps).posts
    assert ("chat/button", {"msg": "a2", "n": 0}) in posts
    assert any(path == "chat/op" and b["op"] == "session.new" for path, b in posts)


def test_features_turn_on_and_settings_change():
    async def steps(app, p):
        await p.press("alt+f")
        await settle(p)
        await p.press("enter")
        await settle(p)
        assert app.page == "features"
        await p.press("alt+s")
        await settle(p)
        page = app.query_one("#page-settings", Page)
        assert [r.id for r in page.rows] and app.focused in page.query(OptionList)
        await p.press("slash", *"text size", "enter")
        assert page.row.id == "terminal.font_size"
        await p.press("enter")
        await p.pause(0.1)
        assert isinstance(app.screen, Ask)
        app.screen.query_one(Input).value = "big"
        await p.press("enter")
        await p.pause(0.1)
        assert not [1 for path, _ in app.client.posts if path == "settings"]  # not a number: nothing is changed
        await p.press("enter")
        await p.pause(0.1)
        app.screen.query_one(Input).value = "13"
        await p.press("enter")
        await settle(p)
        await p.press("escape")
        assert app.page == "chat"

    posts = drive(steps).posts
    assert ("modules/enable", {"ids": ["quiz"]}) in posts
    assert ("settings", {"key": "terminal.font_size", "value": 13}) in posts


def test_a_setting_with_choices_is_picked_from_a_list():
    async def steps(app, p):
        act = pages.Act(
            "Change", "settings", {"key": "k"}, ask="Where", into="value", value="b", pick=[["a", "A"], ["b", "B"]]
        )
        app.do(act)
        await p.pause(0.1)
        assert isinstance(app.screen, Pick)
        await p.press("up", "enter")
        await settle(p)
        app.do(act)
        await p.pause(0.1)
        await p.press("escape")
        await settle(p)

    assert [b for path, b in drive(steps).posts if path == "settings"] == [{"key": "k", "value": "a"}]


def test_life_goes_on_behind_an_open_box():
    async def steps(app, p):
        app.push_screen(Ask("A question", "x"))
        await p.pause(0.1)
        app.client.sessions.append({"id": "n1", "title": "New one"})
        new = {"id": "a9", "from": "kurooto", "text": "Hey", "session": "main"}
        app.client.msgs.append(new)
        app.live({"t": "chat", "kind": "msg", "msg": new})
        app.live({"t": "chat", "kind": "status", "session": "main", "state": "working", "job": "7"})
        app.live({"t": "chat", "kind": "stream", "session": "main", "text": "So"})
        app.live({"t": "event", "kind": "job_done", "ts": "2026-12-22T10:00:00"})
        app.live({"t": "body", "jobs": [], "cells": [], "sys": {"cpu": 0.1}, "schedule": []})
        app.live({"t": "line", "up": False})
        app.live({"t": "line", "up": True})
        app.paint({"--accent": "#abcdef"})
        await settle(p)
        await p.pause(0.7)
        await p.press("alt+f", "ctrl+n", "alt+x")
        await settle(p)
        assert isinstance(app.screen, Ask) and app.page == "chat"
        await p.press("escape")
        await settle(p)
        await p.pause(0.3)
        assert "a9" in [w.m["id"] for w in app.query(Said)]

    drive(steps)


def test_an_alt_key_never_types_its_letter():
    from textual import events

    async def steps(app, p):
        app.post_message(events.Key("alt+t", "t"))  # as a terminal without kitty's keys sends it
        await settle(p)
        assert app.page == "today" and app.query_one(Composer).text == ""

    drive(steps)


def test_it_says_when_kurooto_is_not_running_and_comes_back():
    async def steps(app, p):
        assert app.query_one("#off").display
        await p.press("h", "i", "enter")
        await p.pause(0.2)
        assert app.query_one(Composer).text == "hi"
        app.client.up = True
        app.live({"t": "line", "up": True})
        await settle(p)
        assert not app.query_one("#off").display and len(app.query(Said)) == 2

    drive(steps, Fake(up=False))


def test_the_brain_has_its_switches_and_narrow_windows_keep_the_chat():
    async def off(app, p):
        assert not app.query("#brain, #eyes, #doing") and app.query("#clock")
        app.live({"t": "event", "kind": "job_done", "ts": "2026-12-22T10:00:00"})
        app.live({"t": "body", "jobs": [], "cells": [], "sys": {"cpu": 0.1}, "schedule": []})
        app.tick()

    async def still(app, p):
        view = app.query_one("#brain")
        at = view.step
        await p.pause(0.5)
        assert view.step == at

    async def small(app, p):
        assert not app.query_one("#side").display and not app.query_one("#chats").display
        assert app.query_one("#log").size.width > 50
        assert time.strftime("%H:") in str(app.query_one("#due", Static).render())  # the time is still there

    drive(off, brain=False, eyes=False)
    drive(still, motion=False, eyes=False)
    drive(small, size=(70, 24))


def test_the_brain_and_the_eyes_are_there_together_and_leave_room_for_your_day():
    async def steps(app, p):
        brain, eyes = app.query_one("#brain"), app.query_one("#eyes")
        assert brain.display and eyes.display and brain.region.bottom <= eyes.region.y
        assert brain.size.height >= 15 and eyes.size.height >= 12
        app.live({"t": "event", "kind": "notes_synced"})
        assert "memory" in brain.brain.sparks and "memory" in eyes.brain.sparks  # one light, in both
        roomy = brain.size.height + eyes.size.height
        run = [{"id": i, "title": f"Request {i}", "status": "running"} for i in range(3)]
        app.board = {"today": {"items": [{"at": "23:59", "what": f"Thing {i}", "kind": "event"} for i in range(6)]}}
        app.live({"t": "body", "jobs": run, "cells": [], "sys": {"cpu": 0.1}, "schedule": []})
        await p.pause()
        side, day = app.query_one("#side"), app.query_one("#next")
        assert "Thing 5" in str(day.render()) and day.region.bottom <= side.region.bottom  # nothing is cut off
        assert brain.display and brain.size.height + eyes.size.height < roomy
        await p.resize_terminal(198, 38)  # too low for both with a day like that
        await p.pause()
        assert eyes.display and not brain.display
        await p.resize_terminal(198, 30)
        await p.pause()
        assert not eyes.display and not brain.display
        app.live({"t": "line", "up": False})
        app.draw_doing()
        assert not brain.turning  # it isn't running, so nothing turns

    drive(steps, size=(198, 47))
    drive(lambda app, p: alone(app, "#brain", "#eyes"), size=(198, 47), eyes=False)
    drive(lambda app, p: alone(app, "#eyes", "#brain"), size=(198, 47), brain=False)


async def alone(app, there, gone):
    assert app.query_one(there).size.height == 20 and not app.query(gone)


def test_its_eyes_follow_you_and_shut_when_it_sleeps():
    async def steps(app, p):
        view = app.query_one(EyeView)
        box = view.region
        await p.hover("#chats", offset=(2, 30))
        assert view.brain.tx < -0.3 and view.brain.ty > 0
        await p.press(*"hey")  # what you type is down and to the left of it
        assert view.brain.tx < -0.3 and view.brain.ty > 0.1
        view.glance(box.right + 40, box.y)
        assert view.brain.tx > 0.3 and view.brain.ty < 0
        app.live({"t": "mind", "kind": "status", "on": True, "asleep": True, "look": {"status": True}})
        app.draw_doing()
        assert 0 < view.brain.want < 1  # someone's there: half open
        view.seen = 0
        app.draw_doing()
        assert view.brain.want == 0 and "asleep" in str(app.query_one("#doing", Static).render())
        app.live({"t": "mind", "kind": "status", "asleep": False})
        app.live({"t": "event", "kind": "notes_synced"})
        app.draw_doing()
        assert view.brain.want == 1 and "notes, memory" in str(app.query_one("#doing", Static).render())

    drive(steps)


def drawn(eyes, w=44, h=20, now=100.0):
    rows = eyes.rows(w, h, now)
    assert len(rows) == h and all(len("".join(t for t, _ in r)) == w for r in rows)
    return "\n".join("".join(t for t, _ in r) for r in rows)


def test_the_eyes_are_drawn_in_plain_characters_at_every_size():
    e = Eyes()
    e.open, e.next_blink, e.born = 1.0, 1e12, 1.0
    for h in range(13, 21):  # wherever the ring is, all ten small eyes are whole, one for each kind of work
        for turn in range(30):
            e.turn = turn / 3
            pic = drawn(e, 46, h)
            assert pic.isascii() and pic.count("< (|) >") == len(WORK) and "@" in pic, (h, turn)
            assert pic.count(".---.") == pic.count("'---'") == len(WORK)
    e.gx = 1.0
    assert drawn(e).count("<  (|)>") == len(WORK)
    for w in WORK:  # each one's light is seen, wherever the ring is
        e.sparks = {w: 99.9}
        for turn in range(12):
            e.turn = turn / 2
            assert drawn(e).count("(O)") == 1, (w, turn)
    e.sparks, e.open = {}, 0.0
    assert drawn(e).count("'-...-'") == len(WORK) and "@" not in drawn(e)
    for w, h in ((10, 4), (24, 8), (60, 30), (3, 1)):
        drawn(e, w, h)
    e.gx, e.open = 0.0, 1.0
    for _ in range(40):  # nothing crosses the slit, and there's no glint in the iris: only its threads
        e.turn += 0.3
        rows = drawn(e).split("\n")[9:11]
        assert all(line[21:23] == "  " and set(line[16:28]) <= set("-\\|/# ") for line in rows)


def test_the_eyes_rest_when_nothing_changes():
    e = Eyes()
    for i in range(60):
        e.step(100.0 + i / 10, moving=False)
    assert not any(e.step(106.0 + i / 10, moving=False) for i in range(50))
    e.spark("act", 111.0)
    assert e.step(111.1, moving=False)


def test_the_time_in_big_figures():
    assert pages.figures("10:47") == ["▀█  █▀█ ▄ █ █ ▀▀█", " █  █ █ ▄ ▀▀█   █", "▀▀▀ ▀▀▀     ▀   ▀"]


@pytest.mark.parametrize("name", [n for n in palette.NAMES if n != "system"])
def test_everything_can_be_told_apart_in_every_palette(name):
    look = {k.lstrip("-"): v for k, v in palette.variables(name, "dark").items()}
    t, c = tones(look), palette.contrast
    assert c(t["fg"], t["bg"]) >= 7 and c(t["fg"], t["band"]) >= 7
    assert (
        min(c(t[n], t[b]) for n in ("dim", "you", "accent-text", "warn", "bad", "ok", "link") for b in ("bg", "band"))
        >= 5
    )
    assert (
        c(t["on-sel"], t["sel"]) >= 6 and c(t["dim"], t["sel"]) >= 4.5 and c(t["accent-contrast"], t["accent"]) >= 4.5
    )
    assert c(t["band"], t["bg"]) >= 1.29 and c(t["edge"], t["bg"]) >= 2.39 and c(t["sel"], t["bg"]) >= 1.89


def test_a_formula_is_drawn_in_a_message():
    async def steps(app, p):
        app.live({"t": "chat", "kind": "msg", "msg": {"id": "f1", "from": "kurooto", "session": "main",
                  "text": "So\n\n$$\\frac{a}{b} = c$$\n\nwith $x_i$."}})  # fmt: skip
        await settle(p)
        box = app.query_one("#m-f1 Formula")
        assert str(box.render()).split("\n") == [" a", "─── = c", " b"] and box.size.height == 3
        odd = "\\frac{a}{ " + "wide " * 60 + "end"  # it can't be read: all of it is shown as it was written
        app.live({"t": "chat", "kind": "msg", "msg": {"id": "f2", "from": "kurooto", "session": "main",
                  "text": "$$" + odd + "$$"}})  # fmt: skip
        await settle(p)
        box = app.query_one("#m-f2 Formula")
        lines = str(box.render()).split("\n")
        assert " ".join(lines) == odd and box.size.height == len(lines) > 1

    drive(steps)


def test_colours_follow_the_dashboard():
    async def steps(app, p):
        app.paint({"--bg": "#101010", "--accent": "#abcdef", "--x": "red"})
        await p.pause(0.1)
        assert app.k["accent"] == "#abcdef" and app.screen.styles.background.hex.lower() == "#101010"

    drive(steps)


@pytest.mark.parametrize("page", [key for key, _, _ in pages.PAGES])
def test_every_page_opens(page):
    async def steps(app, p):
        app.action_page(page)
        await settle(p)
        assert app.query_one(f"#page-{page}").display and sum(w.display for w in app.query(".page")) == 1

    drive(steps)


def test_the_guide_is_read():
    assert guide()["settings"]["terminal.screen"]["name"] and json.dumps(guide())[:1] == "{"


def test_ctrl_k_says_which_project_a_chat_is_in():
    async def steps(app, p):
        app.chat_rows = [pages.Row("h-ring", "Ring model", head=True), pages.Row("r1", "Main chat"),
                         pages.Row("h-chats", "Chats", head=True), pages.Row("c1", "Glaciers")]  # fmt: skip
        got = {c.title: c.help for c in app.get_system_commands(app.screen)}
        assert got["Chat: Main chat"] == "Open this chat, in Ring model" and got["Chat: Glaciers"] == "Open this chat"

    drive(steps)


def test_its_eyes_shut_and_the_pages_say_so_when_it_isnt_running():
    async def steps(app, p):
        app.live({"t": "line", "up": False})
        app.draw_doing()
        assert app.query_one(EyeView).brain.want == 0 and "not running" in str(app.query_one("#doing", Static).render())
        page = Page("jobs")
        await app.mount(page)
        page.show([])
        assert page.query_one(Markdown).source == pages.AWAY
        app.up = True
        page.open(None)
        assert page.query_one(Markdown).source == pages.EMPTY["jobs"]

    drive(steps)
