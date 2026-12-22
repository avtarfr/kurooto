"""Projects with threads (0.13.0): a project has one main chat and threads, each an ordinary chat that works on one
thing.

    threads.py   starting them (by you, by the main chat, by the project's agent, on a schedule), steering, stopping,
                 what they came to, and the tools the main chat has for it
    convert.py   an existing project into this mode and back; nothing is moved or deleted either way
    agent.py     the project's agent: the morning briefing, picking up what's open, reminders about what waits
    view.py      the overview: Waiting on you, Working, Ready to look at, Idle, Done

A thread is a chat of the phone app's list (modules/calls/sessions.py) that belongs to the project, so opening it,
writing in it and its history work as in any chat. What makes it a thread is kept here, in <state>/threads/<slug>.json;
ALL ("") is the Agent chat's, which works across every project. The feature is modules/threads.py (id "threads"): off,
or for a project not converted, its chats are plain chats again.

A project's own switches ("own") only narrow: a part that's off for all stays off. docs/wiki/dev/threads.md."""

from __future__ import annotations

import re
import threading
from typing import TYPE_CHECKING

from kurooto.core.clock import now
from kurooto.core.config import register_defaults
from kurooto.core.lock import Lock
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

ALL = ""  # the Agent chat's space: threads of every project start from it, its own belong to none
LOCK = threading.RLock()

register_defaults(
    "threads",
    {
        "start": True,  # a project's main chat may start threads (off: only you do)
        "ask_first": True,  # it proposes them first, with Start; a project can have its own answer
        "suggest": True,  # it may suggest threads by itself (off: only when you say "thread")
        "overview": True,  # the overview beside the chat
        "new_projects": True,  # a new project starts with a main chat and threads
        "everything": True,  # the Agent chat at the top of the Chat page
        "agent": True,  # a project may have its agent (each project's own is off until you turn it on)
        "briefing": True,  # its morning briefing, when there's something
        "brief_at": "08:30",
        "pick_up": True,  # once a day it looks at what's open and moves it on
        "remind": True,  # it reminds you about a thread that waits for you
        "remind_h": 24,
        "scheduled": True,  # threads that run on a schedule
        "voice": True,  # "start a thread in thesis: ..." on calls and at the desk
        "at_once": 3,  # threads working at the same time
        "a_day": 20,  # threads started in a project in a day, by Kurooto or by you
        "ai_a_day": 60,  # AI requests a project may make in a day without you typing them
    },
)
# a project's own switches, with what they are until you change them (None: as in Settings)
OWN = {"ask_first": None, "suggest": True, "overview": True, "agent": False, "briefing": True, "pick_up": True,
       "remind": True, "scheduled": True}  # fmt: skip
WORDS = {
    "ask_first": "propose threads first",
    "suggest": "suggest threads by itself",
    "overview": "the overview beside the chat",
    "agent": "the project's agent",
    "briefing": "its morning briefing",
    "pick_up": "picking up what's open",
    "remind": "reminders about what waits",
    "scheduled": "scheduled threads",
}


# --------------------------------------------------------------------------------------------------- switches
def on(app: App) -> bool:
    """The feature, and the chats it lives in."""
    from kurooto.core import projectspace

    calls = app.modules.get("calls")
    return (
        app.is_on("threads")
        and projectspace.on(app)
        and calls is not None
        and hasattr(calls, "sessions")
        and calls.sessions.on()
    )


def active(app: App, slug: str) -> bool:
    if not on(app):
        return False
    if slug == ALL:
        return app.settings.get("threads.everything") is not False
    return bool(load(app, slug)["on"])


def opt(app: App, slug: str, key: str) -> bool:
    """A part for this project: its own switch, and never on where it's off for all. "ask_first" isn't a part but a
    way of working, so there the project's own answer wins."""
    all_ = app.settings.get(f"threads.{key}") is not False
    mine = load(app, slug)["own"].get(key, OWN.get(key, True))
    if key == "ask_first":
        return all_ if mine is None else bool(mine)
    if slug == ALL and key == "agent":
        return False
    return all_ and bool(mine)


def number(app: App, key: str, low: int, high: int, default: int) -> int:
    try:
        return max(low, min(high, int(app.settings.get(f"threads.{key}"))))
    except (TypeError, ValueError):
        return default


# ----------------------------------------------------------------------------------------------------- store
def _file(app: App, slug: str):
    return app.paths.state / "threads" / f"{slug or '_all'}.json"


def load(app: App, slug: str) -> dict:
    d = jload(_file(app, slug), {}) or {}
    return {"on": False, "main": "", "own": {}, "threads": {}, "every": [], "day": {}, "agent": {}, **d}


def change(app: App, slug: str, fn):
    """fn(d) edits the project's record under its lock; what it returns comes back."""
    f = _file(app, slug)
    with LOCK, Lock(app.paths.state, "threads"):
        f.parent.mkdir(parents=True, exist_ok=True)
        d = load(app, slug)
        out = fn(d)
        jsave(f, d)
    return out


def drop(app: App, slug: str) -> None:
    """The project was removed: its chats stay as plain chats."""
    _file(app, slug).unlink(missing_ok=True)


def spaces(app: App) -> list[str]:
    """The projects in this mode."""
    from kurooto.core import projectspace

    d = app.paths.state / "threads"
    known = projectspace.projects(app) if d.is_dir() else {}
    return [f.stem for f in sorted(d.glob("*.json")) if f.stem in known and load(app, f.stem)["on"]]


def title(app: App, slug: str) -> str:
    from kurooto.core import projectspace

    return "everything" if slug == ALL else (projectspace.projects(app).get(slug) or {}).get("title") or slug


# ------------------------------------------------------------------------------------------------ which chat
def where(app: App, sid: str) -> tuple[str, str] | None:
    """(the project, "main" or "thread") for a chat, or None for a plain one."""
    if not sid or not on(app):
        return None
    row = app.modules["calls"].sessions.get(sid)
    if row is None or row.get("fresh"):
        return None
    slug = str(row.get("project") or "")
    if not active(app, slug):
        return None
    d = load(app, slug)
    if sid == d["main"]:
        return slug, "main"
    if slug == ALL and sid not in d["threads"]:  # a chat in no project is a thread only if the Agent chat started it
        return None
    return slug, "thread"


def of_job(app: App, jid: str) -> tuple[str, str, str] | None:
    """(the project, "main" or "thread", the chat) an AI request was made in."""
    chat = app.modules.get("chat")
    sid = chat._job_session(jid) if chat is not None and jid else ""
    got = where(app, sid)
    return (*got, sid) if got else None


def sessions(app: App, slug: str) -> dict[str, dict]:
    """The project's thread chats that are still there: {id: the chat's row}."""
    d = load(app, slug)
    rows = app.modules["calls"].sessions._load()["sessions"]
    return {k: r for k, r in rows.items()
            if k not in ("main", d["main"]) and not r.get("fresh") and str(r.get("project") or "") == slug
            and (slug != ALL or k in d["threads"])}  # fmt: skip


# ---------------------------------------------------------------------------------------------------- limits
def spend(app: App, slug: str, threads: int = 0, ai: int = 0) -> str:
    """Count it against today's limits, or say why not (then nothing is counted)."""
    most, most_ai = number(app, "a_day", 1, 200, 20), number(app, "ai_a_day", 1, 1000, 60)
    today = now().date().isoformat()

    def go(d: dict) -> str:
        day = d["day"] if d["day"].get("on") == today else {"on": today, "threads": 0, "ai": 0}
        if day["threads"] + threads > most:
            return f"That's over the {most} threads a day for {title(app, slug)} ({day['threads']} so far today)."
        if day["ai"] + ai > most_ai:
            return f"{title(app, slug)} has used its {most_ai} AI requests for today."
        d["day"] = {"on": today, "threads": day["threads"] + threads, "ai": day["ai"] + ai}
        return ""

    return change(app, slug, go)


def used(app: App, slug: str) -> dict:
    day = load(app, slug)["day"]
    if day.get("on") != now().date().isoformat():
        day = {}
    return {"threads": day.get("threads", 0), "ai": day.get("ai", 0),
            "a_day": number(app, "a_day", 1, 200, 20), "ai_a_day": number(app, "ai_a_day", 1, 1000, 60),
            "at_once": number(app, "at_once", 1, 6, 3)}  # fmt: skip


def clip(text: str, n: int) -> str:
    text = " ".join(re.sub(r"[*_`#>]+", "", str(text or "")).split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"
