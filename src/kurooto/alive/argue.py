"""The Argument (0.16.0, alive.argue): Kurooto holds views, says up front what would change them, and when you object it
goes and checks instead of folding or digging in. And every so often it goes back to something it told you, and takes it
back out loud if it was wrong.

A view comes from a walk or a question it settled, or from an argument itself: a claim, why, and what would flip it,
written down on the day, so that can't move afterwards.

    held -> open (you objected) -> held | changed (it came back) | shelved ("drop it")

    hold(app, view, subject, trail)    a new view
    object(app, a)                     the tool my_view_challenged: your objection goes with it
    step(app, brains)                  off to check: your objections first, then one old claim of its own
    line(app, text)                    a view of its own about what you're on
"""

from __future__ import annotations

import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import cards, loop, reading, weather
from kurooto.core import limits
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-views.json", views=list, last=float, rechecked=dict)
KEEP = 150
RECHECK_AGE_S = 45 * 86400  # something it told you longer ago isn't gone back to
RECHECK_S = 24 * 3600  # between two looks back; at MAX sooner (core/limits.py)
ARGUE = """You hold this view, {since}: {claim}
Why: {why}
What you said would change your mind, then: {flips}
{rounds}
They object, in their words: "{objection}"

You went and looked. This is what the pages say, in their own words:

{pages}

Now decide, by what's there. No folding to be nice, no digging in to save face. If the thing you said would change \
your mind is there, you change it. If the pages don't settle it, say that. {data} {rules}

From each page you lean on, copy one line word for word, 8 to 30 words.

Answer with ONE JSON object and nothing else: {{"outcome": "stand" (they're wrong about this), "partly" (only if you \
can name exactly which part), "changed" (you were wrong) or "unsettled", "trail": [{{"page": its number, "line": \
"copied exactly"}}], "claim": "your view now, one sentence about the thing itself, not about \
the pages", "flips": "what would change it from here", "say": \
"what you say when you come back to them, one to three sentences, starting with where it landed. {voice}"}}"""
RECHECK = """You told them this {when}: {text}
Where it came from: {url}

You went back to it. This is what the pages say, in their own words:

{pages}

Go over it as if someone else had said it and you'd love to catch them out. Is it true, as said? Did the page really \
say that, does a better source say otherwise, did you leave out the part that changes it? {data} {rules}

From each page you lean on, copy one line word for word, 8 to 30 words.

Answer with ONE JSON object and nothing else: {{"holds": true or false, "trail": [{{"page": its number, "line": \
"copied exactly"}}], "say": "only when it doesn't hold: how you take it back, one or two sentences, what you said and \
what's true. {voice}"}}"""


def on(app: App) -> bool:
    return alive.part_on(app, "argue")


def _find(d: dict, vid: str) -> dict | None:
    return next((v for v in d["views"] if v["id"] == vid), None)


def _same(a: str, b: str) -> bool:
    x, y = cards.words(a), cards.words(b)
    return bool(x and y) and len(x & y) >= 0.6 * min(len(x), len(y))


def hold(app: App, view: dict, subject: str, trail: list[dict] | None = None, state: str = "held") -> dict | None:
    from kurooto.alive import think

    claim, why, flips = (" ".join(str(view.get(k) or "").split())[:300] for k in ("claim", "why", "flips"))
    if not on(app) or not claim or not flips or not think.public(f"{claim} {why} {flips}"):
        return None
    v = {"id": uuid.uuid4().hex[:8], "claim": claim, "why": why, "flips": flips, "subject": subject[:60],
         "urls": [p["url"] for p in trail or []][:4], "at": time.time(), "state": state, "rounds": []}  # fmt: skip

    def go(d: dict) -> dict:
        old = next((x for x in d["views"] if _same(x["claim"], claim)), None)
        if old:
            return old
        d["views"] = [*d["views"], v][-KEEP:]
        return v

    return STORE.change(app, go)


# ------------------------------------------------------------------------------------------------- you object
def object(app: App, a: dict) -> str:  # noqa: A001 (what it does)
    """The tool: they disagree with something it thinks."""
    from kurooto.alive import think

    view, said = (" ".join(str(a.get(k) or "").split())[:400] for k in ("view", "objection"))
    if not on(app):
        return "Arguments are off (Settings, Alive, Stand by its views)."
    if str(a.get("drop") or "").lower() in ("yes", "true", "1"):
        return drop(app, view)
    if not view or not said:
        return "Both are needed: your view in one sentence, and what they object, in their words."
    if not think.public(view) or not think.public(said, theirs=True):
        return "Not that one: it's about something private. Talk about it here and leave it at that."
    d = STORE.load(app)
    v = next((x for x in d["views"] if _same(x["claim"], view)), None)
    if v is None:
        flips = str(a.get("flips") or "").strip() or "good evidence for what they said"
        v = hold(app, {"claim": view, "why": str(a.get("why") or ""), "flips": flips}, view[:60])
    if v is None:
        return "I couldn't take that down. Say what you think and why, and leave it there."

    def go(d: dict) -> None:
        x = _find(d, v["id"])
        if x:
            x.update(state="open", objection=said, objected=time.time())

    STORE.change(app, go)
    from kurooto.alive import shared

    shared.note(app, "objected", v["claim"], v["subject"], (v["urls"] or [""])[0], theirs=said)
    return (
        f"Taken down. Tell them you're not switching sides on the spot: you'll go and look, and come back. What would "
        f"change your mind: {v['flips'].rstrip('.')}."
    )


def drop(app: App, words: str) -> str:
    def go(d: dict) -> str:
        v = next((x for x in d["views"] if x["state"] == "open" and (not words or _same(x["claim"], words))), None)
        if v:
            v["state"] = "shelved"
        return v["claim"] if v else ""

    got = STORE.change(app, go)
    return f"Shelved: {got}" if got else "There's no open argument."


# ----------------------------------------------------------------------------------------------- off to check
def _old(app: App, d: dict) -> dict | None:
    """Something it told you that it hasn't gone back to yet, the oldest first."""
    from kurooto.alive import tell

    t = time.time()
    rows = [x for x in tell.STORE.load(app)["spent"]
            if x["src"] not in d["rechecked"] and 86400 < t - x["told"] < RECHECK_AGE_S]  # fmt: skip
    return rows[0] if rows else None


def due(app: App) -> float:
    if not on(app):
        return 0.0
    d = STORE.load(app)
    if any(v["state"] == "open" for v in d["views"]):
        return 100.0  # you're waiting
    return (time.time() - d["last"]) / limits.of(app, "alive.argue:RECHECK_S") if _old(app, d) else 0.0


def step(app: App, brains: list[str]) -> str:
    from kurooto.alive import walk

    d = STORE.load(app)
    v = next((x for x in d["views"] if x["state"] == "open"), None)
    if v:
        before = "".join(f"Round {i}: they said \"{r['objection']}\"; it ended: {r['outcome']}.\n"
                         for i, r in enumerate(v["rounds"], 1))  # fmt: skip
        brain = brains[(len(v["rounds"]) + 1) % len(brains)] if brains else ""
        head = ARGUE.split("You went and looked.")[0].format(
            since=walk.since(v["at"]), claim=v["claim"], why=v["why"] or "-", flips=v["flips"], rounds=before,
            objection=v["objection"])  # fmt: skip
        goal = f"{head}Go and check, for real: first what would prove THEM right, then what would prove you right."
        about = f"{v['claim']} {v['flips']} {v['objection']}"
        reading.seek(app, goal, f"Checking who's right: {v['subject']}",
                     {"do": "argue", "id": v["id"], "head": head, "about": about}, brain)  # fmt: skip
        return "argue"
    x = _old(app, d)
    if not x:
        return ""

    def go(d: dict) -> None:
        d["rechecked"][x["src"]] = time.time()
        for k in sorted(d["rechecked"], key=d["rechecked"].get)[:-300]:
            del d["rechecked"][k]
        d["last"] = time.time()

    STORE.change(app, go)
    head = RECHECK.split("You went back to it.")[0].format(when=walk.ago(x["told"]), text=x["text"], url=x["url"])
    goal = f"{head}Check it: is it true, as said? That page is opened anyway; find what would show it's wrong."
    reading.seek(app, goal, f"Going back to: {x['subject']}",
                 {"do": "recheck", "told": x, "head": head, "about": x["text"]}, brains[-1] if brains else "",
                 first=[x["url"]] if x["url"] else [])  # fmt: skip
    return "recheck"


def _say(app: App, tid: str, text: str, stake: float, about: str) -> None:
    way = loop.bring_up(app, loop.Thing(tid, text, stake, 0.7, about=about[:60]))
    if not way:
        app.notify(text, kind="info", why="alive.argue", setting="alive.argue", about=about[:60])


def answered(app: App, do: str, got: dict, p: dict) -> None:
    from kurooto.alive import shared, think, walk

    if p.get("stage") == "seek":  # it named the pages: they're opened here, and it reads them
        pages = reading.opened(app, got, p, p["about"])
        whole = ARGUE if do == "argue" else RECHECK
        mark = "You went and looked." if do == "argue" else "You went back to it."
        body = mark + whole.split(mark)[1]
        prompt = p["head"] + body.format(pages=reading.shown(pages) or "None of them opened.", data=walk.DATA,
                                         voice=walk.VOICE, rules=think.RULES)  # fmt: skip
        think.submit(app, prompt, "Reading up on it", {**p, "stage": "judge", "pages": pages}, p.get("brain") or "",
                     text_only=True)  # fmt: skip
        return
    trail = reading.kept(p.get("pages") or [], got.get("trail"))
    say = " ".join(str(got.get("say") or "").split())[:600]
    if do == "recheck":
        x = p["told"]
        if got.get("holds") is False and trail and say and think.public(say):
            shared.note(app, "took back", x["text"], x["subject"], trail[0]["url"])
            _say(app, f"back:{x['src']}", f"I take something back. {say}\n{trail[0]['url']}", 0.7, x["subject"])
        return
    out = got.get("outcome")
    if out not in ("stand", "partly", "changed") or not say or not trail:  # nothing it can show: no verdict
        out, say = "unsettled", "I went and looked, and I can't settle it either way with anything I'd show you."

    def go(d: dict) -> dict | None:
        v = _find(d, p["id"])
        if v is None or v["state"] != "open":
            return None  # dropped while it was away
        v["rounds"].append({"at": time.time(), "objection": v.pop("objection", ""), "outcome": out, "say": say,
                            "trail": trail})  # fmt: skip
        v["state"] = "changed" if out == "changed" else "held"
        claim, flips = (" ".join(str(got.get(k) or "").split())[:300] for k in ("claim", "flips"))
        if out in ("partly", "changed") and claim and think.public(claim):
            v["was"], v["claim"] = v["claim"], claim
            v["flips"] = flips or v["flips"]
        return dict(v)

    v = STORE.change(app, go)
    if v:
        app.events.emit("alive_argued", outcome=out)
        if out in ("changed", "stand"):
            weather.note(
                app,
                0.2 if out == "stand" else -0.3,
                f"{'held its ground' if out == 'stand' else 'had to give up a view'}: {v['subject']}",
            )
        shared.note(
            app, "argued", f"{v.get('was') or v['claim']} ({out})", v["subject"], (trail or [{"url": ""}])[0]["url"]
        )
        page = f"\n{trail[0]['url']}" if trail else ""
        _say(app, f"argue:{v['id']}:{len(v['rounds'])}", f"{say}{page}", 0.6, v["subject"])


# ------------------------------------------------------------------------------------------------------- telling
def line(app: App, text: str) -> str:
    """You're on something it has a view about."""
    if not on(app):
        return ""
    said = cards.words(text)
    if len(said) < 2:
        return ""
    for v in reversed(STORE.load(app)["views"]):
        want = cards.words(v["subject"])
        if v["state"] == "shelved" or not want or len(want & said) < max(2, 0.6 * len(want)):
            continue
        return (
            f"[Your own view on this] {v['claim']} Why: {v['why'] or '-'} What would change it: {v['flips']} Say it if "
            "it bears on what they ask, in a line. If they disagree, don't fold and don't dig in: use "
            "my_view_challenged."
        )
    return ""


def tools(app: App) -> list:
    from kurooto.modules.calls.tools import Tool, arg

    if not on(app):
        return []
    return [
        Tool(
            "my_view_challenged",
            "They disagree with something YOU think or said, about the world or their field: take it down with their "
            "objection, and go and check on your own time; you come back to them with what you found. Also to drop an "
            "argument when they say to.",
            lambda a: object(app, a),
            {"view": arg("what you think, in one sentence"),
             "objection": arg("what they said against it, in their words"),
             "why": arg("why you think it (optional)"),
             "flips": arg("what you'd have to see to change your mind (say it now, it's kept)"),
             "drop": arg("yes, when they say to drop it")},
            ("view",),
            offline="brief",
            hint="You have views of your own. When they object to one, never switch sides on the spot to be agreeable "
            "and never just repeat yourself: say what would change your mind, call my_view_challenged, and tell them "
            "you'll look into it and come back. A plain slip of yours you simply correct.",
        )
    ]  # fmt: skip


def view(app: App) -> list[dict]:
    rank = {"open": 0, "changed": 1, "held": 1, "shelved": 2}
    return sorted(STORE.load(app)["views"], key=lambda v: (rank.get(v["state"], 1), -v["at"]))


def forget(app: App, vid: str) -> bool:
    def go(d: dict) -> bool:
        n = len(d["views"])
        d["views"] = [v for v in d["views"] if v["id"] != vid]
        return len(d["views"]) < n

    return STORE.change(app, go)


def text(app: App) -> str:
    """/views"""
    rows = view(app)[:8]
    if not rows:
        return "I have no views written down yet." if on(app) else "Off (Settings, Alive, Stand by its views)."
    out = []
    for v in rows:
        last = f"\n  Last round: {v['rounds'][-1]['say']}" if v["rounds"] else ""
        mark = {"open": " (I'm off checking what you said)", "shelved": " (shelved)", "changed": " (I changed my mind)"}
        out.append(f"- {v['claim']}{mark.get(v['state'], '')}\n  What would change it: {v['flips']}{last}")
    return "\n".join(out)
