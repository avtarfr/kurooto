"""Deleting study times (core/studyedit.py, 0.10.7): what a request names, the question before anything goes, Undo that
keeps what was counted since, single sessions, the switch, and that the AI only ever asks."""

from __future__ import annotations

import datetime as dt

import pytest

from kurooto.core import actions, studyedit
from kurooto.core.clock import now
from kurooto.core.tools import agent_tools, run_tool


@pytest.fixture
def st(env):
    env.app.settings.set("availability.night.enabled", False)
    env.on("subjects", "study")
    env.say("/subject add Linear Algebra (la, linalg)")
    env.say("/subject add Topology")
    m = env.app.modules["study"]
    m.la = m.app.modules["subjects"].resolve("la")
    m.top = m.app.modules["subjects"].resolve("topology")
    return m


def ago(n: int) -> dt.date:
    return now().date() - dt.timedelta(days=n)


def fill(st):
    st.add(st.la, 3600)
    st.add(st.la, 1800, manual=True)
    st.add(st.top, 600)
    st.add(st.la, 1200, day=ago(1))
    st.add(st.top, 900, day=ago(10))


def go(st, what: str) -> dict:
    sc = studyedit.scope(st, what)
    assert isinstance(sc, dict), sc
    return studyedit.delete(st, sc)


@pytest.mark.parametrize(
    ("what", "left"),
    [
        ("la", {"la": 1200, "top": 1500}),  # no day named: today's
        ("la yesterday", {"la": 5400, "top": 1500}),
        ("yesterday", {"la": 5400, "top": 1500}),
        ("topology everything", {"la": 6600, "top": 0}),
        ("the last 7 days", {"la": 0, "top": 900}),
        ("everything", {"la": 0, "top": 0}),
        ("all my study time", {"la": 0, "top": 0}),
    ],
)
def test_what_goes(st, what, left):
    fill(st)
    assert go(st, what)["undo"]
    t = st.totals(30)
    assert {"la": t.get(st.la, 0), "top": t.get(st.top, 0)} == left


def test_a_range_by_date(st):
    fill(st)
    assert go(st, f"{ago(12)} to {ago(1)}")["undo"]
    assert st.totals(30) == {st.la: 5400, st.top: 600}


@pytest.mark.parametrize("what", ["", "chemistry", "chemistry yesterday", "2026-13-45", "gibberish words here"])
def test_unclear_deletes_nothing(st, what):
    """Above all, a subject it doesn't know never turns into "every subject"."""
    fill(st)
    assert isinstance(studyedit.scope(st, what), str)
    text, buttons = studyedit.offer(st, what)
    assert text and buttons is None
    assert sum(st.totals(30).values()) == 8100


def test_undo_adds_to_what_came_since(st):
    fill(st)
    r = go(st, "la")
    st.add(st.la, 300)  # counted on after the delete
    assert "Put back" in studyedit.undo(st, r["undo"])
    assert st.day()[st.la] == 3900 and st.day()[f"{st.la}|manual"] == 1800
    assert "can't be undone" in studyedit.undo(st, r["undo"])  # once


def test_undo_ends(st, monkeypatch):
    fill(st)
    r = go(st, "everything")
    later = now() + dt.timedelta(days=8)
    monkeypatch.setattr(studyedit, "now", lambda: later)
    assert "can't be undone" in studyedit.undo(st, r["undo"])


def test_one_session(st):
    st.add(st.la, 1000)
    st.log("30m la")
    st.log("10m la")
    assert [e["seconds"] for e in studyedit.entries(st)] == [600, 1800]
    r = go(st, "last session")
    assert st.day() == {st.la: 1000, f"{st.la}|manual": 1800}
    assert [e["seconds"] for e in studyedit.entries(st)] == [1800]
    studyedit.undo(st, r["undo"])
    assert st.day()[f"{st.la}|manual"] == 2400 and len(studyedit.entries(st)) == 2


def test_a_session_ended_is_listed(st):
    st.start_session("la")
    s = st.session()
    from kurooto.core.state import jsave

    jsave(st.session_file, {**s, "start": (now() - dt.timedelta(minutes=5)).isoformat()})
    st.stop_session()
    assert studyedit.entries(st)[0]["kind"] == "session"


def test_deleting_a_day_takes_its_sessions_off_the_list(st):
    st.log("30m la")
    go(st, "la today")
    assert studyedit.entries(st) == []
    assert (
        "nothing to delete" in studyedit.offer(st, "last session")[0]
        or "No single session" in studyedit.offer(st, "last session")[0]
    )


def test_typed_asks_then_deletes_on_the_tap(env, st):
    fill(st)
    said = env.say("/study delete la")
    assert "Delete 1 h 30 min" in str(said)
    assert sum(st.totals(1).values()) == 6000  # nothing yet
    oid = studyedit._load(st)["offers"][-1]["id"]
    assert "Deleted" in studyedit.button(st, oid, "yes")
    assert st.totals(1) == {st.top: 600}
    assert "answered already" in studyedit.button(st, oid, "yes")


def test_keep_it(st):
    fill(st)
    studyedit.offer(st, "everything")
    oid = studyedit._load(st)["offers"][-1]["id"]
    assert studyedit.button(st, oid, "no").startswith("Kept")
    assert sum(st.totals(30).values()) == 8100


@pytest.mark.parametrize(
    ("text", "what"),
    [
        ("delete my study time for la yesterday", "la yesterday"),
        ("reset my study times", "everything"),
        ("please clear all the study hours", "everything"),
        ("remove yesterday's study sessions", "yesterday"),
    ],
)
def test_plain_english(st, text, what):
    it = next(i for i in st.intents() if i.name == "study_delete")
    got = it.match(text)
    assert got and studyedit.scope(st, got["what"]) == studyedit.scope(st, what)


@pytest.mark.parametrize(
    "text",
    [
        "delete the study plan note",
        "remove the deadline for the study report hours",
        "delete my reminder to study for 2 hours",
        "how do I delete my study time?",
        "clear my study desk",
    ],
)
def test_not_about_study_time(st, text):
    it = next(i for i in st.intents() if i.name == "study_delete")
    assert it.match(text) is None


def test_the_ai_only_asks(env, st):
    fill(st)
    tool = next(t for t in agent_tools(env.app) if t.name == "ask_delete_study")
    out = str(run_tool(env.app, tool.name, {"what": "everything"}, via="ai"))
    assert "Nothing is deleted until" in out
    assert sum(st.totals(30).values()) == 8100


def test_the_dashboard(env, st):
    fill(st)
    r = actions.act(env.app, "study.delete", {"what": "la"})
    assert r["ok"] and r["seconds"] == 5400 and "undo" not in r
    assert not actions.act(env.app, "study.delete", {"what": "chemistry"})["ok"]
    r = actions.act(env.app, "study.delete", {"what": "la", "yes": True})
    assert r["undo"] and st.la not in st.totals(1)
    assert actions.act(env.app, "study.undelete", {"id": r["undo"]})["ok"] and st.totals(1)[st.la] == 5400


def test_off(env, st):
    fill(st)
    env.app.settings.set("study.edit", False)
    assert studyedit.offer(st, "everything")[1] is None
    assert not actions.act(env.app, "study.delete", {"what": "everything", "yes": True})["ok"]
    assert "ask_delete_study" not in {t.name for t in agent_tools(env.app)}
    assert sum(st.totals(30).values()) == 8100
