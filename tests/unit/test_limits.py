"""What MAX lifts (core/limits.py): only at MAX, only with the switch, never over a value you set, back at once."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from kurooto.core import limits
from kurooto.core.notify import Message
from kurooto.core.state import jload, jsave
from kurooto.mind import feelings, gate, pest, workspace


@pytest.fixture
def top(env):
    """Alive at MAX."""
    env.on("mind", "alive")
    env.app.settings.set("alive.level", "max")
    return env.app


def test_only_at_max_and_back_at_once(env):
    s = env.app.settings
    env.on("mind")
    s.set("alive.level", "max")
    assert not limits.on(env.app) and s.get("mind.gate.touches_per_day") == 3  # Alive itself is off
    env.on("mind", "alive")
    assert limits.on(env.app) and s.get("mind.gate.touches_per_day") == limits.NONE
    assert limits.of(env.app, "mind.gate:WAKE_S") == 300
    for level in ("normal", "quiet"):
        s.set("alive.level", level)
        assert s.get("mind.gate.touches_per_day") == 3 and limits.of(env.app, "mind.gate:WAKE_S") == gate.WAKE_S
    s.set("alive.level", "max")
    s.set("alive.no_limits", False)
    assert s.get("mind.gate.touches_per_day") == 3 and not limits.on(env.app)


def test_a_value_you_set_wins_and_reset_gives_what_max_gives(top):
    s = top.settings
    s.set("mind.gate.touches_per_day", 5)
    s.set("jobs.parallel", {"bg": 4})
    assert s.get("mind.gate.touches_per_day") == 5
    assert s.get("jobs.parallel") == {"you": 3, "bg": 4, "chk": 2, "arena": 3}  # the parts you left alone are lifted
    assert s.defaults("mind")["gate"]["touches_per_day"] == limits.NONE and s.plain("mind.gate.touches_per_day") == 3
    row = next(r for r in limits.rows(top) if r["key"] == "mind.gate.touches_per_day")
    assert row["yours"] and row["now"] == "5" and row["normal"] == "3" and row["max"] == "no limit"
    s.reset("mind.gate.touches_per_day")
    assert s.get("mind.gate.touches_per_day") == limits.NONE
    assert "touches_per_day" not in str(s.user())  # nothing of this is written into your settings


def test_every_row_names_something_real(top):
    tree = top.settings._merged()
    for key, (value, what, _unit) in limits.SETTINGS.items():
        plain = top.settings.plain(key)
        assert plain is not None, key
        assert type(plain) is type(value) or isinstance(plain, (int, float)), key
        assert what and plain != value, key
    for name, (value, what, unit) in limits.FIXED.items():
        assert what and limits.normal(name) != value and limits.say(limits.normal(name), unit), name
    assert limits.lift(tree)["brain"]["timeout_min"] == {"medium": 30, "high": 60}
    assert top.settings.get("brain.timeout_min")["low"] == 10  # a quick request that runs longer is stuck


def test_what_protects_something_is_not_in_the_table():
    named = " ".join([*limits.SETTINGS, *limits.FIXED])
    for kept in ("availability.night", "mind.sleep", "decline_settles", "max_cost", "shadow", "attention_of",
                 "REST_MAX", "MISS_MAX", "mind.lab", "WORK_MAX", "guest", "core.tuning"):  # fmt: skip
        assert kept not in named


def test_the_wiki_lists_every_one_of_them(top):
    page = (Path(__file__).parents[2] / "docs/wiki/user/alive.md").read_text(encoding="utf-8")
    for r in limits.rows(top):
        assert f"| {r['what']} | {r['normal']} | {r['max']} |" in page, r["what"]


def test_ignoring_no_longer_silences_a_kind_but_less_of_this_does(top, monkeypatch):
    kind, msg = "excitement", Message("Look at this.", why="mind.excited")
    with_ignored = {"cells": {}, "pending": [{"kind": kind, "at": time.time() - 7200, "cell": cell(top, kind)}]}
    jsave(top.paths.state / pest.FILE, with_ignored)
    assert pest.welcome(top, msg)[0]
    assert not jload(top.paths.state / pest.FILE)["cells"]  # not counted
    top.settings.set("alive.level", "normal")
    assert not pest.welcome(top, msg)[0]  # on normal the same silence counts
    top.settings.set("alive.level", "max")
    assert pest.welcome(top, msg)[0]  # and what was counted before doesn't hold it back at MAX
    d = pest._load(top)
    pest._outcome(top, d, {"kind": kind, "at": time.time(), "cell": cell(top, kind)}, False, "less")
    jsave(top.paths.state / pest.FILE, d)
    assert not pest.welcome(top, msg)[0]


def cell(app, kind):
    return f"{kind}|{pest.band(pest.now().hour)}|{pest.his_state(app)}"


def test_a_worry_the_gate_threw_away_was_not_said(env, monkeypatch):
    env.on("mind")
    app = env.app
    app.settings.set("mind.feelings.vocal", True)
    monkeypatch.setattr(feelings, "shown_not_said", lambda a: False)
    found = {"id": "concern:x", "label": "worried", "item": "the backup", "finding": "It failed.", "confidence": 0.95}
    monkeypatch.setattr(feelings, "findings", lambda a, bar: [found])
    monkeypatch.setattr(gate, "check", lambda a, m: ("block", m, None))
    assert feelings.vocal(app) is False
    st = feelings.state(app)
    assert not st.get("vocal_at") and "concern:x" not in (st.get("vocal_said") or [])
    monkeypatch.setattr(gate, "check", lambda a, m: ("hold", m, None))  # held: it goes out later, so it counts as said
    feelings.vocal(app)
    assert "concern:x" in feelings.state(app)["vocal_said"] and feelings.vocal(app) is False


def test_at_max_worries_come_when_they_come_and_again_while_true(top, monkeypatch):
    top.settings.set("mind.feelings.vocal", True)
    monkeypatch.setattr(feelings, "shown_not_said", lambda a: False)
    sent = []
    monkeypatch.setattr(top, "notify", lambda text, **kw: sent.append(text) or "id")
    found = [{"id": i, "label": "worried", "item": i, "finding": "It failed.", "confidence": 0.9} for i in ("a", "b")]
    monkeypatch.setattr(feelings, "findings", lambda a, bar: found)
    assert feelings.vocal(top) and feelings.vocal(top) and not feelings.vocal(top) and len(sent) == 2
    st = feelings.state(top)
    st["vocal_when"]["a"] -= 4 * 86400
    jsave(top.paths.state / feelings.FILE, st)
    assert feelings.vocal(top) and "a" in sent[-1]


def test_the_workspace_takes_more_and_tires_later(top):
    assert workspace.capacity(top) == 6
    st = {"mentions": {"x": [time.time()] * 3}}
    assert workspace.fatigue(st, "x", time.time(), top) < 0.5 and workspace.fatigue(st, "x", time.time()) == 1.0


def test_requests_run_side_by_side_but_one_chat_stays_in_order(top, monkeypatch):
    jobs = top.jobs
    assert jobs.parallel("you") == 3 and jobs.parallel("bg") == 2
    chats = {}
    monkeypatch.setattr(jobs, "_chat", lambda jid, reply_to: chats.get(jid, ""))
    a, b, c = (jobs.submit(t, reply_to=f"app:{t}") for t in ("one", "two", "three"))
    chats.update({a: "x", b: "x", c: "y"})
    assert jobs._claim("you") == a
    assert jobs._claim("you") == c  # b waits: its chat is being answered
    assert jobs._claim("you") is None
    jobs._db.execute("update jobs set status='done' where id=?", (a,))
    assert jobs._claim("you") == b


def test_alive_limits_in_words(top):
    m = top.modules["alive"]
    said = m._cmd(None, "limits")
    assert "At MAX these are lifted" in said and "no limit" in said
    m._cmd(None, "limits off")
    assert not limits.on(top) and "aren't now" in m._cmd(None, "limits")
    m._cmd(None, "limits on")
    page = m.page()["limits"]
    assert page["on"] and page["switch"] and len(page["rows"]) == len(limits.SETTINGS) + len(limits.FIXED)
