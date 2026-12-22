"""Alive's one state (kurooto/alive/state.py) and how it picks a way to bring something up (alive/choose.py)."""

from __future__ import annotations

import datetime as dt

import pytest

from kurooto import alive
from kurooto.alive import choose, state
from kurooto.core import nearby
from kurooto.mind import presence_forecast, sleep
from kurooto.mind.senses import phone

T = dt.datetime(2026, 3, 4, 11, 0)


@pytest.fixture
def seen(env, monkeypatch):
    """The senses, each set by hand: desk, phone, moving, gone (the phone left a place) and asleep."""
    env.on("mind", "alive")
    (env.app.paths.state / state.FILE).unlink(missing_ok=True)  # run at night, switching it on already read "asleep"
    s = {"desk": None, "phone": None, "moving": "", "gone": None, "asleep": False}
    monkeypatch.setattr(presence_forecast, "at_desk", lambda app, t=None: s["desk"])
    monkeypatch.setattr(presence_forecast, "_phone_seen", lambda app, t: s["phone"])
    monkeypatch.setattr(phone, "moving", lambda app, now=None: s["moving"])
    monkeypatch.setattr(nearby, "phone_out", lambda app: s["gone"])
    monkeypatch.setattr(sleep, "on", lambda app: True)
    monkeypatch.setattr(sleep, "asleep", lambda app: s["asleep"])
    return s


@pytest.mark.parametrize(
    ("what", "want"),
    [
        ({}, "unknown"),
        ({"desk": False}, "away"),
        ({"desk": True}, "at_desk"),
        ({"desk": True, "gone": T.timestamp()}, "at_desk"),  # seen at the desk beats a phone that left
        ({"desk": False, "gone": T.timestamp()}, "out"),
        ({"desk": False, "phone": True}, "on_phone"),
        ({"desk": True, "phone": True}, "at_desk"),
        ({"phone": True, "moving": "walking"}, "walking"),
        ({"phone": True, "moving": "vehicle"}, "out"),
        ({"asleep": True, "desk": False}, "asleep"),
    ],
)
def test_the_senses_give_one_state_with_a_reason(env, seen, what, want):
    seen.update(what)
    r = state.read(env.app, T)
    assert r["state"] == want and r["why"]


def test_in_class_until_it_ends_and_not_when_skipped(env, seen):
    env.on("subjects")
    day = T.date()
    env.app.settings.set("subjects.list", {"la": {"name": "Linear Algebra"}})
    m = env.app.modules["subjects"]
    c = {"subject": "la", "name": "Linear Algebra", "start_dt": T, "end_dt": T + dt.timedelta(minutes=55)}
    m.classes_on = lambda d=None: [] if "la" in m.skipped(day) else [c]
    seen["desk"] = True  # the laptop is open in class: still in class
    r = state.read(env.app, T + dt.timedelta(minutes=5))
    assert r["state"] == "in_class" and r["until"] == "2026-03-04T11:55"
    assert state.read(env.app, T + dt.timedelta(minutes=55))["state"] == "at_desk"
    m.set_skip(["la"], day=day)
    assert state.read(env.app, T + dt.timedelta(minutes=5))["state"] == "at_desk"


def test_just_woke_after_a_night_only(env, seen):
    seen["asleep"] = True
    state.tick(env.app, T - dt.timedelta(hours=7))
    state.tick(env.app, T - dt.timedelta(minutes=1))
    seen.update(asleep=False, desk=True)
    assert state.tick(env.app, T)["state"] == "just_woke"
    assert state.tick(env.app, T + dt.timedelta(minutes=44))["state"] == "just_woke"
    assert state.tick(env.app, T + dt.timedelta(minutes=46))["state"] == "at_desk"
    seen["asleep"] = True  # a nap
    state.tick(env.app, T + dt.timedelta(hours=3))
    seen["asleep"] = False
    assert state.tick(env.app, T + dt.timedelta(hours=4))["state"] == "at_desk"


def test_a_change_is_told_once_with_names_only(env, seen):
    told = []
    off = state.add_listener(lambda app, now, was: told.append((was, now)))
    try:
        seen["desk"] = False
        state.tick(env.app, T)
        seen["desk"] = True
        state.tick(env.app, T + dt.timedelta(minutes=1))
        r = state.tick(env.app, T + dt.timedelta(minutes=2))
    finally:
        off()
    assert told[-1:] == [("away", "at_desk")] and r["since"] == (T + dt.timedelta(minutes=1)).timestamp()
    e = env.app.events.tail(50, {"owner_state"})[-1]
    assert (e["was"], e["state"]) == ("away", "at_desk") and "why" not in e


def test_the_page_says_which_sense_went_quiet_and_what_each_settled(env, seen, monkeypatch):
    from kurooto.mind.senses import liveness

    rows = {
        "intero": {"name": "its own machine", "state": "working", "last": 1.0, "value": "", "need": ""},
        "activity": {"name": "your activity", "state": "working", "last": 1.0, "value": "", "need": ""},
        "phone:motion": {"name": "phone motion", "state": "quiet", "last": 1.0, "value": "", "need": ""},
        "phone:headphones": {"name": "phone headphones", "state": "working", "last": 1.0, "value": "", "need": ""},
    }
    monkeypatch.setattr(liveness, "states", lambda app, now=None: rows)
    seen["desk"] = False
    state.tick(env.app, T - dt.timedelta(days=20))
    for days in (19, 1):  # the first is older than two weeks: not counted
        seen["desk"] = True
        state.tick(env.app, T - dt.timedelta(days=days))
        seen["desk"] = False
        state.tick(env.app, T - dt.timedelta(days=days) + dt.timedelta(hours=1))
    got = {s["id"]: s for s in state.senses(env.app)}
    assert "intero" not in got
    assert got["activity"]["settled"] == 1 and not got["activity"]["quiet"]
    assert got["phone:motion"]["quiet"] and got["phone:motion"]["settled"] == 0
    assert got["phone:headphones"]["settled"] is None  # never asked for where you are: no count to judge it by


def test_a_sense_that_fails_says_nothing(env, seen, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError

    monkeypatch.setattr(phone, "moving", boom)
    monkeypatch.setattr(nearby, "phone_out", boom)
    seen["desk"] = True
    assert state.read(env.app, T)["state"] == "at_desk"


def test_where_says_why_and_the_switch_turns_it_off(env, seen):
    seen["desk"] = True
    assert "At the desk since" in env.say("/where")
    env.app.settings.set("alive.state", False)
    assert "off" in env.say("/where") and state.name(env.app) == "unknown"
    assert not alive.part_on(env.app, "state")


# ------------------------------------------------------------------------------------------------ choosing a way
@pytest.mark.parametrize(
    ("stake", "urgency", "act", "where", "level", "way"),
    [
        (0.1, 0.1, True, "at_desk", "max", "quiet"),
        (0.5, 0.2, True, "at_desk", "normal", "save"),
        (0.7, 0.7, True, "at_desk", "normal", "say"),
        (0.7, 0.7, True, "on_phone", "normal", "message"),
        (0.9, 0.9, True, "out", "normal", "call"),
        (0.9, 0.9, False, "out", "normal", "message"),  # nothing you can do about it now: no call
        (0.9, 0.9, True, "in_class", "max", "message"),  # never rings in class
        (0.9, 0.9, True, "asleep", "max", "save"),  # not worth waking you
        (1.0, 1.0, True, "asleep", "quiet", "call"),
        (0.8, 0.7, True, "away", "max", "call"),
        (0.8, 0.7, True, "away", "quiet", "message"),
    ],
)
def test_the_way_it_brings_something_up(stake, urgency, act, where, level, way):
    assert choose.choose(stake, urgency, act, where, level) == way
    assert choose.why(way, stake, urgency, act, where, level)


def test_a_higher_level_is_never_quieter():
    order = {w: i for i, w in enumerate(choose.WAYS)}
    steps = [i / 10 for i in range(11)]
    for where in state.STATES:
        for s in steps:
            for u in steps:
                ways = [order[choose.choose(s, u, True, where, lv)] for lv in choose.LEVELS]
                assert ways == sorted(ways), (where, s, u, ways)
