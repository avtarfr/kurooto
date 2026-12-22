"""A project's agent (0.13.0): off until you turn it on for the project.

Each morning at threads.brief_at, one message about all of them together, and only when there's something: what waits
for you, what's new to look at, what runs today. Then, once a day, it looks at what's open in each project where
something changed since its last look, and moves it on with threads (proposed or started, as the project has it). A
thread that has waited for you longer than threads.remind_h is brought up once.

It speaks through Alive when that's on (alive/loop.py), else as an ordinary message Calm may hold. It never sends,
publishes, pays or changes your files: it only has a main chat's tools, and what threads do waits for a tap as
always."""

from __future__ import annotations

import datetime as dt
import time
from typing import TYPE_CHECKING

from kurooto import crew
from kurooto.core import inchat, limits
from kurooto.core.clock import now

if TYPE_CHECKING:
    from kurooto.app import App

LOOKED = "threads.looked"
WHY = "threads.agent"
LOOK_S = 86400  # between two looks at a project with news (sooner at MAX: core/limits.py)
LOOK_THREADS = 2  # threads it may start in one look
LATE_H = 5  # a briefing missed by more than this isn't made that day
LOOK = (
    "You look after this project for them. Nobody is waiting for this answer. Look at the threads and what was said "
    "here last, and find what is still open that you can move on without them. Pass it to its thread, or start at most "
    "{n} threads for it. Don't repeat what a thread did already and don't make up work. Then write at most two "
    "sentences on what you did. If there's nothing worth doing, answer with the one word NOTHING."
)


def on(app: App, slug: str, part: str) -> bool:
    return crew.active(app, slug) and crew.opt(app, slug, "agent") and crew.opt(app, slug, part)


def raise_(app: App, tid: str, text: str, urgency: float, setting: str) -> None:
    from kurooto import alive

    if app.is_on("alive") and alive.part_on(app, "events"):
        from kurooto.alive import loop

        loop.bring_up(app, loop.Thing(tid, text, 0.6, urgency, act_now=False, about="your projects"))
        return
    app.notify(text, kind="info", why=WHY, setting=setting, about="your projects")


# ----------------------------------------------------------------------------------------------------- the morning
def part(app: App, slug: str) -> str:
    """This project's lines of the briefing; "" when there's nothing."""
    from kurooto.crew import view

    p = view.page(app, slug)
    by = {g["id"]: g["threads"] for g in p["groups"]}
    out = [f"- {t['title']} needs you: {t['line']}" for t in by["waiting"][:4]]
    out += [f"- {t['title']} is ready: {t['line']}" for t in by["ready"][:4]]
    today = now().weekday()
    if crew.opt(app, slug, "scheduled"):
        for r in crew.load(app, slug)["every"]:
            job = app.scheduler.get(f"threads:every:{r['id']}")
            if job is not None and job.when.astimezone().date() == now().date() and today in (r.get("only") or [today]):
                out.append(f"- {job.when.astimezone():%H:%M}: {crew.clip(r['what'], 80)}")
    return "\n".join(out)


def brief(app: App) -> str:
    """The morning's one message, and each project's part in its own main chat."""
    pc, said = app.modules["calls"].chat, []
    for slug in crew.spaces(app):
        if not on(app, slug, "briefing"):
            continue
        text = part(app, slug)
        if not text:
            continue
        said.append(f"{crew.title(app, slug)}\n{text}")
        boss = crew.load(app, slug)["main"]
        if boss:
            pc.say(f"This morning:\n{text}", session=boss, quiet=True)
    if said:
        raise_(app, f"threads:brief:{now().date()}", "Your projects:\n" + "\n".join(said), 0.4, "threads.briefing")
    return "\n".join(said)


# ------------------------------------------------------------------------------------------ picking up what's open
def look(app: App, slug: str) -> str:
    """One quiet request in the main chat, with its tools. The request, or why there's none."""
    from kurooto.crew import threads

    d = crew.load(app, slug)
    news = max([int(r.get("updated") or 0) for r in crew.sessions(app, slug).values()]
               + [int((app.modules["calls"].sessions.get(d["main"]) or {}).get("updated") or 0)])  # fmt: skip
    if not threads.main(app, slug) or news <= float(d["agent"].get("looked") or 0):
        return "nothing new"
    no = crew.spend(app, slug, ai=1)
    if no:
        return no
    crew.change(app, slug, lambda x: x["agent"].update(looked=time.time()))
    boss = crew.load(app, slug)["main"]
    chat = {"reply_to": None, "session": boss}
    jid = inchat.submit(
        app,
        chat,
        inchat.context(app, chat) + LOOK.replace("{n}", str(limits.of(app, "crew.agent:LOOK_THREADS"))),
        turn=False,
        title=f"Looking after {crew.title(app, slug)}",
        lane="bg",
        quiet=True,
        background=True,
        then=LOOKED,
        then_payload={"slug": slug},
    )
    app.modules["chat"]._job_session(jid, boss)  # so it has the main chat's tools
    return jid


def looked(app: App, job, result, p: dict) -> None:
    text = str(result.text or "").strip() if result.ok else ""
    if not text or text.strip(" .").upper().startswith("NOTHING"):
        return
    boss = crew.load(app, str(p.get("slug") or ""))["main"]
    if boss:
        app.modules["calls"].chat.say(text, session=boss, quiet=True)


# ---------------------------------------------------------------------------------------------------- reminders
def remind(app: App) -> int:
    """Threads that have waited for you too long, each once for as long as it waits."""
    from kurooto.crew import view

    n, limit = 0, crew.number(app, "remind_h", 1, 720, 24) * 3600
    for slug in crew.spaces(app):
        if not on(app, slug, "remind"):
            continue
        told = crew.load(app, slug)["agent"].get("reminded") or {}
        waits = {r["id"]: r for r in view.rows(app, slug) if r["state"] == "waiting"}
        late = [r for k, r in waits.items() if k not in told and time.time() - r["updated"] > limit]
        keep = {k: v for k, v in told.items() if k in waits} | {r["id"]: time.time() for r in late}
        if keep != told:
            crew.change(app, slug, lambda d, keep=keep: d["agent"].update(reminded=keep))
        for r in late:
            raise_(app, f"threads:wait:{r['id']}:{r['updated']}",
                   f"{r['title']} in {crew.title(app, slug)} still waits for you: {r['line']}", 0.5,
                   "threads.remind")  # fmt: skip
            n += 1
    return n


def tick(app: App) -> None:
    """Every ten minutes."""
    if not crew.on(app):
        return
    slugs = [s for s in crew.spaces(app) if crew.opt(app, s, "agent")]
    if not slugs:
        return
    t, at = now(), str(app.settings.get("threads.brief_at") or "08:30")
    try:
        due = dt.datetime.combine(t.date(), dt.time.fromisoformat(at), t.tzinfo)
    except ValueError:
        due = dt.datetime.combine(t.date(), dt.time(8, 30), t.tzinfo)
    if due <= t < due + dt.timedelta(hours=LATE_H):
        today = t.date().isoformat()
        first = crew.change(
            app, crew.ALL, lambda d: d["agent"].get("day") != today and not d["agent"].update(day=today)
        )
        if first:
            brief(app)
            for slug in slugs:
                if on(app, slug, "pick_up"):
                    look(app, slug)
    elif limits.of(app, "crew.agent:LOOK_S") < LOOK_S:  # (0.15.0) at MAX not only in the morning
        for slug in slugs:
            looked_at = float(crew.load(app, slug)["agent"].get("looked") or 0)
            if on(app, slug, "pick_up") and time.time() - looked_at >= limits.of(app, "crew.agent:LOOK_S"):
                look(app, slug)
    remind(app)
