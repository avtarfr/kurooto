"""What happened that may matter to you, and bringing it up the right way (0.11.0, alive.events).

    Thing                  one thing worth raising: its words, what's at stake, how soon it matters, whether you can act
    bring_up(app, thing)   picks the way (alive/choose.py) from where you are (alive/state.py) and alive.level, does it,
                           and writes down what was picked and why (Alive's page, /alive)
    kept(app)              what waits for when you next talk: said by the hello, given to your AI with your next message
    tick(app)              every minute: an event you must leave for, a deadline that no longer fits
    on_event(app, rec)     at once: a deadline a source moved, a change of where you are

Each thing is raised once (its id is remembered for SEEN_D days). A way that can't be used falls to the next quieter
one: say to message, call to message. Messages carry the reason "alive.event" and calls "alive.call", so Brain's gate
and door, Calm, focus, the night and the call rules apply to them as to any other: this never gets past them.

    rescue(app, job, result)   a request of yours that failed before it did anything is started again once by itself
                               (alive.restart), and you're told that instead of only that it failed
"""

from __future__ import annotations

import datetime as dt
import threading
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import choose, state
from kurooto.core import limits
from kurooto.core.clock import now
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive.json"
SEEN_D = 14
LOG_KEEP = 60
KEEP_MAX = 8  # kept for later: the newest ones
KEEP_H = 36  # after this it's old news
HEADS_UP_MIN = 10  # how long before you must leave it says so
ONLINE = ("http", "zoom", "meet.", "teams", "online", "webex", "skype", "discord")
STAKES = {"exam": 0.95, "quiz": 0.85, "assignment": 0.8, "project": 0.8}
_lock = threading.RLock()


@dataclass
class Thing:
    id: str
    text: str
    stake: float
    urgency: float
    act_now: bool = True
    about: str = ""
    due: str = ""  # ISO, when it's about something with a time


def _load(app: App) -> dict:
    d = jload(app.paths.state / FILE, {})
    return d if isinstance(d, dict) else {}


def _change(app: App, fn):
    with _lock:
        d = _load(app)
        out = fn(d)
        jsave(app.paths.state / FILE, d)
        return out


def level(app: App) -> str:
    v = str(app.settings.get("alive.level") or "normal")
    return v if v in choose.LEVELS else "normal"


def soon(hours: float) -> float:
    """How urgent something due in this many hours is."""
    return 0.95 if hours <= 24 else 0.75 if hours <= 72 else 0.5 if hours <= 168 else 0.3


# ------------------------------------------------------------------------------------------------ bringing it up
def bring_up(app: App, thing: Thing) -> str:
    """Raise it once, the way it deserves. Returns the way taken ("" when it was raised before or the part is off)."""
    if not alive.part_on(app, "events"):
        return ""
    t, days = time.time(), limits.of(app, "alive.loop:SEEN_D")

    def first(d: dict) -> bool:
        seen = {k: v for k, v in (d.get("seen") or {}).items() if t - float(v) < days * 86400}
        new = thing.id not in seen
        seen[thing.id] = t if new else seen[thing.id]
        d["seen"] = seen
        return new

    if not _change(app, first):
        return ""
    where, lv = state.name(app), level(app)
    way = choose.choose(thing.stake, thing.urgency, thing.act_now, where, lv)
    why = choose.why(way, thing.stake, thing.urgency, thing.act_now, where, lv)
    return _do(app, thing, way, why)


def _do(app: App, thing: Thing, way: str, why: str) -> str:
    took = way
    if way == "call" and not _call(app, thing):
        took = "message"
    if way == "say" and not _say(app, thing.text):
        took = "message"
    if took == "message":
        app.notify(
            thing.text,
            kind="info",
            why="alive.event",
            setting="alive.events",
            about=thing.about or thing.text[:60],
            due=thing.due or None,
            bid={"stake": thing.stake, "urgency": thing.urgency},
        )
    if took != way:
        what = "said aloud" if way == "say" else "a call"
        why += f"; it couldn't be {what}, so it came as a message"
    row = {"at": time.time(), "id": thing.id, "text": thing.text, "way": took, "why": why}

    def put(d: dict) -> None:
        d["log"] = [*(d.get("log") or []), row][-LOG_KEEP:]
        if took == "save":
            keep = [k for k in d.get("kept") or [] if k.get("id") != thing.id]
            keep.append({**vars(thing), "at": row["at"]})
            d["kept"] = keep[-limits.of(app, "alive.loop:KEEP_MAX") :]

    _change(app, put)
    app.events.emit("alive_raised", id=thing.id.split(":")[0], way=took)
    return took


def can_say(app: App) -> bool:
    """It may say something aloud at the desk: Voice can, nobody else is there, no call block, Calm agrees."""
    v = app.modules.get("voice")
    if v is None or not app.is_on("voice") or v.muted():
        return False
    try:
        if v.others_here() or app.availability.call_block(now())[0]:
            return False
        return bool(app.calm.speak_ok("alive.event", about="alive"))
    except Exception:
        return False


def _say(app: App, text: str) -> bool:
    if not can_say(app):
        return False
    try:
        return bool(app.modules["voice"].say(text, unprompted=True, why="alive.event")[0])
    except Exception:
        return False


def _call(app: App, thing: Thing) -> bool:
    c = app.modules.get("calls")
    if c is None or not app.is_on("calls") or not alive.part_on(app, "calls"):
        return False
    try:
        if not c.ready()[0]:
            return False
        c.place(thing.text, key=f"alive:{thing.id}"[:80], why="alive.call", due=thing.due or None)
        return True
    except Exception as e:
        app.events.emit("alive_failed", error=f"call: {type(e).__name__}"[:60])
        return False


# ------------------------------------------------------------------------------------------- kept for later
def kept(app: App, take: bool = False) -> list[dict]:
    """What waits for when you next talk, weightiest first; take=True also clears it (it's being said now)."""
    t, keep_s = time.time(), limits.of(app, "alive.loop:KEEP_H") * 3600

    def read(d: dict) -> list[dict]:
        rows = [k for k in d.get("kept") or [] if t - float(k.get("at") or 0) < keep_s and not _over(k)]
        d["kept"] = [] if take else rows
        return sorted(rows, key=lambda k: -choose.weight(k["stake"], k["urgency"], k["act_now"]))

    return _change(app, read)


def _over(k: dict) -> bool:
    try:
        return bool(k.get("due")) and dt.datetime.fromisoformat(k["due"]).replace(tzinfo=None) < now()
    except ValueError:
        return False


def drop(app: App, tid: str) -> None:
    """One kept thing was said another way: it doesn't wait any more."""
    _change(app, lambda d: d.update(kept=[k for k in d.get("kept") or [] if k.get("id") != tid]))


def look_again(app: App) -> int:
    """Where you are changed: what was kept only because of that (you were asleep, say) may be brought up now."""
    n, where, lv = 0, state.name(app), level(app)
    for k in kept(app):
        thing = Thing(**{f: k[f] for f in Thing.__dataclass_fields__ if f in k})
        way = choose.choose(thing.stake, thing.urgency, thing.act_now, where, lv)
        if way in ("quiet", "save"):
            continue
        drop(app, thing.id)
        _do(app, thing, way, choose.why(way, thing.stake, thing.urgency, thing.act_now, where, lv))
        n += 1
    return n


def log(app: App, n: int = 20) -> list[dict]:
    return list(reversed(_load(app).get("log") or []))[:n]


# ---------------------------------------------------------------------------------------------- what happened
def _deadlines(app: App) -> dict:
    m = app.modules.get("deadlines")
    return {i: it for i, it in m.items().items() if it.get("status") == "open"} if m and app.is_on("deadlines") else {}


def _when(due: dt.datetime) -> str:
    return f"{due:%H:%M} today" if due.date() == now().date() else f"{due:%a} {due.day} {due:%b}, {due:%H:%M}"


def moved(app: App, i: str, source: str) -> str:
    """A deadline's date changed at its source (Classroom, your calendar, a note), not by you."""
    it = _deadlines(app).get(i)
    was = (_load(app).get("dues") or {}).get(i)
    if not it or not source or not was or was == it["due"]:
        return ""
    due, old = dt.datetime.fromisoformat(it["due"]), dt.datetime.fromisoformat(was)
    hours = (due - now()).total_seconds() / 3600
    earlier = due < old
    return bring_up(
        app,
        Thing(
            f"moved:{i}:{it['due'][:16]}",
            f"{it['title']} moved {'forward' if earlier else 'back'}: it's due {_when(due)} now, not {_when(old)}.",
            STAKES.get(it.get("kind") or "", 0.6),
            soon(hours) if earlier else min(0.4, soon(hours)),
            about=it["title"],
            due=it["due"],
        ),
    )


def _remember_dues(app: App) -> None:
    dues = {i: it["due"] for i, it in _deadlines(app).items()}
    if dues != (_load(app).get("dues") or {}):
        _change(app, lambda d: d.update(dues=dues))


def wont_fit(app: App) -> int:
    """Deadlines whose work no longer fits in the free time before them (Start-by's own estimate)."""
    m = app.modules.get("startby")
    if m is None or not app.is_on("startby"):
        return 0
    n = 0
    for r in m.plan():
        if r.get("short", 0) < 1:
            continue
        hours = (r["due"] - now()).total_seconds() / 3600
        text = (
            f"{r['title']} won't fit any more: about {r['hours']:g} hours of work, about {max(0, r['free']):g} free "
            f"before {_when(r['due'])}. Start now, or ask for more time."
        )
        due = r["due"].isoformat()
        stake = STAKES.get(r.get("kind") or "", 0.7)
        n += bool(
            bring_up(app, Thing(f"wontfit:{r['id']}:{due[:10]}", text, stake, soon(hours), about=r["title"], due=due))
        )
    return n


def leave(app: App) -> int:
    """An event with a place, and it's nearly time to go: alive.leave_min is how long you need to get there."""
    travel = int(app.settings.get("alive.leave_min") or 0)
    m = app.modules.get("calendar")
    if travel <= 0 or m is None or not app.is_on("calendar") or state.name(app) in ("out", "walking", "in_class"):
        return 0
    t = dt.datetime.now().astimezone() if now().tzinfo is None else now()
    n = 0
    for e in m.events(t, t + dt.timedelta(minutes=travel + HEADS_UP_MIN)):
        place = str(e.get("location") or "").strip()
        if e.get("all_day") or not place or any(w in place.lower() for w in ONLINE):
            continue
        go = e["start_dt"] - dt.timedelta(minutes=travel)
        if not go - dt.timedelta(minutes=HEADS_UP_MIN) <= t < e["start_dt"]:
            continue
        mins = round((go - t).total_seconds() / 60)
        when = f"You need to leave in {mins} minutes" if mins > 1 else "You need to leave now"
        text = f"{when}: {e['title']} at {e['start_dt']:%H:%M}, {place[:60]}."
        due = e["start_dt"].replace(tzinfo=None).isoformat()
        n += bool(
            bring_up(app, Thing(f"leave:{e['start']}:{e['title'][:30]}", text, 0.85, 0.95, about=e["title"], due=due))
        )
    return n


def tick(app: App) -> None:
    if not alive.part_on(app, "events"):
        return
    for name, fn in (("leave", leave), ("dues", _remember_dues), ("wont_fit", _every(app, wont_fit, 1800))):
        try:
            fn(app)
        except Exception as e:  # one broken source never stops the others
            app.events.emit("alive_failed", error=f"{name}: {type(e).__name__}"[:60])


def _every(app: App, fn, secs: int):
    """fn, at most once in that many seconds."""

    def run(a: App) -> None:
        last = getattr(a, "_alive_last", None) or {}
        if time.monotonic() - last.get(fn.__name__, -1e9) >= secs:
            a._alive_last = {**last, fn.__name__: time.monotonic()}  # type: ignore[attr-defined]
            fn(a)

    return run


def on_event(app: App, rec: dict) -> None:
    if not alive.part_on(app, "events"):
        return
    kind = rec.get("kind")
    try:
        if kind == "deadline_moved":
            moved(app, str(rec.get("id") or ""), str(rec.get("source") or ""))
            _remember_dues(app)
        elif kind == "owner_state":
            look_again(app)
    except Exception as e:
        app.events.emit("alive_failed", error=f"{kind}: {type(e).__name__}"[:60])


# ------------------------------------------------------------------------------------- a request that failed
RESTART = ("timeout", "stuck", "error", "empty")
WHAT = {"timeout": "ran out of time", "stuck": "got stuck", "empty": "came back with nothing"}


def rescue(app: App, job, result, steps: list) -> bool:
    """A request of yours that failed: True when it was started again (once), so "it failed" isn't sent. Only when it
    hadn't used any of Kurooto's tools yet, so nothing is ever done twice."""
    if not alive.part_on(app, "restart") or result.ok or job.quiet or steps:
        return False
    if result.verdict.value not in RESTART:
        return False

    def once(d: dict) -> bool:
        ids = d.get("restarted") or []
        d["restarted"] = [*ids, job.id][-50:]
        return job.id not in ids

    if not _change(app, once) or not app.jobs.again(job.id):
        return False
    long = (job.seconds or 0) >= 600
    text = f"“{job.title[:80]}” {WHAT.get(result.verdict.value, 'failed')}, so I've started it again."
    way = bring_up(
        app, Thing(f"restart:{job.id}", text, 0.8 if long else 0.6, 0.8 if long else 0.6, about=job.title[:60])
    )
    if way in ("", "quiet", "save"):  # you asked for it, so you always hear that it takes longer
        app.notify(text, kind="info", why="asked")
        drop(app, f"restart:{job.id}")
    return True
