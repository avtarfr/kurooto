"""Doing what it said it would do (0.11.0, alive.follow).

"I'll check that tonight" was only written down before (mind/promises.py), and owned up to when nothing happened. Now
it becomes a real task: at that time your AI gets what was promised and the words around it, does it with Kurooto's
tools, and the result comes back to you as whatever fits (alive/loop.py).

    made(app, row, text)      Brain's promises noted a new one: a doing verb is booked for just before it's due
    run(app, payload)         it's time: the request goes out as background work
    done(app, job, result, p) the answer: the promise is kept, and the result is brought up

Promises to remind or call need no work of this kind: the reminder or the call itself keeps them.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import loop
from kurooto.core.clock import now
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-follow.json"
ACTION = "alive.follow_run"
THEN = "alive_follow"
KEYED = ("remind", "call", "ping")  # kept by the reminder or the call itself
BEFORE_MIN = 10  # started this long before it's due, so it's ready by then
AROUND = 1500  # characters of what was said around the promise, for the AI
KEEP = 40
SILENT = "NOTHING TO DO"
PROMPT = """Earlier you told them: "{promise}" (said {made}). It's time to do it. What was said around it:

{around}

Do it now with what you have: your tools, their notes when it needs them, the web when it's about the world. Then \
answer with the result, at most four short sentences, starting with what it's about (they may have forgotten). If it \
can't be done, say that and why in one sentence; never say it's done when it isn't. Don't promise anything new. If it \
was only a way of speaking, or it's settled already, answer exactly: {silent}"""


def made(app: App, row: dict, text: str) -> bool:
    """A promise was noted: book the work. False when it needs none."""
    if not alive.part_on(app, "follow") or str(row.get("act") or "").split(" ")[0].lower() in KEYED:
        return False
    chat = app.modules.get("chat")
    asked = ""
    try:  # the message it answered, when there is one: "that" in the promise points there
        last = (jload(chat.history_file, []) or [])[-1:]
        asked = f"They said: {last[0]['user'][:400]}\n" if last else ""
    except Exception:
        pass
    rows = jload(app.paths.state / FILE, {}) or {}
    rows[row["id"]] = {"promise": row["text"], "around": (asked + "You said: " + text)[:AROUND], "at": row["made_at"]}
    jsave(app.paths.state / FILE, dict(list(rows.items())[-KEEP:]))
    due = dt.datetime.fromtimestamp(float(row["due"]))
    when = max(now() + dt.timedelta(minutes=1), due - dt.timedelta(minutes=BEFORE_MIN))
    app.scheduler.at(when, ACTION, {"id": row["id"]}, key=f"alive:follow:{row['id']}", module="alive")
    return True


def run(app: App, p: dict | None) -> str:
    """Its time has come. Returns the request's id ("" when there's nothing to run)."""
    from kurooto.mind import promises

    pid = str((p or {}).get("id") or "")
    r = (jload(app.paths.state / FILE, {}) or {}).get(pid)
    if not r or not alive.part_on(app, "follow") or not promises.doing(app, pid):
        return ""
    prompt = PROMPT.format(
        promise=r["promise"],
        made=f"{dt.datetime.fromtimestamp(float(r['at'])):%A %H:%M}",
        around=r["around"],
        silent=SILENT,
    )
    return app.jobs.submit(
        prompt,
        title=r["promise"][:80],
        quiet=True,
        background=True,
        then=THEN,
        then_payload={"id": pid, "promise": r["promise"]},
        why="alive.follow",
    )


def done(app: App, job, result, p: dict) -> None:
    from kurooto.mind import promises

    pid = str(p.get("id") or "")
    rows = jload(app.paths.state / FILE, {}) or {}
    rows.pop(pid, None)
    jsave(app.paths.state / FILE, rows)
    text = (result.text or "").strip()
    if not result.ok or not text:
        promises.settle(app, pid, "broken")
        what = str(p.get("promise") or "").replace("I'll", "I said I'd", 1)
        text = f"{what}, but the request failed. Ask me again and I'll do it straight away."
        loop.bring_up(app, loop.Thing(f"follow:{pid}", text, 0.6, 0.6, about=job.title))
        return
    promises.settle(app, pid, "kept")
    if text.upper().startswith(SILENT):
        return
    loop.bring_up(app, loop.Thing(f"follow:{pid}", text[:1500], 0.65, 0.65, about=job.title))


def waiting(app: App) -> list[str]:
    """What it still has to do, in its own words, for Alive's page."""
    return [r["promise"] for r in (jload(app.paths.state / FILE, {}) or {}).values()]
