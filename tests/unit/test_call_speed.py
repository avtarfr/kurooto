"""Calls that don't keep you waiting (0.16.1): the plan's tools ask Google side by side and in the order they came, a
day read moments ago isn't read again, and how long a call kept you waiting is kept as numbers. (The call page sends
several tools' results together: tests/js/callpage.mjs 11b.)"""

import datetime as dt
import threading
import time
from types import SimpleNamespace

from kurooto.core.clock import now
from kurooto.modules import google_plan
from kurooto.modules.google import GoogleError
from kurooto.modules.google_plan import AgentPlan, Turns

SLOW = 0.1


class Calendar:
    """Google Calendar's events, each request SLOW seconds."""

    def __init__(self):
        self.events, self.log, self.n, self.limit = {}, [], 0, 0
        self.lock = threading.Lock()

    def api(self, service, path, body=None, method=None, **kw):
        time.sleep(SLOW)
        with self.lock:
            m = method or ("POST" if body is not None else "GET")
            self.log.append(m)
            if m == "POST":
                self.n += 1
                self.events[f"e{self.n}"] = {"id": f"e{self.n}", **body}
                return self.events[f"e{self.n}"]
            if m == "DELETE":
                if self.limit:
                    self.limit -= 1
                    raise GoogleError(403, "Google said 403: Rate Limit Exceeded")
                self.events.pop(path.rsplit("/", 1)[1])
                return {}
            day = path.split("timeMin=")[1][:10]
            return {"items": [e for e in self.events.values() if e["start"]["dateTime"][:10] == day]}


def plan(env, monkeypatch):
    p = env.app.modules["agent_plan"]
    cal = Calendar()
    monkeypatch.setattr(AgentPlan, "google", SimpleNamespace(api=cal.api), raising=False)
    monkeypatch.setattr(p, "calendar_id", lambda create=True: "c")
    monkeypatch.setattr(p, "ready", lambda: (True, ""))
    monkeypatch.setattr(p, "source", lambda *a, **k: None)
    return p, cal


def later(h):
    t = now().replace(minute=0, second=0, microsecond=0)
    t = t.replace(hour=9) + dt.timedelta(days=1)
    return t + dt.timedelta(hours=h)


def test_three_blocks_in_a_row_read_the_days_once(env, monkeypatch):
    p, cal = plan(env, monkeypatch)
    for h in (0, 2, 4):
        assert "Planned" in p.plan_block(later(h), later(h + 1), f"Part {h}", shift=True)
    assert cal.log == ["GET", "GET", "POST", "POST", "POST"]  # the day and the next, side by side, then only what's new
    said = p.plan_block(later(0), later(1), "Clash", shift=True)  # it knows them without asking again
    assert "overlapped Part 0" in said and cal.log[-1] == "POST" and len(cal.log) == 6
    p._fresh_days = {d: (at - google_plan.FRESH_S - 1, bs) for d, (at, bs) in p._fresh.items()}
    p.plan_block(later(8), later(9), "Later", shift=True)
    assert cal.log[-3:] == ["GET", "GET", "POST"]  # read again after a while


def test_removing_is_side_by_side_and_waits_when_google_says_too_many(env, monkeypatch):
    p, cal = plan(env, monkeypatch)
    blocks = [{"id": cal.api("c", "", {"start": {"dateTime": later(h).isoformat()}})["id"]} for h in range(4)]
    t = time.monotonic()
    p._delete_all("c", blocks)
    assert not cal.events and time.monotonic() - t < 3 * SLOW
    e = cal.api("c", "", {"start": {"dateTime": later(1).isoformat()}})["id"]
    cal.limit = 1
    p._delete_all("c", [{"id": e}])
    assert not cal.events


def test_what_a_call_asks_in_one_breath_is_done_in_order():
    turns, done = Turns(), []

    def work(i):
        with turns:
            time.sleep(0.03 if i == 0 else 0)
            done.append(i)

    ts = []
    for i in range(5):
        ts.append(threading.Thread(target=work, args=(i,)))
        ts[-1].start()
        time.sleep(0.003)
    for t in ts:
        t.join(3)
    assert done == [0, 1, 2, 3, 4]
    try:
        with turns:
            raise ValueError
    except ValueError:
        pass
    with turns:  # one that fails doesn't hold up the next
        done.append(5)
    assert done[-1] == 5


def test_the_call_s_setup_and_its_switches(env):
    c, s = env.app.modules["calls"], env.app.settings
    vad = lambda: c.config_template()["realtimeInputConfig"]["automaticActivityDetection"]["silenceDurationMs"]  # noqa: E731
    assert vad() == 500 and "On it" in c.config_template()["systemInstruction"]
    s.set("calls.pause_ms", 900)
    s.set("calls.say_first", False)
    assert vad() == 900 and "On it" not in c.config_template()["systemInstruction"]
    s.set("calls.pause_ms", 5)
    assert vad() == 200


def test_how_long_a_call_kept_you_waiting_is_kept_as_numbers(env):
    c = env.app.modules["calls"]
    c.save_transcript({"lines": [{"who": "Sam", "text": "hi"}], "waits": [900, 4000, 1100, "x", -3]})
    c.save_transcript({"lines": [{"who": "Sam", "text": "hi again"}]})
    c.run_tool("no_such_tool", {})
    c.run_tool("pending_items", {})
    ev = env.app.events.tail(50)
    a, b = [e for e in ev if e["kind"] == "call_transcript"]
    assert (a["wait_ms"], a["wait_max_ms"]) == (1100, 4000) and "wait_ms" not in b
    assert [e["ms"] >= 0 for e in ev if e["kind"] == "calls_tool"] == [True]
