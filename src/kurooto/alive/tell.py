"""Told once (0.16.0, alive.told_once): Kurooto holds one thing it wants to tell you, tells it once, anywhere, and then
it's spent. A better one takes its place while it waits.

It comes from a walk, an obsession's verdict or an argument it lost: only what was checked. It has its own door because
how things are usually brought up (choose.py) weighs what's at stake and how soon, and a good find has neither.

    at the desk     the moment it lands, or when you're back: "Huh." (alive.huh). Say "what?" and you get it. Never in
                    class, focus, at night, with someone there, or when Voice is muted
    on a call       it goes along, and counts as told when it was
    in a chat       the same: it's on its mind, and the first answer that has it in it spends it
    a message       when none of that happened for WAIT_S: one plain message. It never rings

    hold(app, text, subject, url, pull, src)   something to tell; pull: how much it wants to, 1 to 5
    tick(app)                                   every minute
    what(app)                                   your "what?" after a Huh: the thing itself
    heard(app, said, how)                       its own words, anywhere: was it in there?
"""

from __future__ import annotations

import re
import threading
import time
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import cards, loop, state, weather
from kurooto.core import limits
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-tell.json", held=dict, spent=list, huh=float)
KEEP = 200
STALE_S = 2 * 86400  # one held this long gives way to any new one
OPEN_S = 180  # a "what?" this soon after the Huh means it
# at MAX sooner and more (core/limits.py)
PULL = 4  # it must want to tell it at least this much
WAIT_S = 6 * 3600  # unsaid this long: a message
HUH_GAP_S = 3 * 3600  # between two Huhs
WHAT = re.compile(
    r"(?i)^\W*(?:(?:hey|ok|okay|yeah|yes|so|huh|hm+|and)\W+)*(?:huh|hm+|what|what(?:'s| is) (?:it|that|up)|what now|"
    r"what happened|yes|yeah|tell me|go on|say it|spill|out with it)\W*$"
)
SOURCE = re.compile(r"(?i)\b(?:show me|where (?:did|is|was)|source|link|which (?:page|paper|video)|open it|says who)\b")


def on(app: App) -> bool:
    return alive.part_on(app, "told_once")


def hold(app: App, text: str, subject: str, url: str, pull: float, src: str) -> bool:
    bar = limits.of(app, "alive.tell:PULL") + (weather.now(app) < -0.4) - (weather.now(app) > 0.4)
    if not on(app) or pull < bar:
        return False
    row = {"text": " ".join(text.split())[:400], "subject": subject[:60], "url": url, "pull": pull, "src": src,
           "at": time.time()}  # fmt: skip

    def go(d: dict) -> bool:
        h = d["held"]
        if h and h.get("pull", 0) > pull and time.time() - h.get("at", 0) < STALE_S:
            return False
        d["held"] = row
        return True

    if not STORE.change(app, go):
        return False
    threading.Thread(target=huh, args=(app,), name="alive-huh", daemon=True).start()
    return True


def held(app: App) -> dict:
    return STORE.load(app)["held"] if on(app) else {}


def spend(app: App, how: str) -> dict:
    """It's told: gone from here for good. It stays as something you two had (shared.py)."""
    from kurooto.alive import shared

    def go(d: dict) -> dict:
        h, d["held"] = d["held"], {}
        if h:
            d["spent"] = [*d["spent"], {**h, "how": how, "told": time.time()}][-KEEP:]
        return h

    h = STORE.change(app, go)
    if h:
        app.events.emit("alive_told", how=how)
        shared.note(app, "told", h["text"], h["subject"], h["url"])
    return h


# ------------------------------------------------------------------------------------------------------- the ways
def huh(app: App) -> bool:
    """ "Huh.", at the desk, and it listens for your "what?"."""
    d = STORE.load(app)
    h = d["held"]
    if not h or h.get("huhed") or not (on(app) and alive.part_on(app, "huh")):
        return False
    if time.time() - d["huh"] < limits.of(app, "alive.tell:HUH_GAP_S") or state.name(app) != "at_desk":
        return False
    v = app.modules.get("voice")
    if not loop.can_say(app) or getattr(getattr(v, "portal", None), "open", False):  # you're in the middle of a talk
        return False
    try:
        ok = bool(v.greet(cards.DICE.choice(("Huh.", "Huh.", "Hm.")), 8.0)[0])
    except Exception:
        ok = False
    if ok:
        STORE.change(app, lambda d: (d.update(huh=time.time()), d["held"].update(huhed=True)))
        app.events.emit("alive_huh")
    return ok


def asked(app: App, text: str) -> bool:
    """Your "what?" to a Huh that's still in the air."""
    return bool(WHAT.match(text or "")) and time.time() - STORE.load(app)["huh"] < OPEN_S and bool(held(app))


def what(app: App, voice: bool = False) -> str:
    h = spend(app, "you asked")
    if not h:
        return "Nothing, it's gone."
    return h["text"] if voice else f"{h['text']}\n{h['url']}"


def tick(app: App) -> str:
    h = held(app)
    if not h:
        return ""
    if huh(app):
        return "huh"
    if time.time() - h["at"] < limits.of(app, "alive.tell:WAIT_S") or state.name(app) in ("asleep", "in_class"):
        return ""
    if spend(app, "message"):
        app.notify(f"{h['text']}\n{h['url']}", kind="info", why="alive.told", setting="alive.told_once",
                   about=h["subject"] or "something it found")  # fmt: skip
    return "message"


def heard(app: App, said: str, how: str) -> bool:
    """Its answer, a call or a desk talk had it in it: told."""
    h = held(app)
    if not h or not said:
        return False
    want = cards.words(h["text"])
    if not want or len(want & cards.words(said)) < 0.6 * len(want):
        return False
    spend(app, how)
    return True


# ---------------------------------------------------------------------------------------------- what the AI is told
def on_mind(app: App) -> str:
    h = held(app)
    if not h:
        return ""
    return (
        f"One thing you've been wanting to tell them, once: {h['text']} Bring it up when there's a lull or it fits, in "
        "your own words, never in the way of what they want."
    )


def line(app: App, text: str) -> str:
    """You ask where the last thing it told you came from."""
    if not on(app) or not SOURCE.search(text or ""):
        return ""
    last = next(reversed(STORE.load(app)["spent"]), None)
    if not last or time.time() - last["told"] > 1800:
        return ""
    return f'[Where that came from] You told them: "{last["text"]}" Where from: {last["url"]}'
