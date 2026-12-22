"""Ring mode (0.12.1, ring): three AIs of different makes argue a question out.

    /ring <question>
    1. a card: who sits where and how many requests it takes from which AI; nothing runs before Go
    2. round 1: each writes its ideas, seeing none of the others'
       round 2: each answers the others by name: builds on, corrects, objects
       round 3: each names its top picks out of everybody's
       (ring.rounds: 2 leaves out the picks, 4 adds a second round of answers)
    3. the chair reads all of it and writes the result: every idea, the objections and what became of them, the picks,
       and what they still disagree on; Keep as a note, and Another round for more arguing

A seat whose AI fails is left out from then on; with fewer than two left it stops and says so. Kept in
<state>/ring.json."""

from __future__ import annotations

import uuid
from collections import Counter
from typing import TYPE_CHECKING

from kurooto import arena
from kurooto.core import inchat

if TYPE_CHECKING:
    from kurooto.app import App

POSTED, SUMMED = "ring.posted", "ring.summed"
STORE = arena.Store("ring.json")
POST_MAX = 3500
SEATS_MAX = 8
# who they are: the angle matters more than the model, and three of one mind would only agree
ANGLES = (
    ("Maker", "you'd have to build or do it: what works in practice, with what's at hand"),
    ("Skeptic", "you look for what's wrong: hidden costs, weak evidence, what happens when it fails"),
    ("Outsider", "you come from another field: what the others take for granted, and what is done elsewhere"),
    ("Reader", "you're the one it's for: what they'd really want, use and understand"),
    ("Researcher", "you go by what is known: look things up, say how sure it is and where it's from"),
    ("Planner", "you think about order and time: what comes first, what it depends on, what it really takes"),
    ("Dreamer", "you ask what it could be if nothing were in the way, then name the one thing that is"),
    ("Newcomer", "you know nothing about it: ask the simple questions the others skip"),
)
RULES = """You are {name} on a panel of {n} that works on one question. Your angle: {angle}.
The others: {others}.

The question:
{q}
"""
ROUND = {
    "ideas": "Write your ideas: 3 to 5, one short paragraph each, most useful first. Concrete enough to act on. No "
    "introduction.",
    "answers": "Below is what everybody has written. Answer 2 to 4 of the others' points, by name: build on one, "
    "correct one, object to one. Say what would change your mind. Don't repeat your own ideas and don't be polite "
    "about a bad one.",
    "picks": "Below is everything so far. Name your top 3 out of all of it, yours or the others' (credit them), one "
    "or two sentences each, best first; with each, the strongest objection to it. Drop your own idea if a better one "
    "came up.",
}
CHAIR = """A panel worked on the question below, in rounds. Write the result for the person who asked.

- Start with the answer: what to do, in two or three sentences.
- Then every distinct idea, merged where they met, credited by name, one or two lines each.
- Then the objections that matter and whether they were answered.
- Then the picks: how many chose what.
- Last, what they still disagree on, and what would settle it.
Be fair to the minority view. Add nothing they didn't say. Plain words, short lines, headings where they help.

The question:
{q}

{board}"""


def _set(app: App, key: str):
    return app.settings.get(f"ring.{key}")


def seats(app: App) -> list[dict]:
    """The panel: [{"name", "angle", "spec", "ai"}], the AIs that are set up here, in turn over the angles."""
    specs = [str(s) for s in _set(app, "seats") or [] if arena.ready(app, str(s))][:SEATS_MAX]
    return [{"name": n, "angle": a, "spec": s, "ai": arena.label(app, s)}
            for (n, a), s in zip(ANGLES, specs, strict=False)]  # fmt: skip


def plan(rounds: int) -> list[str]:
    n = max(2, min(4, int(rounds or 3)))
    return {2: ["ideas", "answers"], 3: ["ideas", "answers", "picks"], 4: ["ideas", "answers", "answers", "picks"]}[n]


def cost(app: App, panel: list[dict], rounds: int) -> str:
    """ "7 requests to Claude Code and 3 to Antigravity"."""
    used: Counter = Counter()
    for s in panel:
        used[arena.program(app, s["spec"])] += rounds
    used[arena.program(app, str(_set(app, "chair") or ""))] += 1
    parts = [f"{n} request{'s' if n != 1 else ''} to {ai}" for ai, n in used.most_common()]
    return ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]


def start(app: App, question: str, chat: dict | None = None, card: bool = True) -> str:
    """card=False: asked on the Arena page, where who sits and what it costs is beside the button."""
    q = question.strip()
    if q.lower() == "stop":
        return stop(app)
    if len(q) < 8:
        return "What should they argue about? /ring <question>. /ring stop ends one."
    if _running(app):
        return "A panel is at work already. /ring stop ends it."
    panel = seats(app)
    if len(panel) < 2:
        return (
            "A panel needs at least two seats whose AI is set up here. Settings → Competition and ring mode picks them."
        )
    kinds = plan(_set(app, "rounds"))
    rec = {"id": "r" + uuid.uuid4().hex[:8], "q": q[:6000], "at": arena.now(), "chat": chat, "ref": None,
           "seen": inchat.context(app, chat), "seats": panel,
           "plan": kinds, "round": 0, "posts": [], "out": [], "jobs": [], "state": "card", "result": ""}  # fmt: skip
    STORE.save(app, rec)
    app.events.emit("arena_step", id=rec["id"], what="ring")
    if not card or _set(app, "ask_first") is False:
        return go(app, rec["id"])
    who = "\n".join(f"- {s['name']} ({s['ai']})" for s in panel)
    price = f"It takes {cost(app, panel, len(kinds))}, in {len(kinds)} rounds."
    arena.tell(
        app, rec, "ring", f"A panel of {len(panel)} on: {q[:300]}\n{who}\n\n{price}", [("Go", "go"), ("No", "no")]
    )
    return "Here's who would sit on it, and what it costs."


def _running(app: App) -> dict | None:
    return next((r for r in STORE.all(app).values() if r["state"] in ("running", "summing")), None)


def go(app: App, rid: str) -> str:
    with arena.LOCK:
        rec = STORE.get(app, rid)
        if rec is None or rec["state"] != "card":
            return "That panel isn't waiting to start."
        if _running(app):
            return "A panel is at work already. /ring stop ends it."
        rec["state"] = "running"
        STORE.save(app, rec)
    _round(app, rid)
    where = " The Arena page shows what each writes." if _set(app, "page") is not False else ""
    return f"They're at it.{where} The result comes here."


def board(rec: dict, upto: int = 99) -> str:
    out = []
    for n, kind in enumerate(rec["plan"][:upto]):
        for p in rec["posts"]:
            if p["round"] == n:
                out.append(f"### {p['name']}, round {n + 1} ({kind})\n{p['text']}")
    return "\n\n".join(out)


def _plain(app: App, rec: dict) -> bool:
    return _set(app, "knows_you") is False or inchat.fresh(app, rec["chat"])


def _line(app: App, rec: dict) -> None:
    """Where the panel is, in the chat it was asked in: one line that changes in place."""
    n, last = rec["round"], len(rec["plan"])
    live = rec["state"] in ("running", "summing")
    if rec["state"] == "running":
        here = {p["name"] for p in rec["posts"] if p["round"] == n}
        rows = [f"{s['name']} ({s['ai']}): {'done' if s['name'] in here else 'writing'}" for s in _in(rec)]
        text = f"The panel, round {n + 1} of {last} ({rec['plan'][n]})\n" + "\n".join(rows)
    else:
        text = "The panel: " + {"summing": "the chair is writing the result", "done": f"done, {last} rounds"}.get(
            rec["state"], "stopped"
        )
    ref = inchat.show(app, rec["chat"], rec.get("ref"), text, [[("Stop", f"ring:{rec['id']}:stop")]] if live else None)
    if ref != rec.get("ref"):
        with arena.LOCK:
            STORE.save(app, {**(STORE.get(app, rec["id"]) or rec), "ref": ref})


def _in(rec: dict) -> list[dict]:
    return [s for s in rec["seats"] if s["name"] not in rec["out"]]


def _round(app: App, rid: str) -> None:
    """Ask everybody still in for this round's post."""
    with arena.LOCK:
        rec = STORE.get(app, rid)
        n, kind, panel = rec["round"], rec["plan"][rec["round"]], _in(rec)
        jobs = []
        for s in panel:
            others = ", ".join(f"{o['name']} ({o['angle'].split(':')[0]})" for o in panel if o is not s)
            prompt = (
                rec["seen"]
                + RULES.format(name=s["name"], n=len(panel), angle=s["angle"], others=others, q=rec["q"])
                + "\n"
            )
            prompt += ROUND[kind] + (f"\n\n{board(rec, n)}" if n else "")
            jobs.append(arena.ask(app, s["spec"], prompt, f"Panel: {s['name']}, round {n + 1}", POSTED,
                                  {"id": rid, "seat": s["name"], "round": n},
                                  plain=_plain(app, rec)))  # fmt: skip
        rec["jobs"] = jobs
        STORE.save(app, rec)
        _line(app, rec)
    app.events.emit("arena_step", id=rid, what="ring", round=n + 1)


def posted(app: App, job, result, payload: dict) -> None:
    with arena.LOCK:
        rec = STORE.get(app, payload.get("id", ""))
        name, n = payload.get("seat"), payload.get("round")
        if rec is None or rec["state"] != "running" or rec["round"] != n:
            return
        text = str(result.text or "").strip() if result.ok else ""
        s = next(x for x in rec["seats"] if x["name"] == name)
        if text:
            who = "" if not arena.stood_in(app, s["spec"], job) else arena.label(app, str(job.brain))
            rec["posts"].append({"round": n, "name": name, "text": text[:POST_MAX], "at": arena.now(), "by": who})
        else:
            rec["out"].append(name)
        waiting = {x["name"] for x in _in(rec)} - {p["name"] for p in rec["posts"] if p["round"] == n}
        left = len(_in(rec))
        if not waiting:
            rec["round"] = n + 1
            if left < 2:
                rec["state"] = "failed"
            elif n + 1 >= len(rec["plan"]):
                rec["state"] = "summing"
        STORE.save(app, rec)
    app.events.emit("arena_step", id=rec["id"], what="ring", seat=name)
    if waiting or rec["state"] != "running":
        _line(app, rec)
    if waiting:
        return
    if rec["state"] == "failed":
        arena.tell(app, rec, "ring", "The panel stopped: fewer than two of its AIs could answer. They may be at their "
                                     "limits; try again later.")  # fmt: skip
    elif rec["state"] == "summing":
        jid = arena.ask(app, str(_set(app, "chair") or ""), rec["seen"] + CHAIR.format(q=rec["q"], board=board(rec)),
                        "Panel: the result", SUMMED, {"id": rec["id"]}, plain=_plain(app, rec))  # fmt: skip
        with arena.LOCK:
            STORE.save(app, {**(STORE.get(app, rec["id"]) or rec), "jobs": [jid]})
    else:
        _round(app, rec["id"])


def summed(app: App, job, result, payload: dict) -> None:
    with arena.LOCK:
        rec = STORE.get(app, payload.get("id", ""))
        if rec is None or rec["state"] != "summing":
            return
        rec["result"] = str(result.text or "").strip() if result.ok else ""
        rec["state"] = "done"
        STORE.save(app, rec)
    app.events.emit("arena_step", id=rec["id"], what="ring")
    _line(app, rec)
    text = rec["result"] or f"The chair couldn't write it up, so here is what they said last:\n\n{_last(rec)}"
    if rec["out"]:
        text += f"\n\n({', '.join(rec['out'])} dropped out: that AI couldn't answer.)"
    arena.tell(app, rec, "ring", text, [("Keep as a note", "note"), ("Another round", "more")])
    inchat.keep(app, rec["chat"], rec["q"], text)


def _last(rec: dict) -> str:
    n = max((p["round"] for p in rec["posts"]), default=0)
    return "\n\n".join(f"{p['name']}: {p['text']}" for p in rec["posts"] if p["round"] == n)


def more(app: App, rid: str) -> str:
    """Another round of answers and fresh picks, then a new result."""
    with arena.LOCK:
        rec = STORE.get(app, rid)
        if rec is None or rec["state"] != "done":
            return "That panel isn't here any more."
        if _running(app):
            return "A panel is at work already. /ring stop ends it."
        if len(rec["plan"]) >= 8:
            return "They've been at it for 8 rounds. Start a new one with what's still open."
        rec["plan"] = [*rec["plan"], "answers", "picks"]
        rec["state"], rec["ref"] = "running", None  # a new line, below the result
        STORE.save(app, rec)
    _round(app, rid)
    return f"Two more rounds: {cost(app, _in(rec), 2)}."


def note(app: App, rid: str) -> str:
    from kurooto.core import layout
    from kurooto.modules.library import capture

    rec = STORE.get(app, rid)
    if rec is None or rec["state"] != "done":
        return "That panel isn't here any more."
    text = f"Question: {rec['q']}\n\n{rec['result']}\n\n## What each said\n\n{board(rec)}"
    f = capture(app, text, title=f"Panel: {rec['q'][:70]}", source="ring mode")
    return f"Kept as a note: {layout.shown(app, f)}"


def stop(app: App) -> str:
    with arena.LOCK:
        rec = _running(app)
        if rec is None:
            return "No panel is at work."
        rec["state"] = "stopped"
        STORE.save(app, rec)
    arena.stop_jobs(app, rec["jobs"])
    app.events.emit("arena_step", id=rec["id"], what="ring")
    _line(app, rec)
    return "Stopped the panel. What they'd written is on the Arena page."


def button(app: App, rid: str, act: str) -> str:
    if act == "go":
        return go(app, rid)
    if act == "more":
        return more(app, rid)
    if act == "note":
        return note(app, rid)
    if act == "stop":
        return stop(app)
    with arena.LOCK:
        rec = STORE.get(app, rid)
        if rec is not None and rec["state"] == "card":
            STORE.save(app, {**rec, "state": "stopped"})
    app.events.emit("arena_step", id=rid, what="ring")
    return "Left it."


def resume(app: App) -> None:
    """After a restart: a panel whose requests are gone is stopped, not left "at work" for ever."""
    rec = _running(app)
    if rec is None:
        return
    live = [j for j in (app.jobs.get(x) for x in rec["jobs"]) if j is not None and j.status in ("queued", "running")]
    if not live:
        STORE.save(app, {**rec, "state": "stopped"})


def page(app: App) -> dict:
    """For the Arena page: the last panels, the newest first, with every post."""
    rows = [r for r in list(STORE.all(app).values())[::-1] if r["state"] != "stopped" or r["posts"]][:8]
    keys = ("id", "q", "at", "seats", "plan", "round", "posts", "out", "state", "result")
    panel = seats(app)
    return {"rows": [{k: r[k] for k in keys} for r in rows], "seats": panel,
            "cost": cost(app, panel, len(plan(_set(app, "rounds")))) if len(panel) > 1 else ""}  # fmt: skip
