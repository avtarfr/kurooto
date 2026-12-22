"""The arena (0.12.1): two AIs against each other (compete.py), and a panel of three that argues a question out
(ring.py). Both ask with ordinary quiet requests (core/jobs.py) that may only answer with text: no tool that changes
or sends anything, and the web search allowed. Which AI sits where is a setting, "<AI>[:<model>][@<effort>]"
(core/loops.py seat): "claude:sonnet@high", "agy@high"."""

from __future__ import annotations

import threading
import time
from typing import TYPE_CHECKING

from kurooto.core import inchat
from kurooto.core.jobs import TEXT_WEB
from kurooto.core.loops import seat
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

LOCK = threading.RLock()  # two answers may land at the same moment
KEEP = 60


class Store:
    """The last KEEP records of one kind, newest last: {id: {...}} in <state>/<name>.json."""

    def __init__(self, name: str):
        self.name = name

    def all(self, app: App) -> dict[str, dict]:
        return jload(app.paths.state / self.name, {}) or {}

    def get(self, app: App, rid: str) -> dict | None:
        return self.all(app).get(str(rid))

    def save(self, app: App, rec: dict) -> dict:
        with LOCK:
            d = self.all(app)
            d[rec["id"]] = rec
            jsave(app.paths.state / self.name, dict(list(d.items())[-KEEP:]))
        return rec


def ready(app: App, spec: str) -> bool:
    return bool(seat(app, spec)["brain"])


def label(app: App, spec: str) -> str:
    """A seat as you'd say it: "Claude Sonnet", "Antigravity"."""
    s = seat(app, spec)
    name = program(app, spec)
    if not s["model"]:
        return name
    return f"Claude {s['model'].capitalize()}" if name == "Claude Code" else f"{name}, {s['model']}"


def program(app: App, spec: str) -> str:
    """The AI whose limits a seat uses: "Claude Code"."""
    from kurooto import providers

    bid = seat(app, spec)["brain"] or str(app.settings.get("brain.main") or "")
    return providers.label(bid, "your main AI").replace("Antigravity (agy)", "Antigravity")


def ask(app: App, spec: str, prompt: str, title: str, then: str, payload: dict, plain: bool = False) -> str:
    """One quiet request to a seat. plain: with none of your notes or memory (a fresh chat's, modules/chat.py)."""
    s = seat(app, spec)
    kw = {k: s[k] for k in ("brain", "model") if s[k]} | ({"audience": "fresh"} if plain else {})
    return app.jobs.submit(prompt, title=title[:80], effort=s["effort"], lane="arena", quiet=True, text_only=TEXT_WEB,
                           then=then, then_payload=payload, **kw)  # fmt: skip


def stood_in(app: App, spec: str, job) -> bool:
    """Did another AI answer in its place (a limit reached, signed out)? Then it isn't this seat's answer."""
    want = seat(app, spec)["brain"]
    return bool(want and getattr(job, "brain", None) and job.brain != want)


def tell(app: App, rec: dict, prefix: str, text: str, *rows):
    """A message in the chat it was asked in (core/inchat.py). Its ref."""
    buttons = [[(name, f"{prefix}:{rec['id']}:{act}") for name, act in row] for row in rows if row]
    return inchat.say(app, rec.get("chat"), text, buttons)


def stop_jobs(app: App, ids: list[str]) -> None:
    for jid in ids:
        j = app.jobs.get(jid)
        if j is not None and j.status in ("queued", "running"):
            app.jobs.cancel(jid)


def now() -> float:
    return time.time()
