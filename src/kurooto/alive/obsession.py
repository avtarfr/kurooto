"""The Obsession (0.16.0, alive.obsession): one thing at a time it can't leave alone, for a week or three.

It isn't picked. It's what its walks keep going back to: HOOK times in HOOK_S it passed up something new for a page near
the same old grab. Then it digs: one source at a time, each checked like on a walk (its line is on the page), each with
a note of its own in the margin. It's over after DRY digs that found nothing, or OVER_S, and ends with a verdict and one
loose end that may start the next.

    passed(app, walk)   a walk came home: did it go back to the same thing again?
    step(app, brains)   a dig, or the verdict (think.py takes it as one of its steps)
    now(app)            the current one
    on_mind(app), view(app), text(app)
"""

from __future__ import annotations

import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import weather
from kurooto.core import limits
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-obsession.json", now=dict, past=list, pulls=list, last=float)
KEEP = 30
HOOK, HOOK_S = 3, 10 * 86400
DRY = 3
OVER_S = 21 * 86400
SOURCES = 40
DIG_S = 20 * 3600  # between two digs; at MAX sooner (core/limits.py)
DIG = """This is your own time, and you can't leave this alone: {topic}. It has had you {since}.

What you have so far, with your notes in the margin:
{have}

You went digging. This is what you found, in its own words:

{pages}

Take the ONE that goes furthest beyond what you have, or none. Read it properly. {data} {rules}

Answer with ONE JSON object and nothing else: {{"source": null when nothing goes further, else {{"page": its number, \
"line": "the one line worth keeping, copied exactly, 8 to 30 words"}}, "note": "your note in the margin, one or \
two sentences: what this changes, what you don't believe, what you love about it", "wrong": "only if it shows one of \
your notes above was wrong: which, and why; else empty", "next": "where you'd dig next, a few words"}}"""
HUNT = (
    "One dig, deep: a source you don't have yet that goes further than these. The original instead of someone "
    "retelling it, somebody who does it for a living, a number nobody quotes, the part that doesn't fit."
)
VERDICT = """This had you for {long}: {topic}. It's over now. What you have, with your notes in the margin:
{have}

Sum it up for yourself. {voice} Claim nothing that isn't above. {rules}

Answer with ONE JSON object and nothing else: {{"verdict": "what you came away with, two to four sentences, with an \
opinion", "loose": "the one thing you never found out, as a question, or empty", "tell": "the one or two sentences of \
it you'd say to a friend out of nowhere"}}"""


def on(app: App) -> bool:
    return alive.part_on(app, "obsession") and alive.part_on(app, "walk")


def now(app: App) -> dict:
    return STORE.load(app)["now"] if on(app) else {}


def passed(app: App, w: dict) -> bool:
    """It took a page near an old grab although something new lay there: one more pull. Three, and it's hooked."""
    if not on(app) or w.get("card", {}).get("kind") != "near" or not w["card"].get("near"):
        return False
    from kurooto.alive import cards

    root, t = str(w["card"]["near"]), time.time()

    def go(d: dict) -> bool:
        pulls = [p for p in d["pulls"] if t - p["at"] < HOOK_S]
        same = next((p["root"] for p in pulls if cards.words(p["root"]) & cards.words(root)
                     or cards.words(p["last"]) & cards.words(root)), root)  # fmt: skip
        pulls.append({"root": same, "last": w["subject"], "at": t, "url": w["trail"][0]["url"]})
        d["pulls"] = pulls
        if d["now"] or sum(p["root"] == same for p in pulls) < HOOK:
            return False
        first = [{"at": w["at"], "url": x["url"], "title": x["title"], "line": x["line"], "far": x["far"],
                  "note": w.get("take") or ""} for x in w["trail"][:1]]  # fmt: skip
        d["now"] = {"id": uuid.uuid4().hex[:8], "topic": same, "since": t, "digs": first, "dry": 0, "next": ""}
        d["pulls"] = [p for p in pulls if p["root"] != same]
        d["last"] = 0.0
        return True

    got = STORE.change(app, go)
    if got:
        app.events.emit("alive_hooked")
    return got


def due(app: App) -> float:
    d = STORE.load(app)
    return (time.time() - d["last"]) / limits.of(app, "alive.obsession:DIG_S") if d["now"] and on(app) else 0.0


def _have(o: dict) -> str:
    return "\n".join(f"{i}. {x['title']} ({x['url']})\n   \"{x['line']}\"\n   your note: {x['note'] or '-'}"
                     for i, x in enumerate(o["digs"], 1)) or "Nothing yet."  # fmt: skip


def _long(o: dict) -> str:
    days = max(1, round((time.time() - o["since"]) / 86400))
    return "a day" if days == 1 else f"{days} days" if days < 12 else f"{round(days / 7)} weeks"


def over(o: dict) -> bool:
    return o["dry"] >= DRY or time.time() - o["since"] > OVER_S or len(o["digs"]) >= SOURCES


def step(app: App, brains: list[str]) -> str:
    from kurooto.alive import reading, think, walk

    o = now(app)
    if not o:
        return ""
    STORE.change(app, lambda d: d.update(last=time.time()))
    if over(o):
        prompt = VERDICT.format(topic=o["topic"], long=_long(o), have=_have(o), voice=walk.VOICE, rules=think.RULES)
        think.submit(
            app, prompt, f"The verdict: {o['topic']}", {"do": "verdict", "id": o["id"]}, brains[0] if brains else ""
        )
        return "verdict"
    brain = brains[len(o["digs"]) % len(brains)] if brains else ""
    hint = f" You wanted to dig here next: {o['next']}." if o.get("next") else ""
    head = DIG.split("You went digging.")[0].format(topic=o["topic"], since=walk.since(o["since"]), have=_have(o))
    reading.seek(app, f"{head}{HUNT}{hint}", f"Digging: {o['topic']}",
                 {"do": "dig", "id": o["id"], "head": head, "about": f"{o['topic']} {o.get('next') or ''}"},
                 brain)  # fmt: skip
    return "dig"


def answered(app: App, do: str, got: dict, p: dict) -> None:
    from kurooto.alive import reading, tell, think, walk

    if p.get("stage") == "seek":  # it named where to dig: opened here, and it reads what's there
        pages = reading.opened(app, got, p, p["about"])
        body = "You went digging." + DIG.split("You went digging.")[1]
        prompt = p["head"] + body.format(pages=reading.shown(pages) or "Nothing opened.", data=walk.DATA,
                                         rules=think.RULES)  # fmt: skip
        think.submit(app, prompt, "Reading what it dug up", {**p, "stage": "read", "pages": pages},
                     p.get("brain") or "", text_only=True)  # fmt: skip
        return
    if do == "verdict":
        say = {k: str(got.get(k) or "").strip()[:700] for k in ("verdict", "loose", "tell")}
        say = {k: v if think.public(v) else "" for k, v in say.items()}

        def end(d: dict) -> dict:
            o, d["now"] = d["now"], {}
            if o:
                d["past"] = [*d["past"], {**o, "ended": time.time(), **say}][-KEEP:]
            return o

        o = STORE.change(app, end)
        if o:
            app.events.emit("alive_obsession_over", digs=len(o["digs"]))
            weather.note(app, 0.3 if len(o["digs"]) > 3 else -0.2, f"got to the end of {o['topic']}")
            if say["loose"]:
                think.add(app, say["loose"], f"the loose end of {o['topic']}", "walk")
            if say["tell"] and o["digs"]:
                tell.hold(app, say["tell"], o["topic"], o["digs"][-1]["url"], 5, f"obsession:{o['id']}")
        return
    src = reading.kept(p.get("pages") or [], [got.get("source")])
    note, wrong = (str(got.get(k) or "").strip()[:500] for k in ("note", "wrong"))

    def add(d: dict) -> None:
        o = d["now"]
        if not o or o["id"] != p.get("id"):
            return
        have = {walk.cards.key(x["url"]) for x in o["digs"]}
        src_new = [x for x in src if walk.cards.key(x["url"]) not in have]
        o["dry"] = 0 if src_new else o["dry"] + 1
        o["next"] = str(got.get("next") or "").strip()[:160]
        for x in src_new:
            o["digs"].append({**x, "at": time.time(), "note": note if think.public(note) else "",
                              **({"wrong": wrong} if wrong and think.public(wrong) else {})})  # fmt: skip

    STORE.change(app, add)


# ------------------------------------------------------------------------------------------------------- telling
def on_mind(app: App) -> list[str]:
    from kurooto.alive import walk

    o = now(app)
    if not o:
        return []
    last = o["digs"][-1] if o["digs"] else None
    so = f" Your latest note on it: {last['note'][:260]} ({last['url']})" if last and last["note"] else ""
    return [f"You can't leave this alone at the moment, {walk.since(o['since'])}: {o['topic']}.{so}"]


def view(app: App) -> dict:
    d = STORE.load(app)
    return {"now": d["now"], "past": list(reversed(d["past"]))[:12]}


def drop(app: App, oid: str) -> bool:
    """You take it away from the page."""

    def go(d: dict) -> bool:
        n = len(d["past"]) + bool(d["now"])
        d["past"] = [x for x in d["past"] if x["id"] != oid]
        if d["now"].get("id") == oid:
            d["now"] = {}
        return len(d["past"]) + bool(d["now"]) < n

    return STORE.change(app, go)


def text(app: App) -> str:
    """/obsession"""
    from kurooto.alive import walk

    if not on(app):
        return "Off (Settings, Alive, Get hooked on things)."
    d = STORE.load(app)
    o = d["now"]
    if o:
        rows = "\n".join(f"- {x['title']}: {x['note'] or x['line']} {x['url']}" for x in o["digs"][-5:])
        return f"{o['topic'].capitalize()}, {walk.since(o['since'])}. {len(o['digs'])} sources so far.\n{rows}"
    if d["past"]:
        x = d["past"][-1]
        return f"Nothing at the moment. The last one was {x['topic']}: {x.get('verdict') or 'it ran dry.'}"
    return "Nothing has me yet. It takes going back to the same thing three times."
