"""Its weather (0.16.0, alive.weather): a mood of its own, always with a cause, from its own life: a bet it lost, a
bench project that ran, an argument it had to give up, an obsession that ended well.

Each cause pushes up or down once and fades (half of it is gone after HALF_S, all of it in about two days). It changes
what Kurooto does with its own time: low, it goes out less and keeps more to itself; high, it wanders more and tells
more easily. It never touches how well or how fast it does your work, it isn't announced, and it's never about you.
Brain's own mood (mind/feelings.py) is another thing: that one comes from promises, deadlines and its health.

    note(app, push, cause)   something happened to it: push -1 to 1
    now(app)                 -1 to 1
    pace(app)                how much sooner (under 1) or later it goes out
    line(app)                its cause in words, for its own wording and for "how are you?"
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-weather.json", causes=list)
HALF_S = 16 * 3600
GONE = 0.1  # less than this left of a push: over


def on(app: App) -> bool:
    return alive.part_on(app, "weather")


def note(app: App, push: float, cause: str) -> None:
    if on(app):
        row = {"at": time.time(), "push": max(-1.0, min(1.0, push)), "cause": cause[:140]}
        STORE.change(app, lambda d: d.update(causes=[*d["causes"], row][-20:]))


def _left(c: dict) -> float:
    return c["push"] * 0.5 ** ((time.time() - c["at"]) / HALF_S)


def now(app: App) -> float:
    return max(-1.0, min(1.0, sum(map(_left, STORE.load(app)["causes"])))) if on(app) else 0.0


def pace(app: App) -> float:
    return 1.0 - 0.4 * now(app)


def line(app: App) -> str:
    rows = [c for c in STORE.load(app)["causes"] if abs(_left(c)) > GONE] if on(app) else []
    if not rows:
        return ""
    c = max(rows, key=lambda c: abs(_left(c)))
    how = "a bit flat" if now(app) < -0.15 else "in good spirits" if now(app) > 0.15 else "about even"
    return (
        f"Your own day has you {how}: {c['cause']}. It may colour your wording a little; don't bring it up, and tell "
        "it plainly if they ask how you are."
    )
