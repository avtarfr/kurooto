"""The plugins being built and the ones built here: <state>/builds.json, id -> its record.

    {"id", "request", "status", "name", "title", "plan", "public", "sid", "tries", "result", "at", "error",
     "update": True when it changes a plugin you have, "url": its GitHub address,
     (0.15.0) "want": the want it's for when Kurooto made it for itself (alive/wants.py), "why": its reason,
     "boxed": it runs in the box (box.py), "used": when it was last}

status: planning, card (waits for your yes), building, ready (waits for Add), added, failed, dropped.
"""

from __future__ import annotations

import re
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "builds.json"
KEEP = 60  # records kept; the oldest finished ones go first
OPEN = ("planning", "card", "building", "ready")
_lock = threading.RLock()


def _load(app: App) -> dict[str, dict]:
    d = jload(app.paths.state / FILE, {})
    return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}


def get(app: App, bid: str) -> dict | None:
    return _load(app).get(str(bid))


def every(app: App) -> list[dict]:
    """The newest first."""
    return sorted(_load(app).values(), key=lambda b: -float(b.get("at") or 0))


def new(app: App, request: str, **kw) -> dict:
    b = {"id": "b" + uuid.uuid4().hex[:8], "request": request[:2000], "status": "planning", "tries": 0,
         "at": time.time(), **kw}  # fmt: skip
    with _lock:
        d = _load(app)
        d[b["id"]] = b
        done = sorted((x for x in d.values() if x.get("status") not in (*OPEN, "added")), key=lambda x: x.get("at", 0))
        for x in done[: max(0, len(d) - KEEP)]:
            d.pop(x["id"], None)
        jsave(app.paths.state / FILE, d)
    return b


def change(app: App, bid: str, fn: Callable[[dict], None] | None = None, **kw) -> dict | None:
    """Set these on the record (and run fn on it); None when it's gone."""
    with _lock:
        d = _load(app)
        b = d.get(str(bid))
        if b is None:
            return None
        b.update(kw)
        if fn is not None:
            fn(b)
        b["at"] = time.time()
        jsave(app.paths.state / FILE, d)
    if "status" in kw:
        app.events.emit("selfbuild_step", id=bid, status=kw["status"])
        if b.get("want"):  # (0.15.0) one Kurooto wanted for itself
            from kurooto.alive import wants

            wants.moved(app, b)
    return dict(b)


def repos(app: App) -> Path:
    """Where your plugins' repositories are: yours to open, edit and push."""
    own = str(app.settings.get("selfbuild.folder") or "").strip()
    return Path(own).expanduser() if own else Path(app.paths.data) / "my-plugins"


def built(app: App) -> dict[str, dict]:
    """The plugins made here that you have: name -> the newest added record."""
    from kurooto.core import addons

    have = addons.installed(app.paths)
    out: dict[str, dict] = {}
    for b in every(app):
        n = str(b.get("name") or "")
        if b.get("status") == "added" and n in have and n not in out:
            out[n] = b
    return out


def _words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", str(s).lower()))


def named(app: App, what: str) -> dict | None:
    """The plugin made here that you mean: by its name, title or a command of its ("/weather", "the weather one")."""
    from kurooto.core import addons

    want = _words(re.sub(r"(?i)\b(?:the|my|plugin|one)\b", " ", what))
    if not want:
        return None
    have = addons.installed(app.paths)
    for name, b in built(app).items():
        man = have[name].get("manifest") or {}
        said = [name, man.get("title") or "", *(c["name"] for c in man.get("commands") or [])]
        if any(want == _words(s) for s in said if s):
            return b
    return None
