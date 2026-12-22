"""(0.10.7) Whether each sense that's on is alive: working, quiet since a time, never heard from, or waiting for a
permission; and its latest reading in words. On this computer only: nothing here goes to a phone, a chat or an AI
except names, times and states.

    states(app)       {sensor id: {name, state, last, value, need}} for the senses that are on
    words(row)        "working (last 14:05)", "quiet since Tue 01 Dec 09:00", "never", "needs ... (on your phone)";
                      places: "working: no crossing since Tue 01 Dec 09:00"
    quiet_line(app)   the one /health line: senses that worked and then gave nothing for 24 hours while their device was
                      in use (the phone: its other readings still arrive; this computer: Kurooto running, and for your
                      activity a desktop session)

The other phone senses are readings taken every 15 minutes, so "nothing happened" (no unlocks, no headphones, no alarm)
still arrives. Places only says something when you cross a place's edge, so it is never "quiet": only what the phone
says stops it (permission, location, a place's alert) is a problem.
"""

from __future__ import annotations

import datetime as dt
import sys
import time
from typing import TYPE_CHECKING

from kurooto.core import session_env
from kurooto.mind.senses import activity, intero, phone, store

if TYPE_CHECKING:
    from kurooto.app import App

QUIET_S = 86400.0  # nothing for this long: quiet
NEED_S = 1800.0  # a "needs" the phone's newer readings no longer repeat is over
EVENTS = ("phone:places",)  # says something only when something happens


def _on(app: App) -> list[tuple[str, str]]:
    out = []
    if intero.on(app):
        out.append(("intero", "its own machine"))
    if activity.on(app):
        out.append(("activity", "your activity"))
    return out + [(f"phone:{s}", f"phone {s}") for s in phone.SENSORS if phone.enabled(app, s)]


def states(app: App, now: float | None = None) -> dict[str, dict]:
    now = now or time.time()
    seen = store.seen(app)
    phone_t = (seen.get("phone") or {}).get("t") or 0.0
    out = {}
    for sid, name in _on(app):
        row = seen.get(sid) or {}
        last = row.get("t") or None
        ok_t = (seen.get(f"{sid}:ok") or {}).get("t") or 0.0
        need = ""
        need_t = row.get("need_t") or 0.0
        if row.get("need") and need_t > max(last or 0, ok_t) and need_t >= phone_t - NEED_S:
            need = phone.NEEDS.get(row["need"], "")
        if need:
            state = "needs"
        elif sid in EVENTS:
            state = "working" if last or ok_t else "never"
        else:
            state = "never" if last is None else "quiet" if now - last >= QUIET_S else "working"
        out[sid] = {"name": name, "state": state, "last": last, "value": row.get("value") or "", "need": need}
        if sid in EVENTS:
            out[sid]["ok"] = bool(ok_t)  # the phone has said a crossing would be heard
    return out


def when(t: float, now: float | None = None) -> str:
    now = now or time.time()
    d = dt.datetime.fromtimestamp(t)
    if d.time() == dt.time():  # from a day's totals: the day is all that's known
        return f"{d:%a %d %b}"
    return f"{d:%H:%M}" if d.date() == dt.date.fromtimestamp(now) else f"{d:%a %d %b %H:%M}"


def words(row: dict, now: float | None = None) -> str:
    if row["state"] == "needs":
        return f"needs {row['need']} (on your phone)"
    if row["state"] == "never":
        return "never"
    if "ok" in row:  # places
        crossing = f"no crossing since {when(row['last'], now)}" if row["last"] else "no crossing yet"
        return f"working: {crossing}" if row["ok"] else crossing
    if row["state"] == "working":
        return f"working (last {when(row['last'], now)})"
    return f"quiet since {when(row['last'], now)}"


def _session() -> bool:
    if not sys.platform.startswith("linux"):
        return True
    env = session_env.effective()
    return any(env.get(n) for n in session_env.NAMES)


def quiet_line(app: App, now: float | None = None) -> str:
    """ "" when every sense that ever worked still does (or its device isn't in use)."""
    now = now or time.time()
    phone_t = (store.seen(app).get("phone") or {}).get("t") or 0.0
    out = []
    for sid, row in states(app, now).items():
        last = row["last"]
        if sid in EVENTS:  # no crossing is normal; only what stops one being heard is a problem
            if row["state"] == "needs" and (last or row["ok"]) and now - phone_t < QUIET_S:
                out.append(f"{row['name']} (needs {row['need']})")
            continue
        if last is None or now - last < QUIET_S:
            continue
        if sid.startswith("phone:"):
            used = phone_t - last >= QUIET_S and now - phone_t < QUIET_S
        else:
            used = app.health.awake_s(last, now) >= QUIET_S and (sid != "activity" or _session())
        if used:
            why = f", needs {row['need']}" if row["state"] == "needs" else ""
            out.append(f"{row['name']} (since {when(last, now)}{why})")
    return f"gone quiet: {', '.join(out)}" if out else ""
