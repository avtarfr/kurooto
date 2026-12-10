"""Prompts on a schedule (0.10.3, chat.every): "/every mon 09:00 summarise the new arXiv papers on stochastic
parameterisation" asks your AI that, every Monday at 09:00, in the chat you typed it in.

    /every <when> <prompt>   when: "day 08:00" (every day), "mon 09:00" (a weekday: mon..sun), "weekday 08:00"
                             (Monday to Friday), "6h" (every 6 hours; 1 to 24)
    /every                   the list, numbered; /every stop <n> ends one; /every now <n> runs one now

Where the answer goes: a phone app or dashboard chat gets it in that chat, as if you had asked there (its project, AI
and context apply), after a quiet line "Every …: <prompt>"; Telegram and Kurooto's own chat get it as Kurooto's own
message, which Calm counts and can hold for the evening (reason chat.every). Kept in <state>/chat/every.json; each runs
from the scheduler as chat:every:<id>. At most MAX of them. Turned off, none run (they stay listed)."""

from __future__ import annotations

import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

MAX = 20
ACTION = "chat.every"
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WHEN = re.compile(
    r"(?i)^(day|daily|weekday|weekdays|mon|tue|wed|thu|fri|sat|sun)\w*\s+(\d{1,2}):(\d{2})\s+(.+)$|^(\d{1,2})\s*h\s+(.+)$",
    re.S,
)


def on(app: App) -> bool:
    return app.settings.get("chat.every") is not False


def _file(app: App):
    return app.paths.state / "chat" / "every.json"


def rows(app: App) -> list[dict]:
    return [r for r in jload(_file(app), []) or [] if isinstance(r, dict) and r.get("id")]


def specs(when: str, h: int, m: int) -> list[str]:
    """The scheduler's specs for a <when>: several for "weekday" (one per day)."""
    w = when.lower()[:3]
    t = f"{h:02d}:{m:02d}"
    if w in ("day", "dai"):
        return [f"daily {t}"]
    if w == "wee":
        return [f"weekly {d} {t}" for d in DAYS[:5]]
    return [f"weekly {w} {t}"]


def parse(text: str) -> tuple[list[str], str, str] | str:
    """(specs, the prompt, how it reads) or why not."""
    m = WHEN.match(text.strip())
    if not m:
        return "Say when, then what: /every day 08:00 <prompt>, /every mon 09:00 <prompt>, /every 6h <prompt>."
    if m[5]:
        n = int(m[5])
        if not 1 <= n <= 24:
            return "Every 1 to 24 hours."
        return [f"every {n}h"], m[6].strip(), f"every {n} h"
    h, mi = int(m[2]), int(m[3])
    if not (0 <= h < 24 and 0 <= mi < 60):
        return "No such time."
    w = m[1].lower()
    label = {"day": "every day", "daily": "every day", "weekday": "weekdays", "weekdays": "weekdays"}.get(
        w, f"every {w[:3]}"
    )
    return specs(w, h, mi), m[4].strip(), f"{label} at {h:02d}:{mi:02d}"


def schedule(app: App, r: dict) -> None:
    for i, spec in enumerate(r["specs"]):
        app.scheduler.every(f"chat:every:{r['id']}:{i}", spec, ACTION, {"id": r["id"]}, module="chat")


def start(app: App) -> None:
    """At start (the chat module's): the action, and every kept prompt on the scheduler."""
    app.scheduler.action(ACTION, lambda p: fire(app, (p or {}).get("id", "")))
    app.scheduler.cancel_prefix("chat:every:")
    for r in rows(app):
        schedule(app, r)


def add(app: App, text: str, session: str) -> str:
    got = parse(text)
    if isinstance(got, str):
        return got
    sp, prompt, label = got
    if len(prompt) < 3:
        return "What should it ask? Give the prompt after the time."
    have = rows(app)
    if len(have) >= MAX:
        return f"You have {MAX} scheduled prompts; /every stop <n> one first."
    r = {"id": uuid.uuid4().hex[:8], "specs": sp, "label": label, "prompt": prompt[:2000], "session": session or "main",
         "made": time.time()}  # fmt: skip
    jsave(_file(app), [*have, r])
    schedule(app, r)
    app.events.emit("chat_every", op="add")
    return f"Done: {label}, I'll ask your AI “{prompt[:80]}” here. /every lists them."


def stop(app: App, n: str) -> str:
    have = rows(app)
    try:
        r = have[int(n) - 1]
    except (ValueError, IndexError):
        return "Which one? /every lists them by number."
    jsave(_file(app), [x for x in have if x["id"] != r["id"]])
    app.scheduler.cancel_prefix(f"chat:every:{r['id']}:")
    return f"Stopped: {r['label']}, “{r['prompt'][:60]}”."


def listing(app: App) -> str:
    have = rows(app)
    if not have:
        return "No scheduled prompts. /every day 08:00 <prompt> asks your AI that every day, here."
    lines = [f"{i}. {r['label']}: {r['prompt'][:80]}" + ("" if r["session"] == "main" else " (in its chat)")
             for i, r in enumerate(have, 1)]  # fmt: skip
    return "Scheduled prompts" + ("" if on(app) else " (off: chat.every)") + ":\n" + "\n".join(lines)


def fire(app: App, rid: str) -> str:
    """Ask it now: in its chat when that's a phone app or dashboard chat, else as Kurooto's own message."""
    r = next((x for x in rows(app) if x["id"] == rid), None)
    if r is None or not on(app):
        return "skipped"
    app.events.emit("chat_every", op="run")
    calls = app.modules.get("calls")
    sid = r["session"]
    if sid != "main" and calls is not None and hasattr(calls, "chat") and calls.sessions.get(sid) is not None:
        calls.chat.scheduled(sid, r["prompt"], r["label"])
        return "asked in its chat"
    app.jobs.submit(r["prompt"], title=f"{r['label'].capitalize()}: {r['prompt'][:50]}", why=ACTION)
    return "asked"


def command(app: App, arg: str, session: str = "main") -> str:
    words = arg.split()
    if not words or words[0] == "list":
        return listing(app)
    if not on(app):
        return "Scheduled prompts are off (Settings: chat.every)."
    if words[0] == "stop":
        return stop(app, words[1] if len(words) > 1 else "")
    if words[0] == "now":
        have = rows(app)
        try:
            return "Asking now: " + fire(app, have[int(words[1]) - 1]["id"]) + "."
        except (ValueError, IndexError):
            return "Which one? /every lists them by number."
    return add(app, arg, session)
