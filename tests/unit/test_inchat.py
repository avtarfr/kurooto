"""Work a command starts stays in the chat it was asked in (0.12.1, core/inchat.py), and sub-agents (arena/team.py):
who starts when, what each is told, and one answer at the end. The AIs are stand-ins."""

from __future__ import annotations

import json

import pytest

from kurooto.arena import compete, ring, team
from kurooto.core import inchat, loops, plans
from kurooto.core.state import jload, jsave
from kurooto.modules.base import Incoming
from tests.unit.test_arena import SEATS, World

CHAT = "c" * 16
HERE = {"reply_to": "app:m1", "session": CHAT}


@pytest.fixture
def w(tmp_path, monkeypatch):
    from kurooto import providers
    from kurooto.app import App

    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    a = App()
    a.settings.set("modules.enabled", ["chat", "compete", "ring"])
    for m in ("chat", "compete", "ring"):
        a.modules[m].start()
    for part in (plans, loops, team):
        part.register(a)
    chat = a.modules["chat"]
    monkeypatch.setattr(chat, "is_fresh", lambda sid: sid == "f" * 16)
    monkeypatch.setattr(chat, "_session_lives", lambda sid: True)
    monkeypatch.setattr(providers, "ready", lambda *x: True, raising=False)
    monkeypatch.setattr(loops, "seat", World._seat)
    chat.session_file(CHAT).parent.mkdir(parents=True, exist_ok=True)
    jsave(chat.session_file(CHAT), [{"user": "topics?", "assistant": "1. glaciers 2. monsoons", "at": 1}])
    yield World(a, monkeypatch)
    a.close()


def history(w):
    return jload(w.app.modules["chat"].session_file(CHAT), [])


START = {
    "plan": lambda a, q, c: plans.start(a, q, c),
    "loop": lambda a, q, c: loops.start(a, q, c),
    "agents": lambda a, q, c: team.command(a, q, c),
    "compete": lambda a, q, c: compete.start(a, q, c),
}


@pytest.mark.parametrize("how", START)
def test_the_ais_read_what_was_said_in_that_chat(w, how):
    START[how](w.app, "write about the second one", dict(HERE))
    assert w.asked and all("2. monsoons" in p for p, _ in w.asked)
    w.asked.clear()
    w.app.settings.set("chat.commands_see", False)
    START["plan"](w.app, "write about the second one", dict(HERE))
    assert w.asked and "monsoons" not in w.asked[-1][0]


def test_a_plans_card_and_work_stay_in_the_chat(w):
    plans.start(w.app, "write about the second one", dict(HERE))
    w.answer(0, "1. Read\n2. Write")
    assert w.told[-1][1]["reply_to"] == "app:m1"
    w.tap("go")
    assert w.asked[-1][1]["reply_to"] == "app:m1"  # its answer lands there
    assert w.app.modules["chat"]._job_session("j2") == CHAT


def test_a_loops_result_is_a_turn_of_the_chat_and_its_rounds_arent(w):
    loops.start(w.app, "write about the second one", dict(HERE))
    w.answer(0, "1. Write it")
    w.tap("go")
    assert w.asked[-1][1]["reply_to"] is None
    w.answer(1, "Wrote monsoons.md")
    w.answer(2, '{"done": true, "missing": [], "next": ""}')
    assert w.told[-1][1]["reply_to"] == "app:m1" and "Wrote monsoons.md" in w.told[-1][0]
    assert [h["user"] for h in history(w)] == ["topics?", "write about the second one"]
    assert history(w)[-1]["assistant"] == "Wrote monsoons.md"


def test_in_a_fresh_chat_nothing_with_tools_starts(w):
    sealed = {"reply_to": "app:m2", "session": "f" * 16}
    for how in ("plan", "loop", "agents"):
        assert START[how](w.app, "tidy my thesis folder", sealed) == inchat.FRESH
    assert w.asked == []
    compete.start(w.app, "why is the sky blue?", sealed)
    assert w.asked and all(kw.get("audience") == "fresh" for _, kw in w.asked)  # nothing of yours goes with it


def parts(*rows):
    return json.dumps({"parts": [{"name": n, "task": t, "after": a} for n, t, a in rows]})


def team_of(w, *rows):
    team.command(w.app, "compare the two topics and write it up", dict(HERE))
    w.answer(0, "Here: " + parts(*rows))


def test_nothing_starts_before_go_and_a_part_waits_for_those_it_needs(w):
    team_of(
        w, ("Glaciers", "read on glaciers", []), ("Monsoons", "read on monsoons", []), ("Compare", "compare", [1, 2])
    )
    assert len(w.asked) == 1 and "3 sub-agents" in w.told[-1][0] and "4 requests" in w.told[-1][0]
    w.tap("go")
    assert [kw["title"] for _, kw in w.asked[1:]] == ["Sub-agent: Glaciers", "Sub-agent: Monsoons"]
    assert all(kw["lane"] == "arena" and kw["quiet"] and not kw.get("text_only") for _, kw in w.asked[1:])
    w.answer(1, "ICE FACTS")
    assert len(w.asked) == 3  # Compare still waits for Monsoons
    w.answer(2, "RAIN FACTS")
    assert "ICE FACTS" in w.asked[3][0] and "RAIN FACTS" in w.asked[3][0]
    w.answer(3, "Monsoons win")
    assert w.asked[4][1]["text_only"] and "Monsoons win" in w.asked[4][0]
    w.answer(4, "Take monsoons.")
    text, kw = w.told[-1]
    assert text.startswith("Take monsoons.") and kw["reply_to"] == "app:m1"
    assert history(w)[-1] | {"at": 0} == {
        "user": "compare the two topics and write it up",
        "assistant": "Take monsoons.",
        "at": 0,
    }


def test_in_a_projects_chat_the_sub_agents_get_the_project(w, monkeypatch):
    from types import SimpleNamespace

    from kurooto.core import projectspace

    rec, _ = projectspace.create(w.app, "Glacier Flow")
    monkeypatch.setattr(
        w.app.modules["chat"], "_project_of", lambda msg, sid: (rec["slug"] if sid == CHAT else "", False)
    )
    team_of(w, ("One", "first", []), ("Two", "second", []))
    w.tap("go")
    assert all(kw["project"] == rec["slug"] for _, kw in w.asked[1:])
    got = projectspace.for_job(w.app, SimpleNamespace(lane="arena", prompt="x"), rec["slug"])
    assert got and "Glacier Flow" in got["block"]


def test_a_part_that_fails_is_named_and_the_rest_is_put_together(w):
    team_of(w, ("One", "first", []), ("Two", "second", []))
    w.tap("go")
    w.answer(1, "", ok=False)
    w.answer(2, "half of it")
    assert "could not do its part" in w.asked[3][0] and "half of it" in w.asked[3][0]


def test_stop_ends_them_and_late_answers_change_nothing(w):
    team_of(w, ("One", "first", []), ("Two", "second", []))
    w.tap("go")
    w.answer(1, "got this far")
    assert "got this far" in team.command(w.app, "stop")
    assert w.stopped == ["j3"]
    n = len(w.asked)
    w.answer(2, "late")
    assert len(w.asked) == n and team.command(w.app, "status") == "No sub-agents are at work."


def test_waits_on_itself_or_a_later_part_are_dropped():
    got = team.parts_of(parts(("A", "a", [2, 1]), ("B", "b", [1, 2, 9])), 4)
    assert [p["after"] for p in got] == [[], [0]]
    assert len(team.parts_of(parts(*[("x", "y", [])] * 9), 4)) == 4 and team.parts_of("no json", 4) == []


def test_where_it_was_asked():
    assert inchat.note(None, Incoming(text="", message_id="app:x", session="main")) == {
        "reply_to": "app:x",
        "session": "",
    }


def test_seats_are_faked():
    assert set(SEATS) == {"claude", "agy"} and ring
