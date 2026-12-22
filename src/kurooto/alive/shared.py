"""You were there (0.16.0, alive.shared_past): what the two of you did with a thing, with its date.

It starts writing down with the first find it tells you: what it said, what you called it, what you argued about, where
you sent it, what it built because of you. When the same thing comes up again weeks later it may say so in half a
sentence: "In November you called them wet string." Its own flops come first.

Only about its own finds, views, walks and bench work and your words on them. Never about other people, health, money or
mood (think.clean and OTHERS), and nothing without a date. All of it is on the Alive page; strike one and it's gone.

    note(app, kind, what, subject, url, theirs)   something you two had
    replied(app, text)                            your next words after it told you something: kept with it
    line(app, text)                               it fits what you're on now
"""

from __future__ import annotations

import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import cards
from kurooto.core import limits
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-shared.json", moments=list)
KEEP = 400
REPLY_S = 600  # your words this soon after it told you something are about it
OLD_S = 5 * 86400  # younger than this it isn't "remember when", it's just now
AGAIN_S = 21 * 86400  # before the same moment comes up again; at MAX sooner (core/limits.py)
KINDS = {"told": "you told them", "objected": "they argued with you about", "argued": "you two argued it out",
         "took back": "you had to take back", "sent": "they sent you off to look at", "bench": "you built, with them",
         "bet": "you two bet on", "walked": "you two wandered off to", "watched": "they showed you"}  # fmt: skip
FLOPS = ("took back", "argued", "bet")
OTHERS = re.compile(
    r"(?i)\b(?:he|she|him|his|hers?|they(?:'re| are) (?:dating|sick)|my (?:mom|mum|mother|dad|father|sister|brother|"
    r"friend|friends|prof|professor|guide|roommate|cousin|uncle|aunt|girlfriend|boyfriend|ex))\b"
)


def on(app: App) -> bool:
    return alive.part_on(app, "shared_past")


def _fit(text: str) -> bool:
    from kurooto.alive import think

    return think.clean(text) and not OTHERS.search(text)


def note(app: App, kind: str, what: str, subject: str, url: str = "", theirs: str = "") -> None:
    what = " ".join(str(what).split())[:300]
    if not on(app) or kind not in KINDS or not what or not _fit(what):
        return
    theirs = " ".join(str(theirs).split())[:160]
    row = {"id": uuid.uuid4().hex[:8], "at": time.time(), "kind": kind, "what": what, "subject": subject[:60],
           "url": url, "theirs": theirs if theirs and _fit(theirs) else ""}  # fmt: skip
    STORE.change(app, lambda d: d.update(moments=[*d["moments"], row][-KEEP:]))


def replied(app: App, text: str) -> bool:
    """What you said right after it told you something."""
    text = " ".join(str(text or "").split())
    if not on(app) or not text or text.startswith("/") or not _fit(text) or len(text.split()) > 40:
        return False

    def go(d: dict) -> bool:
        last = d["moments"][-1] if d["moments"] else None
        if not last or last["theirs"] or last["kind"] != "told" or time.time() - last["at"] > REPLY_S:
            return False
        last["theirs"] = text[:160]
        return True

    return STORE.change(app, go)


def line(app: App, text: str) -> str:
    """The one moment that fits what you're on, if there is one: a flop of its own before anything else."""
    if not on(app):
        return ""
    said, t = cards.words(text), time.time()
    if len(said) < 2:
        return ""
    gap = limits.of(app, "alive.shared:AGAIN_S")

    def fits(m: dict) -> bool:
        want = cards.words(m["subject"])
        return (
            t - m["at"] > OLD_S
            and t - m.get("used", 0) > gap
            and bool(want)
            and len(want & said) >= max(1 if len(want) == 1 else 2, 0.6 * len(want))
        )

    def go(d: dict) -> dict | None:
        rows = sorted((m for m in d["moments"] if fits(m)), key=lambda m: (m["kind"] not in FLOPS, -m["at"]))
        if rows:
            rows[0]["used"] = t
        return dict(rows[0]) if rows else None

    m = STORE.change(app, go)
    if m is None:
        return ""
    from kurooto.alive import walk

    theirs = f' They said: "{m["theirs"]}".' if m["theirs"] else ""
    return (
        f"[You were both there] {walk.ago(m['at']).capitalize()} {KINDS[m['kind']]}: {m['what']}{theirs} If it fits, "
        "bring it up in half a sentence, with when it was, then get on with it. Add nothing to it; leave it out if "
        "it's a stretch."
    )


def view(app: App) -> list[dict]:
    return list(reversed(STORE.load(app)["moments"]))[:60]


def forget(app: App, mid: str) -> bool:
    def go(d: dict) -> bool:
        n = len(d["moments"])
        d["moments"] = [m for m in d["moments"] if m["id"] != mid]
        return len(d["moments"]) < n

    return STORE.change(app, go)
