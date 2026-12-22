"""(0.10.7) Calls Kurooto places by itself: no number limit by default, a number counts only answered calls on the
check-in day, a declined matter stays quiet until the next day, the two late check-ins are one call, and a call that
didn't ring is listed with why."""

from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

import pytest

from kurooto.core import upgrade, waiting
from kurooto.core.state import jload, jsave
from kurooto.modules import checkins as checkins_mod
from kurooto.web.live import Vitals
from tests.unit.test_calm import MON, Clock, at, with_calls

TUE = MON + dt.timedelta(days=1)


@pytest.fixture
def c(env, monkeypatch):
    env.app.settings.set("availability.night.enabled", False)
    clock = with_calls(Clock(env, monkeypatch, at(MON, 10)))
    env.app.settings.set("checkins.by_call", True)
    env.app.settings.set("checkins.day_starts", "05:00")  # (conftest has tests run calendar days)
    env.app.settings.set("checkins.times", {"evening": "00:00", "night": "23:15", "midday": None})
    env.on("checkins")
    calls = env.app.modules["calls"]
    monkeypatch.setattr(calls, "send_phones", lambda *a, **k: None)
    monkeypatch.setattr(calls, "publish_ntfy", lambda *a, **k: True)
    monkeypatch.setattr(calls, "ready", lambda: (True, ""))
    monkeypatch.setattr(calls, "busy_with", lambda key="": "")  # it looks at the real clock
    monkeypatch.setattr(checkins_mod, "time", SimpleNamespace(time=lambda: clock.t.timestamp()))
    return clock


def rings(c) -> list[dict]:
    return list((jload(c.app.modules["calls"].dir / "rings.json", {}) or {}).values())


def keys(c) -> list[str]:
    return [r["key"] for r in rings(c)]


def reply(c, action: str) -> None:
    """The phone's answer to the last ring."""
    calls = c.app.modules["calls"]
    since = list(jload(calls.dir / "rings.json", {}) or {})[-1]
    if action == "answered":
        calls.on_event({"name": "call_started", "since": since})
    else:
        calls.on_event({"name": "ring_reply", "since": since, "action": action})


def fire(c, name: str, day: dt.date) -> None:
    c.app.modules["checkins"]._fire({"name": name, "day": day.isoformat()})


def plan_day(c, t: dt.datetime) -> dict:
    """The day's plan made afresh from the settings as they are now."""
    c.t = t
    ch = c.app.modules["checkins"]
    ch._save({})
    ch._plan({})
    return ch.today()


def booked(c, name: str) -> dt.datetime | None:
    j = c.app.scheduler.get(f"checkins:{name}")
    return dt.datetime.fromtimestamp(j.next_run) if j else None


def status(c, name: str, day: dt.date = MON) -> str:
    return c.app.modules["checkins"].today(day)[name]["status"]


# ------------------------------------------------------------------------------------------ the limit
@pytest.mark.parametrize("limit", [1, None])
def test_last_nights_call_after_midnight_doesnt_block_tonights(c, limit):
    c.app.settings.set("notify.calm.calls", limit)
    c.app.settings.set("checkins.join_late", False)
    ch = c.app.modules["checkins"]
    c.t = at(TUE, 0, 0)  # Monday's evening check-in, after midnight
    ch._call("evening", MON)
    reply(c, "answered")
    c.t = at(TUE, 23, 15)
    ch._call("night", TUE)
    assert keys(c) == [f"checkins:evening:{MON}", f"checkins:night:{TUE}"]
    assert c.calm.held_calls() == []


def test_a_number_counts_answered_calls_of_the_check_in_day_only(c):
    c.app.settings.set("notify.calm.calls", 1)
    calm = c.calm
    assert calm.call_ok("weekly.call", key="weekly:review:a")  # rings, never picked up
    assert calm.call_ok("quiz.call", key="quiz:la")
    calm.call_result("quiz:la", "declined")  # declined: doesn't use up the day either
    assert calm.call_ok("weekly.call", key="weekly:review:b")
    calm.call_result("weekly:review:b", "answered")
    assert calm.today()["calls"] == 1
    assert not calm.call_ok("checkins.call", key="checkins:night:x", reason="Night check-in")
    assert calm.held_calls()[0]["cause"] == "the day's call limit was reached"
    c.t = at(TUE, 4, 59)  # still Monday's day
    assert not calm.call_ok("checkins.call", key="checkins:night:x")
    c.t = at(TUE, 5, 1)
    assert calm.call_ok("checkins.call", key="checkins:night:x")


def test_no_limit_by_default_and_zero_is_none(c):
    calm = c.calm
    assert c.app.settings.get("notify.calm.calls") is None
    for i in range(4):
        assert calm.call_ok("quiz.call", key=f"quiz:{i}")
        calm.call_result(f"quiz:{i}", "answered")
    assert calm.today()["calls"] == 4 and calm.today()["calls_max"] is None
    assert "4 calls that came by themselves" in c.env.say("/calm") and "no limit on calls" in c.env.say("/calm")
    assert "None" not in c.env.say("/calm")
    assert "of 2 calls" in c.env.say("/calm calls 2")
    assert c.app.settings.get("notify.calm.calls") == 2
    assert "no limit on calls" in c.env.say("/calm calls off")
    assert c.app.settings.get("notify.calm.calls") is None
    c.app.settings.set("notify.calm.calls", 0)
    assert not calm.call_ok("quiz.call", key="quiz:9")
    assert calm.call_ok("calls.own", key="x") and calm.call_ok(None, alarm=True)


def test_the_old_default_goes_once_and_other_numbers_stay(env):
    s, f = env.app.settings, env.app.paths.state / upgrade.MARKER

    def again(value):
        jsave(f, {})
        s.set("notify.calm.calls", value)
        upgrade.calls_no_limit(env.app)
        return s.get("notify.calm.calls")

    assert again(1) is None
    assert again(3) == 3 and again(0) == 0
    s.set("notify.calm.calls", 1)  # set by the user after the migration ran
    upgrade.calls_no_limit(env.app)
    upgrade.run(env.app)
    assert s.get("notify.calm.calls") == 1


def test_start_runs_the_migration_on_an_install_that_was_already_upgraded(env):
    jsave(env.app.paths.state / upgrade.MARKER, {"0.2.0": {"at": 1}})
    env.app.settings.set("notify.calm.calls", 1)
    upgrade.run(env.app)
    assert env.app.settings.get("notify.calm.calls") is None


# ------------------------------------------------------------------------------------------ declined
def test_a_declined_matter_stays_quiet_until_the_next_day_and_others_ring(c):
    calls = c.app.modules["calls"]
    c.t = at(MON, 12)
    calls.ring("Quiz call", key="quiz:la", why="quiz.call")
    reply(c, "decline")
    c.t = at(MON, 14)
    assert calls.ring("Quiz call", key="quiz:la", why="quiz.call") == ""
    assert calls.ring("Quiz call", key="quiz:la:202611021400", why="quiz.call") == ""  # the same matter
    assert not c.calm.held()  # nothing nags about it
    assert [r["cause"] for r in c.calm.held_calls()] == ["you declined it earlier"]
    assert calls.ring("Report", key="research:x", why="research.remind")  # another matter
    assert calls.ring("You asked", key="quiz:la", why="calls.own")  # you asked
    c.t += dt.timedelta(minutes=5)
    soon = (c.t + dt.timedelta(hours=3)).isoformat()
    calls.ring("Due soon", key="deadlines:1", why="deadlines.call")
    reply(c, "decline")
    c.t += dt.timedelta(minutes=5)
    assert calls.ring("Due soon", key="deadlines:1", why="deadlines.call", due=soon)  # under 12 hours
    c.t = at(TUE, 9)
    assert calls.ring("Quiz call", key="quiz:la", why="quiz.call")


def test_decline_settles_has_a_switch(c):
    c.app.settings.set("notify.calm.decline_settles", False)
    calls = c.app.modules["calls"]
    calls.ring("Quiz call", key="quiz:la", why="quiz.call")
    reply(c, "decline")
    c.t += dt.timedelta(hours=1)
    assert calls.ring("Quiz call", key="quiz:la", why="quiz.call")


def test_moving_a_declined_check_in_asks_for_it_again(c):
    c.app.settings.set("checkins.times", {"evening": "18:00", "night": None, "midday": None})
    plan_day(c, at(MON, 10))
    c.t = at(MON, 18)
    fire(c, "evening", MON)
    reply(c, "decline")
    assert status(c, "evening") == "asked"
    c.t = at(MON, 19)
    c.app.modules["checkins"].move("evening", "20:00")
    c.t = at(MON, 20)
    fire(c, "evening", MON)
    assert len(rings(c)) == 2 and status(c, "evening") == "calling"


# ------------------------------------------------------------------------------------------ late hours
def test_a_check_in_set_inside_the_night_hours_still_calls(c):
    c.app.settings.set("availability.night", {"enabled": True, "from": "23:30", "to": "07:00"})
    c.app.settings.set("checkins.times", {"evening": "23:45", "night": None, "midday": None})
    plan_day(c, at(MON, 10))
    c.t = at(MON, 23, 45)
    fire(c, "evening", MON)
    assert keys(c) == [f"checkins:evening:{MON}"]


def test_an_earlier_check_in_pushed_into_the_night_still_waits(c):
    c.app.settings.set("availability.night", {"enabled": True, "from": "23:30", "to": "07:00"})
    c.app.settings.set("checkins.times", {"evening": "21:00", "night": None, "midday": None})
    plan_day(c, at(MON, 10))
    c.t = at(MON, 23, 40)  # a late fire of a 21:00 check-in: the night holds it
    fire(c, "evening", MON)
    assert not rings(c) and status(c, "evening") == "asked"
    assert [r["cause"] for r in c.calm.held_calls()] == ["it's night"]


# ------------------------------------------------------------------------------------------ one call
def test_the_two_late_check_ins_are_one_call_at_the_later_time(c):
    plan_day(c, at(MON, 10))
    ch = c.app.modules["checkins"]
    assert [(x["key"], x["at"]) for x in ch.call_schedule()] == [
        (f"checkins:evening:{MON}", int(at(TUE, 0).timestamp()))
    ]
    assert "one call at 00:00" in c.env.say("/checkins")
    c.t = at(MON, 23, 15)
    fire(c, "night", MON)
    assert not rings(c) and status(c, "night") == "planned" and booked(c, "night") == at(TUE, 0)
    c.t = at(TUE, 0)
    fire(c, "evening", MON)
    fire(c, "night", MON)  # the second booking, were it still there, does nothing
    assert keys(c) == [f"checkins:evening:{MON}"]
    assert status(c, "evening") == "calling" and status(c, "night") == "calling"
    script = ch.script("evening")
    assert "also their night check-in" in script and "Ask tomorrow's top priority" in script
    reply(c, "answered")
    assert status(c, "evening") == "answered" and status(c, "night") == "answered"


def test_joined_after_midnight_on_the_other_side(c):
    c.app.settings.set("checkins.times", {"evening": "23:30", "night": "00:15", "midday": None})
    plan_day(c, at(MON, 10))
    c.t = at(MON, 23, 30)
    fire(c, "evening", MON)
    assert not rings(c) and booked(c, "evening") == at(TUE, 0, 15)
    c.t = at(TUE, 0, 15)
    fire(c, "evening", MON)
    assert keys(c) == [f"checkins:evening:{MON}"] and status(c, "night") == "calling"


def test_a_moved_night_check_in_sets_the_time(c):
    plan_day(c, at(MON, 10))
    ch = c.app.modules["checkins"]
    said = ch.move("night", "23:40")
    assert "one call with the evening one, at 23:40" in said
    assert ch.joined_at(MON) == at(MON, 23, 40)


def test_far_apart_switched_off_or_by_message_they_stay_two(c):
    ch = c.app.modules["checkins"]
    c.app.settings.set("checkins.times", {"evening": "21:00", "night": "23:15", "midday": None})
    plan_day(c, at(MON, 10))
    assert ch.joined_at(MON) is None
    c.app.settings.set("checkins.times", {"evening": "22:30", "night": "23:15", "midday": None})
    c.app.settings.set("checkins.join_late", False)
    plan_day(c, at(TUE, 10))
    assert ch.joined_at(TUE) is None and len(ch.call_schedule()) == 2
    c.app.settings.set("checkins.join_late", True)
    c.app.settings.set("checkins.by_call", False)
    assert ch.joined_at(TUE) is None
    n = len(c.sent())
    c.t = at(TUE, 22, 30)
    fire(c, "evening", TUE)
    c.t = at(TUE, 23, 15)
    fire(c, "night", TUE)
    texts = [p["text"] for p in c.sent()[n:]]
    assert len(texts) == 2 and texts[0].startswith("Evening check-in") and texts[1].startswith("Night check-in")


def joined_ring(c) -> None:
    plan_day(c, at(MON, 10))
    c.t = at(TUE, 0)
    fire(c, "evening", MON)


def test_a_missed_joined_call_is_one_message_and_skip_counts_for_both(c):
    joined_ring(c)
    ch = c.app.modules["checkins"]
    n = len(c.sent())
    ch.call_outcome(f"checkins:evening:{MON}", "missed")
    texts = [p["text"] for p in c.sent()[n:]]
    assert len(texts) == 1 and "Before bed" in texts[0] and texts[0].startswith("Evening check-in (missed call)")
    c.env.press(c.data("Skip"))
    assert status(c, "evening") == "skipped" and status(c, "night") == "skipped"


def test_a_reply_to_the_joined_message_answers_both(c):
    joined_ring(c)
    ch = c.app.modules["checkins"]
    ch.call_outcome(f"checkins:evening:{MON}", "missed")
    ch._answer(type("M", (), {"text": "done, sleep now"})(), f"evening:{MON}")
    assert status(c, "evening") == "answered" and status(c, "night") == "answered"


def test_later_on_the_joined_call_moves_both(c):
    joined_ring(c)
    reply(c, "later")
    assert status(c, "evening") == "planned" and status(c, "night") == "planned"
    assert c.app.modules["checkins"].joined_at(MON) == at(TUE, 0, 30)
    c.t = at(TUE, 0, 30)
    fire(c, "night", MON)
    fire(c, "evening", MON)
    assert len(rings(c)) == 2 and keys(c)[-1] == f"checkins:evening:{MON}"


def test_too_tired_on_the_joined_call_defers_the_night_part_only(c):
    joined_ring(c)
    reply(c, "answered")
    c.app.modules["checkins"].defer("night", via="call")
    assert status(c, "evening") == "answered" and status(c, "night") == "deferred"


def test_skipping_one_before_the_call_leaves_the_other_at_its_own_time(c):
    plan_day(c, at(MON, 10))
    ch = c.app.modules["checkins"]
    c.t = at(MON, 23, 15)
    fire(c, "night", MON)  # waits for 00:00
    c.t = at(MON, 23, 20)
    ch.skip("evening")
    assert booked(c, "night") <= at(MON, 23, 21)
    fire(c, "night", MON)
    assert keys(c) == [f"checkins:night:{MON}"]


def test_gone_to_bed_the_night_part_waits_for_the_morning(c, monkeypatch):
    plan_day(c, at(MON, 10))
    ch = c.app.modules["checkins"]
    monkeypatch.setattr(ch, "_asleep", lambda entry: True)
    c.t = at(MON, 23, 15)
    fire(c, "night", MON)
    assert status(c, "night") == "deferred" and status(c, "evening") == "planned" and not rings(c)


# ------------------------------------------------------------------------------------------ visible
def test_calls_that_didnt_ring_are_listed_with_why_and_can_be_placed(c, monkeypatch):
    c.app.settings.set("notify.calm.calls", 0)
    calls = c.app.modules["calls"]
    calls.ring("Quiz call", key="quiz:la", why="quiz.call")
    c.app.availability.set_quiet(c.t + dt.timedelta(hours=1))
    calls.place("Sunday review", key="weekly:review:x", why="weekly.call")
    held = c.calm.held_calls()
    assert [(r["reason"], r["cause"]) for r in held] == [
        ("Quiz call", "the day's call limit was reached"),
        ("Sunday review", "you asked for no calls"),
    ]
    assert [r["reason"] for r in waiting.view(c.app)["calls"]] == ["Quiz call", "Sunday review"]
    board = Vitals(c.app).board([], [])
    assert [r["what"] for r in board["calls_held"]] == ["Quiz call", "Sunday review"]
    json.dumps(board["calls_held"])
    said = c.env.say("/calls")
    assert "Today's calls that didn't ring:" in said and "Quiz call: the day's call limit was reached" in said
    assert "None" not in said
    assert waiting.call_now(c.app, held[0]["id"]) == "Calling you now."
    assert keys(c) == ["quiz:la"] and [r["reason"] for r in c.calm.held_calls()] == ["Sunday review"]
    assert waiting.call_now(c.app, held[0]["id"]).startswith("That one is gone")
    calls.ring("Sunday review", key="weekly:review:x", why="calls.own")  # rung by your own asking: off the list
    assert c.calm.held_calls() == []


def test_a_check_in_that_didnt_ring_calls_from_the_list(c):
    c.app.settings.set("notify.calm.calls", 0)
    joined_ring(c)
    held = c.calm.held_calls()
    assert [r["reason"] for r in held] == ["Evening debrief"]
    assert status(c, "evening") == "asked" and status(c, "night") == "asked"
    c.app.modules["calls"]._button(held[0]["id"], "now")
    assert keys(c) == [f"checkins:evening:{MON}"] and status(c, "night") == "calling"
    assert c.calm.held_calls() == []
