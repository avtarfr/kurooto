"""The short hello when you sit down: the one thing that matters now, not a list (0.11.0, alive.hello).

    pick(app, t)       the one thing: what was kept for you, a class or event soon, a deadline within a day, or the one
                       thing it wants to tell you (tell.py); or None
    compose(app, t)    (the words, the part's name): "Morning, Sam. Problem set 3 is due at 18:00 today."; None when
                       there's nothing worth saying and it isn't the day's first hello

With Face presence's greeting on, its greeting says this instead of its list (modules/face), with all its rules (who
else is there, the gap, the day's cap). Without it, arrived() says it when you're back at the desk (alive/state.py) and
Voice may speak. Then Voice listens for your answer, like after any greeting.
"""

from __future__ import annotations

import datetime as dt
import time
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import loop, tell
from kurooto.core import limits, persona
from kurooto.core.clock import now
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-hello.json"
# at MAX more, longer and more often (core/limits.py)
GAP_S = 45 * 60  # between two hellos
PARTS = 1  # the one thing that matters, not a list
MAX_CHARS = 200
SOON_MIN = 45  # a class or event this close is the thing that matters
BACK_FROM = ("away", "out", "walking", "in_class", "on_phone", "asleep")


def on(app: App) -> bool:
    return alive.part_on(app, "hello")


def _next(app: App, t: dt.datetime) -> tuple[float, str] | None:
    from kurooto.web.live import today_items

    for i in today_items(app).get("items") or []:
        if i.get("state") != "next" or i.get("kind") not in ("class", "event"):
            continue
        h, m = (int(x) for x in str(i["at"]).split(":")[:2])
        mins = round((t.replace(hour=h, minute=m, second=0) - t).total_seconds() / 60)
        if 0 < mins <= SOON_MIN:
            return 0.9 - mins / 100, f"{str(i['what']).strip()[:60]} is in {mins} minutes."
        return None
    return None


def _deadline(app: App, t: dt.datetime) -> tuple[float, str] | None:
    m = app.modules.get("deadlines")
    if m is None or not app.is_on("deadlines"):
        return None
    for _i, it, h in m.upcoming(24):
        if h < 0:
            continue
        due = dt.datetime.fromisoformat(it["due"])
        day = "today" if due.date() == t.date() else "tomorrow"
        return 0.75 - h / 80, f"{it['title'].strip()[:80]} is due at {due:%H:%M} {day}."
    return None


def pick(app: App, t: dt.datetime, n: int = 1) -> list[tuple[str, str, str]]:
    """[(the part, its words, the kept thing's id)] of what matters most now, at most n."""
    found: list[tuple[float, str, str, str]] = []
    for k in loop.kept(app)[:n]:
        found.append((0.35 + loop.choose.weight(k["stake"], k["urgency"], k["act_now"]), "kept", k["text"], k["id"]))
    for name, fn in (("next", _next), ("deadline", _deadline)):
        try:
            got = fn(app, t)
        except Exception:
            got = None
        if got:
            found.append((got[0], name, got[1], ""))
    h = tell.held(app)
    if h and not h.get("huhed"):  # only when nothing of yours matters more
        found.append((0.2, "find", h["text"], "tell"))
    return [f[1:] for f in sorted(found, reverse=True)[:n]]


def _shorten(text: str, n: int) -> str:
    """Whole sentences only, as many as fit; the first one cut if it's too long by itself."""
    if len(text) <= n:
        return text
    out = ""
    for s in text.replace("? ", "?|").replace(". ", ".|").split("|"):
        if len(out) + len(s) + 1 > n:
            break
        out = f"{out} {s}".strip()
    return out or text[: n - 1].rsplit(" ", 1)[0] + "…"


def compose(app: App, t: dt.datetime | None = None, others: bool = False) -> tuple[str, list[str]] | None:
    t = t or now()
    first = (jload(app.paths.state / FILE, {}) or {}).get("day") != t.date().isoformat()
    if others:  # nothing of yours in front of someone else
        return ("Morning." if first and t.hour < 12 else "Welcome back."), []
    got = pick(app, t, limits.of(app, "alive.hello:PARTS"))
    if not got and not first:
        return None
    name = persona.address(app)
    hi = "Morning" if t.hour < 12 else "Afternoon" if t.hour < 17 else "Evening"
    opening = f"{hi}{f', {name}' if name else ''}." if first else ""
    words = " ".join(g[1] for g in got)
    text = f"{opening} {_shorten(words, limits.of(app, 'alive.hello:MAX_CHARS'))}".strip()
    for g in got:
        if g[2] and _shorten(g[1], 40).rstrip("…") in text:  # one that didn't fit keeps waiting
            tell.spend(app, "hello") if g[2] == "tell" else loop.drop(app, g[2])
    return persona.template(app, text), [g[0] for g in got]


def said(app: App, t: dt.datetime | None = None) -> None:
    jsave(app.paths.state / FILE, {"day": (t or now()).date().isoformat(), "at": time.time()})


def arrived(app: App, state_now: str, was: str) -> None:
    """You're at the desk again: say hello, unless Face presence does it."""
    if state_now not in ("at_desk", "just_woke") or was not in BACK_FROM or not on(app):
        return
    face = app.modules.get("face")
    if face is not None and app.is_on("face") and face.setting("greet.on"):
        return
    gap = limits.of(app, "alive.hello:GAP_S")
    if time.time() - float((jload(app.paths.state / FILE, {}) or {}).get("at") or 0) < gap or not loop.can_say(app):
        return
    got = compose(app)
    if got is None:
        return
    ok, _why = app.modules["voice"].greet(got[0], 12.0)
    if ok:
        said(app)
        app.events.emit("alive_hello", parts=got[1])
