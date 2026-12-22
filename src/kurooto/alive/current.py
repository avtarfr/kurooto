"""One current thing across the desk, the phone and calls (0.11.0, alive.current).

Kurooto's chat already keeps its last turns, but only within one place: a file sent from the phone, a request typed on
the dashboard and what a call was about didn't know of each other, so "that file" worked only where it was said. This
keeps the last few things you two dealt with, wherever it was, and names the newest one to your AI when a message or a
call points at something ("that file", "it", "the one from earlier").

    note(app, kind, what, ref, via)   a file, a request, a call's subject (KINDS); kept KEEP of them, HOURS long
    line(app, text, via)              the line for a message that points at something, or ""
    brief(app)                        the same for a call, always

Kept in <state>/alive-current.json: a short title or a file's path, no message text. It goes to your AI with a request
like the chat before it does.
"""

from __future__ import annotations

import datetime as dt
import re
import time
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-current.json"
KINDS = {"file": "the file", "request": "the request", "call": "the call about"}
WHERE = {
    "telegram": "from Telegram",
    "app": "from the phone app",
    "terminal": "on this computer",
    "voice": "aloud at the desk",
    "call": "on a call",
}
KEEP = 5
HOURS = 6
POINTS = re.compile(
    r"(?i)\b(?:that|this|it|its|those|these|them|the (?:file|pdf|photo|picture|document|doc|paper|one|other one|"
    r"same|draft|call|result))\b"
)


def _rows(app: App) -> list[dict]:
    t = time.time()
    rows = jload(app.paths.state / FILE, [])
    return [r for r in rows if isinstance(r, dict) and t - float(r.get("at") or 0) < HOURS * 3600] if rows else []


def note(app: App, kind: str, what: str, ref: str = "", via: str = "") -> None:
    if not alive.part_on(app, "current") or kind not in KINDS or not str(what).strip():
        return
    what = " ".join(str(what).split())[:100]
    rows = [r for r in _rows(app) if (r.get("kind"), r.get("what")) != (kind, what)]
    rows.append({"kind": kind, "what": what, "ref": str(ref)[:400], "via": via, "at": time.time()})
    jsave(app.paths.state / FILE, rows[-KEEP:])


def _say(r: dict) -> str:
    at = dt.datetime.fromtimestamp(float(r["at"]))
    ref = f" ({r['ref']})" if r.get("ref") else ""
    return f"{KINDS[r['kind']]} “{r['what']}”{ref}, {WHERE.get(r.get('via') or '', 'here')} at {at:%H:%M}"


def brief(app: App) -> str:
    rows = _rows(app) if alive.part_on(app, "current") else []
    return "; before that ".join(_say(r) for r in reversed(rows[-3:]))


def line(app: App, text: str) -> str:
    """For a message that points at something it doesn't name."""
    said = brief(app) if POINTS.search(text or "") else ""
    if not said:
        return ""
    return (
        f"[What you two were last on, anywhere] {said}. If they mean one of these, take it from here instead of asking "
        "which; if what they say now is about something else, ignore this."
    )
