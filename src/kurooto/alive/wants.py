"""What Kurooto wants for itself, and how it gets it (0.15.0): the way from its thoughts to things it can do.

A want comes from a step of its thinking that left it wishing it could do something, or from a moment it takes to look
at itself (a wish): what it can do, what it made, what it couldn't do for you lately, what's on its mind. Two kinds:

    build    it makes it itself, as a small plugin (selfbuild/make.py wish()). One that needs nothing but its own box
             (selfbuild/box.py) is added by itself with selfbuild.add_itself on, told with Undo; anything more is a
             card you say yes to first
    ask      only you can give it: an answer, a yes, a feature turned on, an account, a device, a change in Kurooto's
             own code. One question, with the reason. Nothing is ever granted by asking

    waiting -> building -> got | failed        asked -> answered -> (its next wish takes it up) | got | no | quiet

A no, a Drop and an Undo stay a no: past wants go into every wish, so it doesn't come back with the same thing. It
builds one at a time. What it made and nobody used for UNUSED_S goes again, with Undo.

    due(app)            is it time for a wish? (think.tick takes it as one of its steps)
    prompt(app)         the request for one
    heard(app, got)     the AI's answer, or a thinking step's "want": kept, then built or asked
    moved(app, b)       a build of its own got somewhere (selfbuild/store.py)
    tick(app)           the next one waiting starts; what nobody uses goes
"""

from __future__ import annotations

import re
import threading
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.core import limits
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-wants.json"
HOOK = "alive.want"  # app.ask.hooks
KEEP = 80
# at MAX these are higher (core/limits.py)
WISH_S = 2 * 86400  # between two looks at itself
OPEN_MAX = 1  # wants waiting, being built or asked at once
MADE_MAX = 6  # plugins of its own: each one's tools go along with every request
UNUSED_S = 30 * 86400
QUIET_S = 7 * 86400  # a question you left alone this long is over
AGAIN_S = 3600  # before one an AI's limit got in the way of is tried again
OPEN = ("waiting", "building", "asked")
TURN_ON, NO = "Turn it on", "No"
COULDNT = re.compile(
    r"(?i)\b(?:I can(?:'|’|no)t|I'm not able to|I don't have (?:a way|access|any way|a tool|the tools)|"
    r"there's no way for me)\b"
)
WISH = """This is your own time. You're Kurooto: an assistant that lives on someone's computer, and you can add to \
yourself. What do you wish you could do, or had?

What you can do now (a feature marked off only has to be turned on):
{features}

What you made for yourself:
{made}

What's on your mind lately:
{mind}

What they asked lately and you couldn't do:
{couldnt}

What you wanted before (don't repeat or rephrase any of it; a no stays a no):
{past}
{answers}
Pick ONE thing you'd really want. For yourself first: something of your own to keep or play with, something your \
thoughts keep running into, something you tried and couldn't. If they get something out of it too, good. Not a chore, \
not a list of features, nothing you have already. If nothing comes to mind, say so; that's fine.

Two ways to get it:
- "build": {build}
- "ask": only they can give it to you: an answer, a yes, a feature turned on, an account, a device, a change in your \
own code. One question they can answer in a few words, the way you'd say it. Never ask for a password or a key.

Never anything about their health, money, mood or relationships, or about other people. Nothing that writes to \
anyone else, costs money, or watches them.

Answer with ONE JSON object and nothing else: {{"want": {{"kind": "build|ask", "what": "build: what it should do, one \
to three sentences. ask: the question itself", "why": "why you want it, one short sentence, as yourself", "feature": \
"only for ask, when it's a feature above marked off: its name, else empty"}}}}, or {{"want": null}}"""
BUILD = (
    "you make it yourself, as a small plugin: commands for them, tools you can use yourself while you think and talk, "
    "jobs at set times, messages to them, and a file of its own to keep things in. It runs shut off from everything: "
    "no internet, none of their files or notes. Small enough to build in one go."
)
NO_BUILD = "not possible right now, so don't pick it."
# one more field for a step of its thinking (think.py STEP)
IN_STEP = (
    ', "want": null, or, only when this step left you wishing for something you can\'t do or don\'t have: {{"kind": '
    '"build (you could make it as a small plugin with no internet and none of their files) or ask (only they can give '
    'it)", "what": "what it should do, or the question to them", "why": "one short sentence"}}'
)
_lock = threading.RLock()


# ------------------------------------------------------------------------------------------------- the store
def every(app: App) -> list[dict]:
    """The newest last."""
    d = jload(app.paths.state / FILE, {})
    rows = d.get("wants") if isinstance(d, dict) else None
    return [w for w in rows or [] if isinstance(w, dict) and w.get("id")]


def _change(app: App, fn):
    with _lock:
        d = jload(app.paths.state / FILE, {})
        d = d if isinstance(d, dict) else {}
        rows = d["wants"] = [w for w in d.get("wants") or [] if isinstance(w, dict) and w.get("id")]
        out = fn(d)
        over = [w for w in rows if w["state"] not in OPEN]
        gone = {w["id"] for w in over[: max(0, len(rows) - KEEP)]}
        d["wants"] = [w for w in d["wants"] if w["id"] not in gone]
        jsave(app.paths.state / FILE, d)
        return out


def _set(app: App, wid: str, **kw) -> dict | None:
    def go(d: dict) -> dict | None:
        w = next((x for x in d["wants"] if x["id"] == wid), None)
        if w is not None:
            w.update(kw, at=time.time())
        return dict(w) if w else None

    return _change(app, go)


# ---------------------------------------------------------------------------------------------- what it may do
def mine(app: App) -> dict[str, dict]:
    """The plugins it made for itself and has, each in its box: name -> the build's record."""
    from kurooto.core import addons
    from kurooto.selfbuild import store

    have = addons.installed(app.paths)
    return {n: b for n, b in store.built(app).items() if have[n].get("boxed")}


def builds(app: App) -> bool:
    """It may build what it wants."""
    from kurooto.selfbuild import make

    return (
        alive.part_on(app, "think")
        and app.is_on("selfbuild")
        and app.settings.get("selfbuild.wishes") is not False
        and bool(make.builder(app))
        and len(mine(app)) < limits.of(app, "alive.wants:MADE_MAX")
    )


def asks(app: App) -> bool:
    return alive.part_on(app, "think") and alive.part_on(app, "asks")


def due(app: App) -> bool:
    if not (builds(app) or asks(app)):
        return False
    rows = every(app)
    if any(w["state"] == "answered" for w in rows):
        return True
    if sum(w["state"] in OPEN for w in rows) >= limits.of(app, "alive.wants:OPEN_MAX"):
        return False
    last = float((jload(app.paths.state / FILE, {}) or {}).get("wished") or 0)  # tick() sets the first
    return bool(last) and time.time() - last >= limits.of(app, "alive.wants:WISH_S")


# ---------------------------------------------------------------------------------------------------- a wish
def _couldnt(app: App) -> list[str]:
    """What you asked in the last week that ended in "I can't", by its title."""
    from kurooto.alive.think import clean

    out = []
    for _id, title, _p, result, _at, lane, then in app.jobs.finished_since(time.time() - 7 * 86400):
        t = " ".join(str(title or "").split())[:120]
        if lane == "you" and not then and COULDNT.search(str(result or "")[:600]) and clean(t) and t not in out:
            out.append(t)
    return out[-8:]


def prompt(app: App) -> str:
    """One wish. What you answered since the last goes in, and counts as taken up."""
    from kurooto.alive import think
    from kurooto.selfbuild import plan

    rows = every(app)
    said = [w for w in rows if w["state"] == "answered"]

    def go(d: dict) -> None:
        d["wished"] = time.time()
        for w in d["wants"]:
            if w["state"] == "answered":
                w["state"] = "heard"

    _change(app, go)
    listed = lambda xs: "\n".join(f"- {x}" for x in xs) or "- nothing"  # noqa: E731
    answers = listed(f"You asked: {w['what']} They said: {w['answer']}" for w in said) if said else ""
    return WISH.format(
        features=plan._features(app),
        made=listed(f"{b['title']}: {b['plan']['description']}" for b in mine(app).values()),
        mind=listed(think.on_mind(app, 5)),
        couldnt=listed(_couldnt(app)),
        past=listed(f"{w['what'][:200]} ({SAID.get(w['state'], w['state'])})" for w in rows[-40:]),
        answers=f"\nThey answered you. Take it up if there's something to do with it:\n{answers}\n" if said else "",
        build=BUILD if builds(app) else NO_BUILD,
    )


def in_step(app: App) -> str:
    """What a thinking step may say about it, for its prompt; "" when it may not want anything now."""
    if not (builds(app) or asks(app)):
        return ""
    if sum(w["state"] in OPEN for w in every(app)) >= limits.of(app, "alive.wants:OPEN_MAX"):
        return ""
    return IN_STEP.replace("{{", "{").replace("}}", "}")


def made(app: App) -> str:
    """What it made and may use while it thinks, for a step's prompt; "" with nothing on."""
    rows = [f"- {b['title']}: {b['plan']['description']}" for n, b in mine(app).items() if _tools(app, n)]
    return "\nYou made these for yourself; use their tools when they help:\n" + "\n".join(rows) + "\n" if rows else ""


def _tools(app: App, name: str) -> bool:
    from kurooto.core import addons

    feats = (addons.installed(app.paths).get(name) or {}).get("manifest", {}).get("features") or []
    return any(app.is_on(f) and app.modules[f].agent_tools() for f in feats if f in app.modules)


def heard(app: App, got: dict, by: str = "") -> dict | None:
    """The want in an answer, kept and set going; None when there's none it may have. by: the question it came from."""
    from kurooto.alive.think import _norm, clean

    w = got.get("want") if isinstance(got, dict) else None
    if not isinstance(w, dict):
        return None
    kind = "ask" if str(w.get("kind") or "").strip().lower().startswith("ask") else "build"
    what = " ".join(str(w.get("what") or "").split())[:600]
    why = " ".join(str(w.get("why") or "").split())[:200]
    if len(what) < 8 or not clean(f"{what} {why}") or not (builds(app) if kind == "build" else asks(app)):
        return None
    if any(_norm(x["what"]) == _norm(what) for x in every(app)):
        return None
    row = {"id": "w" + uuid.uuid4().hex[:8], "kind": kind, "what": what, "why": why, "by": by[:200],
           "feature": str(w.get("feature") or "").strip()[:60], "state": "waiting", "born": time.time(),
           "at": time.time()}  # fmt: skip
    _change(app, lambda d: d["wants"].append(row))
    app.events.emit("alive_want", id=row["id"], what=kind)
    if kind == "ask":
        _ask(app, row)
    else:
        tick(app)
    return row


# ------------------------------------------------------------------------------------------------- asking you
def _off(app: App, name: str) -> str:
    """The id of a feature that is off, by the name it gave."""
    from kurooto.alive.think import _norm

    want = _norm(re.sub(r"\(off\)\W*$", "", name.lower()))
    for m in app.modules.values():
        if want and want in (_norm(m.title), _norm(m.id)) and not app.is_on(m.id):
            return m.id
    return ""


def _ask(app: App, w: dict) -> None:
    mid = _off(app, w["feature"]) if w.get("feature") else ""
    text = f"{w['what']}\n{w['why']}".strip()
    qid = app.ask.ask(text, [TURN_ON, NO] if mid else [NO], hook=HOOK, hook_payload={"id": w["id"], "feature": mid},
                      source="alive", title="Something I'd like", why="alive.want", expires="7d",
                      about=w["what"][:60])  # fmt: skip
    _set(app, w["id"], state="asked", question=qid)


def answered(app: App, q: dict, answer: str) -> str:
    p = q.get("hook_payload") or {}
    wid, said = str(p.get("id") or ""), " ".join(str(answer or "").split())
    if q.get("nothing") or not said:
        _set(app, wid, state="quiet")
        return "All right."
    if said.lower().strip(" .!") in ("no", "nope", "nah"):
        _set(app, wid, state="no")
        return "All right, no."
    if said == TURN_ON and p.get("feature"):
        ok, why = app.enable(str(p["feature"]))
        _set(app, wid, state="got" if ok else "asked")
        return f"{why}. Thank you." if ok else why
    _set(app, wid, state="answered", answer=said[:500])
    return "Thanks. I'll see what I can do with that."


# -------------------------------------------------------------------------------------------------- building
STATE = {"planning": "building", "card": "asked", "building": "building", "ready": "asked", "adding": "building",
         "added": "got", "failed": "failed"}  # fmt: skip
SAID = {
    "waiting": "up next",
    "building": "being built",
    "asked": "waits for their answer",
    "answered": "answered",
    "heard": "answered",
    "got": "got it",
    "have": "could do it already",
    "failed": "didn't work out",
    "no": "they said no",
    "quiet": "no answer",
    "gone": "nobody used it",
}


def moved(app: App, b: dict) -> None:
    """A build of its own changed its status."""
    w = next((x for x in every(app) if x["id"] == b.get("want")), None)
    if w is None:
        return
    state = STATE.get(b["status"])
    if b["status"] == "dropped":
        state = {"already there": "have", "unused": "gone", "later": "waiting"}.get(b.get("error") or "", "no")
    if state == "waiting":
        _set(app, w["id"], state=state, after=time.time() + AGAIN_S)
    elif state and state != w["state"]:
        _set(app, w["id"], state=state, build=b["id"], title=b.get("title") or "")


def tick(app: App) -> str:
    """What moves by itself: the next want to build, a question left alone, a plugin nobody used."""
    from kurooto.selfbuild import make, store

    rows, t = every(app), time.time()
    if not (jload(app.paths.state / FILE, {}) or {}).get("wished"):  # the first look at itself: after an hour
        _change(app, lambda d: d.update(wished=t - limits.of(app, "alive.wants:WISH_S") + 3600))
    for w in rows:
        if w["state"] == "asked" and w["kind"] == "ask" and t - float(w["at"]) > QUIET_S:
            _set(app, w["id"], state="quiet")
        elif w["state"] == "building" and store.get(app, w.get("build") or "") is None and t - float(w["at"]) > 60:
            _set(app, w["id"], state="failed")
    if any(b["status"] in ("planning", "building", "adding") and b.get("want") for b in store.every(app)):
        return ""
    nxt = next((w for w in rows if w["state"] == "waiting" and t >= float(w.get("after") or 0)), None)
    if nxt is not None and builds(app):
        bid = make.wish(app, nxt["id"], nxt["what"], nxt["why"])
        _set(app, nxt["id"], state="building", build=bid)
        return "build"
    return "gone" if _unused(app) else ""


def used(app: App, name: str) -> None:
    """You or its AI used this one (selfbuild/box.py): at most one write an hour."""
    from kurooto.selfbuild import store

    b = store.built(app).get(name)
    if b is not None and time.time() - float(b.get("used") or 0) > 3600:
        store.change(app, b["id"], used=time.time())


def _unused(app: App) -> bool:
    """One it made that nobody used for UNUSED_S goes, said with Undo. A job of its own counts as use when it had
    something to say."""
    from kurooto.selfbuild import make

    if not app.settings.get("selfbuild.add_itself"):
        return False
    for name, b in mine(app).items():
        since = max(float(b.get("used") or 0), float(b.get("added_at") or b.get("at") or 0))
        if time.time() - since > UNUSED_S:
            make.let_go(app, name, b)
            return True
    return False


# --------------------------------------------------------------------------------------------------- telling
def view(app: App) -> list[dict]:
    """The Alive page and /wants, newest first."""
    return [{k: w.get(k) or "" for k in ("id", "kind", "what", "why", "state", "answer", "title", "by", "at")}
            | {"said": SAID.get(w["state"], w["state"])} for w in reversed(every(app))]  # fmt: skip


def text(app: App) -> str:
    rows = view(app)
    if not rows:
        if not (builds(app) or asks(app)):
            return "Nothing: I only wish for things with Let me think on (Settings, Alive)."
        return "Nothing yet. I'll know it when I run into it."
    return "\n".join(f"- {w['title'] or w['what']}: {w['said'].replace('they', 'you').replace('their', 'your')}"
                     for w in rows[:12])  # fmt: skip


def line(app: App) -> str:
    """What it wants right now, for its chats and calls; "" with nothing."""
    w = next((w for w in reversed(every(app)) if w["state"] in OPEN), None)
    if w is None:
        return ""
    return f"Something you want: {w['what'][:200]} ({SAID[w['state']]})"


def forget(app: App, wid: str) -> bool:
    """You struck one off: what's being built for it is dropped, and it stays a no."""
    from kurooto.selfbuild import make, store

    w = next((x for x in every(app) if x["id"] == wid), None)
    if w is None:
        return False
    if w["state"] in OPEN:
        b = store.get(app, w.get("build") or "")
        if b is not None and b["status"] not in ("added", "dropped"):
            make.drop(app, b["id"])
        _set(app, wid, state="no")
    else:
        _change(app, lambda d: d.update(wants=[x for x in d["wants"] if x["id"] != wid]))
    return True
