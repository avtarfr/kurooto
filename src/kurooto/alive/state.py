"""Where you are now, as one plain state with its reason (0.11.0, alive.state).

Kurooto had many answers to this: Brain's sleep, the activity sense, Face presence, the phone's screen, motion and
places, the timetable. Each feature asked some of them, in its own way. This is the one place that puts them together:

    asleep      Brain's sleep says so (or the night hours, with nothing showing you're up)
    just_woke   up within the last WOKE_S after a night's sleep
    in_class    a class on your timetable that you didn't skip
    walking     the phone says you're walking
    out         the phone left a saved place, or you're in a vehicle
    at_desk     this computer used, or you seen or heard at it, in the last quarter of an hour
    on_phone    the phone used in that time, and not this computer
    away        none of these, though something could have seen you
    unknown     nothing that's switched on can tell

    read(app)       {"state", "since", "why", "until", "by"}: worked out now, from what the senses kept; "by" is the
                    sense that settled it
    senses(app)     each sense that's on, whether it still says something, and how many changes of state it settled in
                    the last two weeks: a sense that settles nothing isn't worth its battery
    current(app)    the same, at most CACHE_S old
    tick(app)       every minute and on the events that may change it: notes a change ("owner_state" in the event log:
                    the two names, never the reason) and tells the listeners

The reason is for you, on the Senses list and Alive's page. The state decides timing (when to call, where to speak); it
is never put into an AI's context, like every sense reading (R7).
"""

from __future__ import annotations

import datetime as dt
import threading
import time
from collections.abc import Callable
from typing import TYPE_CHECKING

from kurooto.core.clock import now
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-state.json"
STATES = ("asleep", "just_woke", "in_class", "walking", "out", "at_desk", "on_phone", "away", "unknown")
LABELS = {
    "asleep": "asleep",
    "just_woke": "just woke up",
    "in_class": "in class",
    "walking": "walking",
    "out": "out",
    "at_desk": "at the desk",
    "on_phone": "on the phone",
    "away": "away from the desk",
    "unknown": "not known",
}
WOKE_S = 45 * 60  # this long after waking you're still "just woke"
NIGHT_S = 3 * 3600  # asleep for less than this was a nap or a mistake: no "just woke" after it
CACHE_S = 5.0
EVENTS = {  # what may change it at once; anything else waits for the minute's look
    "owner_here", "face_arrived", "face_back", "face_left", "phone_place", "senses_phone", "mind_sleep", "alarm_rang",
    "class_skip", "class_attend", "module_enabled", "module_disabled",
}  # fmt: skip
COUNT_D = 14  # how long the counts of what settled the state are kept
BY = {  # what "by" names, for the page: the senses' own names where there is one (senses/liveness.py)
    "sleep": "Brain's sleep",
    "timetable": "your timetable",
    "phone:motion": "phone motion",
    "phone:places": "phone places",
    "phone:screen": "phone screen",
    "desk": "this computer and Face presence",
}
_lock = threading.Lock()
_listeners: list[Callable] = []


def _try(fn, default=None):
    """A sense that fails says nothing: it never takes the rest down."""
    try:
        return fn()
    except Exception:
        return default


def _class(app: App, t: dt.datetime) -> tuple[str, dt.datetime] | None:
    """The class you're in now, without the quiet minutes around it: (its name, when it ends)."""
    m = app.modules.get("subjects")
    if m is None or not app.is_on("subjects"):
        return None
    for c in m.classes_on(t.date()):  # (without the ones you skipped)
        if c["start_dt"] <= t < c["end_dt"]:
            return str(c.get("name") or "a class"), c["end_dt"]
    return None


def _asleep(app: App, t: dt.datetime, up: bool) -> str:
    """Why you're taken to be asleep, or "". Brain's sleep knows best; without it, the night hours count only while
    nothing shows you're up."""
    from kurooto.mind import sleep

    if sleep.on(app):
        why = "Brain's sleep: the night you usually keep, and nothing since that shows you're up"
        return why if sleep.asleep(app) else ""
    if up:
        return ""
    night = _try(lambda: app.availability.night(t, brain=False))
    return "your night hours, and no sign of you" if night else ""


def read(app: App, t: dt.datetime | None = None) -> dict:
    """The state now: {"state", "why", "until"}. `until` (ISO) only where something says when it ends."""
    from kurooto.core import nearby
    from kurooto.mind import presence_forecast as pf
    from kurooto.mind.senses import phone

    t = t or now()
    ts = t.timestamp()
    desk = _try(lambda: pf.at_desk(app, ts))
    onphone = _try(lambda: pf._phone_seen(app, ts))
    moving = _try(lambda: phone.moving(app, ts), "") or ""
    gone = _try(lambda: nearby.phone_out(app))

    def said(state: str, why: str, by: str = "", until: dt.datetime | None = None) -> dict:
        end = until.isoformat(timespec="minutes") if until else ""
        return {"state": state, "why": why, "until": end, "by": by}

    why = _try(lambda: _asleep(app, t, bool(desk or onphone or moving)), "")
    if why:
        return said("asleep", why, "sleep")
    c = _try(lambda: _class(app, t))
    if c:
        return said("in_class", f"{c[0]} is on until {c[1]:%H:%M}", "timetable", c[1])
    if moving == "walking":
        return said("walking", "your phone says you're walking", "phone:motion")
    if moving == "vehicle":
        return said("out", "your phone says you're in a vehicle", "phone:motion")
    if desk:
        return said(
            "at_desk", "this computer was used, or you were seen or heard at it, in the last 15 minutes", "desk"
        )
    if gone:
        return said("out", f"your phone left a saved place at {dt.datetime.fromtimestamp(gone):%H:%M}", "phone:places")
    if onphone:
        return said("on_phone", "your phone was used in the last 15 minutes, and this computer wasn't", "phone:screen")
    if desk is None and onphone is None:
        return said("unknown", "nothing that could tell is on (activity sense, Face presence, phone screen)")
    return said("away", "nothing has shown you in the last 15 minutes")


def _load(app: App) -> dict:
    d = jload(app.paths.state / FILE, {})
    return d if isinstance(d, dict) else {}


def _settle(app: App, r: dict, d: dict, ts: float) -> dict:
    """The reading with what came before it: since when, and "just woke" after a night's sleep."""
    was = str(d.get("state") or "")
    if r["state"] == "asleep":
        d["asleep_at"] = d.get("asleep_at") if was == "asleep" and d.get("asleep_at") else ts
    elif was == "asleep":
        slept = ts - float(d.get("asleep_at") or ts)
        d["woke_at"] = ts if slept >= NIGHT_S else 0
    woke = float(d.get("woke_at") or 0)
    if r["state"] in ("at_desk", "on_phone", "away", "unknown") and woke and 0 <= ts - woke < WOKE_S:
        r = {**r, "state": "just_woke", "why": f"you woke at about {dt.datetime.fromtimestamp(woke):%H:%M}"}
    r["since"] = float(d.get("since") or ts) if r["state"] == was else ts
    d.update(state=r["state"], since=r["since"], why=r["why"], until=r["until"], at=ts)
    return r


def _count(d: dict, by: str, day: dt.date) -> None:
    """One more change of state this sense settled, by day; days older than COUNT_D go."""
    kept = d.get("by") if isinstance(d.get("by"), dict) else {}
    first = (day - dt.timedelta(days=COUNT_D - 1)).isoformat()
    kept = {k: v for k, v in kept.items() if k >= first and isinstance(v, dict)}
    row = kept.setdefault(day.isoformat(), {})
    row[by] = int(row.get(by) or 0) + 1
    d["by"] = kept


def senses(app: App) -> list[dict]:
    """[{"name", "now", "quiet", "settled"}] for the page: what the state is worked out from. A sense counts as quiet
    when Brain's senses say so (nothing for a day, or it needs a permission)."""
    from kurooto.mind.senses import liveness

    with _lock:
        days = _load(app).get("by")
    n: dict[str, int] = {}
    for row in (days if isinstance(days, dict) else {}).values():
        for k, v in (row if isinstance(row, dict) else {}).items():
            n[k] = n.get(k, 0) + int(v)
    out = []
    for sid, row in (_try(lambda: liveness.states(app), {}) or {}).items():
        if sid == "intero":  # its own machine: says nothing about you
            continue
        by = "desk" if sid == "activity" else sid
        quiet = row["state"] in ("quiet", "needs")
        out.append({"id": sid, "name": row["name"], "now": liveness.words(row), "quiet": quiet,
                    "settled": n.pop(by, 0) if by in BY else None})  # fmt: skip
    out += [{"id": k, "name": BY[k], "now": "", "quiet": False, "settled": v} for k, v in n.items() if k in BY]
    return out


def current(app: App) -> dict:
    """The state, at most CACHE_S old: {"state", "since", "why", "until"}."""
    hit = getattr(app, "_alive_state", None)
    if hit is not None and time.monotonic() - hit[0] < CACHE_S:
        return dict(hit[1])
    return tick(app)


def name(app: App) -> str:
    """Just its name ("at_desk"); "unknown" with the part off."""
    from kurooto import alive

    return current(app)["state"] if alive.part_on(app, "state") else "unknown"


def tick(app: App, t: dt.datetime | None = None) -> dict:
    """Look now; a change goes into the event log (the names only) and to the listeners. Never raises for a sense."""
    t = t or now()
    r = read(app, t)
    with _lock:
        d = _load(app)
        was = str(d.get("state") or "")
        r = _settle(app, r, d, t.timestamp())
        if was and was != r["state"] and r.get("by"):
            _count(d, r["by"], t.date())
        jsave(app.paths.state / FILE, d)
        app._alive_state = (time.monotonic(), dict(r))  # type: ignore[attr-defined]
    if was and was != r["state"]:
        app.events.emit("owner_state", state=r["state"], was=was)
        for fn in list(_listeners):
            _try(lambda fn=fn: fn(app, r["state"], was))
    return r


def on_event(app: App, rec: dict) -> None:
    """An event that may change it: look again now rather than at the next minute."""
    if str((rec or {}).get("kind") or "") in EVENTS:
        tick(app)


def add_listener(fn: Callable) -> Callable[[], None]:
    """fn(app, state, was) after each change; returns what takes it away again."""
    _listeners.append(fn)
    return lambda: _listeners.remove(fn) if fn in _listeners else None


def line(app: App) -> str:
    """For you: "At the desk since 14:05: this computer was used ..."."""
    r = tick(app)  # asked for: looked at now, not from the cache
    since = dt.datetime.fromtimestamp(r["since"])
    return f"{LABELS[r['state']].capitalize()} since {since:%H:%M}: {r['why']}."
