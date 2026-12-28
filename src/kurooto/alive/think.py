"""Thinking on its own time: open questions it follows by itself, day and night (0.11.0, alive.think).

(0.16.0) This is also the clock for everything else it does on its own time: PARTS, each a file beside this one with
due(app) (1 or more: it's time), step(app, brains) and answered(app, do, got, payload). One step at a time, whichever
waited longest; a question it follows is what it does when none of them is due.

Up to OPEN_MAX questions are open at once. (0.14.1) They're its own: about the world, from what grabs it, with a few
nudges dealt at random by code (SPARKS) so it doesn't always land on the same ones. At most WORK_MAX of them is around
your projects and subjects, and none is about deadlines, installs or its own running. Every alive.think_min minutes,
when no request of yours runs, it takes one step on the question that waited longest: look something up, work something
out, write down what it found and what it makes of it. There's no daily cap; the queue's own rules hold it back (your
requests first, the part of each limit kept for you, battery, a pause).

    step      one request: what's known so far in, one finding out. Two steps in a row with nothing new end the thread
    check     a conclusion goes to a fresh reader (another AI when you have one) that only gets the question, the
              conclusion and the evidence, and tries to break it. Broken once, the thread goes on with the flaw; twice,
              it ends as "not settled"
    then      it's on the Thoughts page. It interrupts you only when it changes something today (alive/loop.py)
    no answer (0.14.1) a step that failed or can't be read puts its question at the back and makes the next step wait
              longer (up to REST_MAX_S); a question whose own answers can't be used MISS_MAX times in a row ends

What never goes in: health, money, mood, chat exports, other people's details. A question that looks like one is
dropped (clean()), the requests say so too, and searches may not name you.

    wish             (0.15.0) now and then it looks at itself instead: what would it like? (wants.py)

    tick(app)        a step, if it's time and nothing is in the way
    line(app, text)  "what have you been thinking about?": the last thoughts, for your AI to answer from
    on_mind(app)     (0.14.1, alive.share) the latest of them, a line each, for every chat and call
    view(app)        the Thoughts page and /thoughts
    forget(app, id)  one thought deleted
"""

from __future__ import annotations

import datetime as dt
import random
import re
import threading
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import argue, bench, bets, looked, loop, obsession, roam, walk, wants, weather
from kurooto.core import limits
from kurooto.core.integrate_ai import parse_json
from kurooto.core.state import jload, jsave
from kurooto.providers.base import Verdict

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-thoughts.json"
THEN = "alive_think"
# at MAX these are higher (core/limits.py)
OPEN_MAX = 5
IDLE_MAX = 2  # steps in a row with nothing new, then it stops
STEPS_MAX = 12  # a thread that long is wound up into a conclusion or let go
KEEP_DONE = 60
STUCK_S = 3 * 3600  # a step whose answer never came: the thread may be picked again
WORK_MAX = 1  # of the open questions, how many may be around your projects and subjects
MISS_MAX = 3  # answers in a row that couldn't be used, then the question is let go
REST_MAX_S = 6 * 3600  # the longest it waits between steps after failures (the gap doubles with each)
NOT_ITS_FAULT = (Verdict.RATE_LIMITED, Verdict.AUTH, Verdict.CANCELLED)  # says nothing about the question
SHARE_S = 14 * 86400  # a thought older than this isn't on its mind any more
TELLS = False  # it tells you when it settles a question that changes nothing today
ASKED = re.compile(
    r"(?i)\b(?:what(?:'s| is| are| have| were)? (?:you |have you )?(?:been )?(?:thinking|wondering|pondering)|"
    r"what(?:'s| is) on your mind|any(?:thing)? (?:new )?(?:thoughts|ideas)(?: lately| today)?|been thinking about|"
    r"what (?:have you|you) been up to|what(?:'s| is) (?:up|new) with you)\b"
)
# (0.14.1) places to look that nobody would pick for it: a few are dealt with each request for new questions
SPARKS = (
    "gears|bells|lichens|signal flags|knots|counterfeit money|glaciers|board games nobody plays|sewers|eels|ship logs|"
    "bridges that failed|pigments|invented languages|fog|salt|elevators|moths|maps with mistakes|deserts|umbrellas|"
    "old computers still in use|hoaxes|clocks|slime moulds|typefaces|earthquakes|canals|perfume|beetles|tuning systems|"
    "abandoned railways|ice|locks and keys|star names|fermentation|pigeons|tunnels|weights and measures|tides|"
    "forgeries|crows|paper|volcanoes|codes nobody has broken|roundabouts|deep-sea cables|rust|puppets|caves|traffic|"
    "whale song|the calendar|mushrooms|sand|lost cities|vending machines|spider silk|thunder|dictionaries|dust|"
    "islands that vanished|escalators|honey|parasites|wheels|shadows|moss|cartographers' feuds|the moon|sirens|glass"
).split("|")
RULES = (
    "Never think, search or write about their health, money, mood or relationships, or about any other person's "
    "private details, and don't open notes about those or chat exports. A search never contains their name, school, "
    "address or anything else that points at them."
)
ASK = """This is your own time. Nobody asked you for anything. You want {n} new thing{s} to wonder about over the next \
days, one step at a time, for no better reason than that you can't leave {it} alone.

If you can reach the web, look around before you choose: follow a link or two from wherever a nudge takes you.
Nudges, dealt at random so you go somewhere you wouldn't have gone (use one, twist one or ignore them): {sparks}. \
Today is {day}.

{work}

Already followed or ended (don't repeat or rephrase):
{past}

Pick what really grabs you: something odd, something that shouldn't work and does, two things with no business being \
connected, a story that's still going on, something everybody repeats that may be wrong. The test: you'd bring it up \
with a friend, unasked, because it's too good to keep. Never a task, a tip or a how-to, and never about installing \
things, deadlines, files, schedules or how you run. Specific enough that a few steps can get somewhere. {rules}

Answer with ONE JSON object and nothing else: {{"questions": [{{"q": "the question, one sentence", \
"from": "curiosity|project", "why": "what grabbed you about it, one short sentence, in your own words"}}]}}"""
WORK = """At most one of them may be around their work (from: "project"), and only if something in it honestly makes \
you wonder: an idea in that field, never a chore of theirs. What they work on:
{ground}"""
NO_WORK = "None of them about their work this time: you already have one of those."
STEP = """You're following something on your own time, because you wanted to: {q}
What grabbed you: {why}

What you found so far:
{found}
{made}
Take exactly ONE next step: look one thing up, check one thing against a source, or work one thing out. Prefer what \
could prove your current idea wrong; if a side door is more interesting than the question, take it. {rules}

Answer with ONE JSON object and nothing else: {{"found": "what this step showed, at most three sentences, with the \
source's address if there is one", "take": "what you make of it so far, one plain sentence, the way you'd say it to a \
friend", "new": true or false (does it add anything to the list above?), "done": true or false (can the question be \
settled now?), "conclusion": "only when done: the answer in at most three sentences", "today": "only if it changes \
something they should do today: what, in one sentence; else empty"{want}}}"""
CHECK = """Someone concluded this. You're a fresh reader: try to break it.

Question: {q}
Conclusion: {conclusion}
What it rests on:
{found}

Look for a wrong step, a source that doesn't say that, a simpler explanation, a case it fails in; check the key claim \
yourself if you can. {rules}

Answer with ONE JSON object and nothing else: {{"holds": true or false, "flaw": "when it doesn't hold: the strongest \
reason, one sentence", "sure": 0.0 to 1.0}}"""
PARTS = {  # what else takes a turn: the part -> what its steps are called
    walk: ("walk", "read", "chew"),
    roam: ("roam", "note", "mull"),
    obsession: ("dig", "verdict"),
    argue: ("argue", "recheck"),
    bench: ("bench",),
    bets: ("bet", "settle"),
    looked: ("look", "break"),
}
_lock = threading.RLock()


# ------------------------------------------------------------------------------------------------- the store
def _load(app: App) -> dict:
    d = jload(app.paths.state / FILE, {})
    d = d if isinstance(d, dict) else {}
    rest = {k: d[k] for k in ("busy", "last", "asked", "fails", "own", "sent") if k in d}
    return {"open": d.get("open") or [], "done": d.get("done") or [], **rest}


def _change(app: App, fn):
    with _lock:
        d = _load(app)
        out = fn(d)
        d["done"] = d["done"][-KEEP_DONE:]
        jsave(app.paths.state / FILE, d)
        return out


def clean(text: str) -> bool:
    """Nothing about health, money, mood or passwords in it (the rules Kurooto's memory and Brain's console use)."""
    from kurooto.mind.console import private
    from kurooto.modules.remember import sensitive

    t = str(text or "")
    return bool(t.strip()) and not sensitive(t) and not private(t) and not FEEL.search(t)


def public(text: str, theirs: bool = False) -> bool:
    """For what came off public pages, or where you send it: money and health are subjects there like any other
    (Belgian tax law, how a hospital was built). Only about you they stay out. theirs: the words are yours."""
    t = str(text or "")
    return bool(t.strip()) and (clean(t) or not (MINE if theirs else YOU).search(t))


YOU = re.compile(r"(?i)\b(?:you|your|yours|yourself)\b")
MINE = re.compile(r"(?i)\b(?:i|i'm|i've|me|my|mine|myself|we|our|us)\b")
FEEL = re.compile(
    r"(?i)\b(?:mood|depress\w*|anxi\w*|lonel\w*|girlfriend|boyfriend|breakup|therap\w*|whatsapp|diets?|calories?|"
    r"symptoms?|doctors?|medication|injur\w*|pregnan\w*)\b"
)


# --------------------------------------------------------------------------------------------- what to think on
def ground(app: App) -> str:
    """What a question around your work may come from: names of projects and subjects ("" without any). A line that
    looks private is left out. What's due and what went wrong here stay out: they made chores, not questions."""
    out: list[str] = []

    def add(head: str, items) -> None:
        items = [str(i).strip()[:90] for i in items if clean(str(i))]
        if items:
            out.append(f"- {head}: {'; '.join(items[:12])}")

    def tried(fn):
        try:
            return fn()
        except Exception:
            return []

    from kurooto.core import projectspace

    add("their projects", tried(lambda: [p["title"] for p in projectspace.projects(app).values()]))
    if app.modules.get("subjects") is not None and app.is_on("subjects"):
        add("their courses", tried(lambda: [s.get("name") for s in app.settings.get("subjects.list") or []]))
    return "\n".join(out)


def _work(d: dict) -> int:
    """How many open questions are around your work ("surprise": from before 0.14.1)."""
    return sum(t.get("from") in ("project", "surprise") for t in d["open"])


# ------------------------------------------------------------------------------------------------------ steps
def pinned(app: App) -> str:
    """(0.16.10, alive.brain) The one AI all of its own time runs on, or "" for your AIs in turns."""
    return str(app.settings.get("alive.brain") or "").strip()


def brains(app: App) -> list[str]:
    """The AIs it may think with: the one you picked for it (alive.brain), else your main one, and the other agent
    program set up (Claude Code, Antigravity)."""
    if pinned(app):
        return [pinned(app)]
    from kurooto import providers
    from kurooto.providers import fallback

    main = str(app.settings.get("brain.main") or "")
    out = [main] if main else []
    try:
        programs = set(providers.agent_programs(app))
        out += [b.id for b in fallback.candidates(app, {main}) if b.id in programs]
    except Exception:
        pass
    return [b for b in out if not fallback.cooling(app, b)] or out[:1]


def submit(app: App, prompt: str, title: str, payload: dict, brain: str = "", text_only=False) -> str:
    only = pinned(app)  # (0.16.10) also for the next page of a walk begun on another AI; and no other stands in
    brain = only or brain
    jid = app.jobs.submit(
        prompt, title=title[:80], quiet=True, background=True, then=THEN, then_payload=payload, why="alive.think",
        **({"brain": brain} if brain else {}), **({"alone": True} if only else {}),
        **({"text_only": text_only} if text_only else {}),
    )  # fmt: skip
    _change(app, lambda d: d.update(busy={"job": jid, "at": time.time(), "id": payload.get("id")}, last=time.time()))
    return jid


def _found(t: dict) -> str:
    return (
        "\n".join(f"{i}. {s['found']}" for i, s in enumerate(t["steps"], 1)) or "Nothing yet: this is the first step."
    )


def busy(app: App) -> str:
    """Why it isn't thinking right now, or ""."""
    if not alive.part_on(app, "think"):
        return "it's off"
    if app.power.current != "normal":
        return "on battery" if app.power.current == "saver" else "Kurooto is paused"
    d = _load(app)
    if busy_with(app):
        return "a step is under way"
    if any(j.lane == "you" for j in app.jobs.active()):
        return "a request of yours goes first"
    gap, fails = max(5, int(app.settings.get("alive.think_min") or 20)) * 60, int(d.get("fails") or 0)
    if fails:  # (0.14.1) no usable answer lately: it waits longer each time instead of asking again and again
        gap = max(gap, min(gap * 2 ** min(fails, 10), REST_MAX_S))
    if time.time() - float(d.get("last") or 0) < gap:
        return "its last step got no usable answer, so it's waiting a while" if fails else "it took a step a moment ago"
    return ""


def tick(app: App) -> str:
    """One step, when it may. Returns what it did ("ask", "step", "check") or ""."""
    if busy(app):
        return ""
    _change(app, _tidy)
    d = _load(app)
    ais = brains(app)
    if d.get("sent"):  # (0.16.0) you sent it somewhere
        _change(app, lambda x: x.pop("sent", None))
        part, what = (roam, d["sent"][1]) if isinstance(d["sent"], list) else (walk, d["sent"])
        return part.step(app, ais, str(what))
    # a conclusion is checked at once; one whose check got no answer waits its turn like any other question
    t = next((x for x in d["open"] if x.get("conclusion") and not x.get("held")), None)
    room = limits.of(app, "alive.think:OPEN_MAX") - len(d["open"])
    if (
        t is None
        and not walk.on(app)
        and (not d["open"] or (room >= 2 and time.time() - float(d.get("asked") or 0) > 6 * 3600))
    ):  # (0.16.0) with walks on, its questions come from where it's been
        n = min(room, 3)
        past = [x["q"] for x in [*d["open"], *d["done"][-30:]]]
        about = ground(app) if _work(d) < WORK_MAX and n > 1 else ""
        day = dt.date.today()
        prompt = ASK.format(n=n, s="" if n == 1 else "s", it="it" if n == 1 else "them", rules=RULES,
                            sparks=", ".join(random.sample(SPARKS, 4)), day=f"{day.day} {day:%B}",
                            work=WORK.format(ground=about) if about else NO_WORK if _work(d) else "",
                            past="\n".join(f"- {q}" for q in past) or "- none")  # fmt: skip
        submit(app, prompt, "Looking for something to think about", {"do": "ask"})
        _change(app, lambda x: x.update(asked=time.time()))
        return "ask"
    if t is None:
        did = _own(app, ais)
        if did:
            return did
    if t is None and wants.due(app):  # (0.15.0) a look at itself: what would it like to have, or be able to do?
        submit(app, wants.prompt(app), "Wondering what it would like for itself", {"do": "wish"})
        return "wish"
    if t is None and not d["open"]:
        return ""
    t = t or min(d["open"], key=lambda x: float(x.get("at") or 0))
    if t.get("conclusion"):
        other = next((b for b in ais if b != t.get("brain")), "") if not t.get("held") else ""
        prompt = CHECK.format(q=t["q"], conclusion=t["conclusion"], found=_found(t), rules=RULES)
        submit(app, prompt, f"Checking a thought: {t['q']}", {"do": "check", "id": t["id"]}, other)
        return "check"
    brain = ais[len(t["steps"]) % len(ais)] if ais else ""  # the AIs take turns on a thread
    prompt = STEP.format(q=t["q"], why=t.get("why") or "-", found=_found(t), rules=RULES,
                         want=wants.in_step(app), made=wants.made(app))  # fmt: skip
    submit(app, prompt, f"Thinking: {t['q']}", {"do": "step", "id": t["id"], "brain": brain}, brain)
    return "step"


def _own(app: App, ais: list[str]) -> str:
    """(0.16.0) A walk, a dig, an argument, the bench, a bet: the one that's most overdue, if any is."""
    parts = list(PARTS)
    for late, i in sorted(((part.due(app), i) for i, part in enumerate(parts)), reverse=True):
        if late < 1:
            break
        try:
            did = parts[i].step(app, ais)
        except Exception as e:  # one part in trouble never stops the others
            app.events.emit("alive_failed", error=f"{parts[i].__name__.split('.')[-1]}: {type(e).__name__}"[:60])
            continue
        if did:
            return did
    return ""


def go(app: App, what: str, notes: bool = False) -> bool:
    """(0.16.0) You send it on a walk, now if nothing's under way, else as its next step. notes: (0.16.2) into your
    notes instead of the web."""
    if busy_with(app):
        _change(app, lambda d: d.update(sent=["notes", what] if notes else what))
        return False
    return bool((roam if notes else walk).step(app, brains(app), what))


def busy_with(app: App) -> bool:
    b = _load(app).get("busy") or {}
    return bool(b) and time.time() - float(b.get("at") or 0) < STUCK_S


def add(app: App, q: str, why: str, src: str, found: str = "") -> bool:
    """(0.16.0) A question that came out of a walk or a dig, to follow like its others. found: (0.16.2) what it starts
    from, as its first step."""
    most = limits.of(app, "alive.think:OPEN_MAX")
    return bool(_change(app, lambda d: _add(d, [{"q": q, "why": why, "from": src, "found": found}], most)))


def _tidy(d: dict) -> None:
    """Before a step: one whose answer never came is over, and (0.14.1, once) the chores picked before its questions
    were its own go, if it hadn't started on them."""
    b = d.pop("busy", None)
    if b:
        _missed(d, str(b.get("id") or ""), False)
    if not d.get("own"):
        d["own"] = True
        for t in [x for x in d["open"] if x.get("from") in ("project", "surprise") and not x["steps"]]:
            _end(d, t, "stopped")


# --------------------------------------------------------------------------------------------------- answers
def _spawn(fn, *a) -> None:  # tests put a direct call in its place
    threading.Thread(target=fn, args=a, name="alive-answer", daemon=True).start()


def _part_answered(app: App, part, do: str, got: dict, p: dict, job: str) -> None:
    try:
        part.answered(app, do, got, p)
    except Exception as e:
        app.events.emit("alive_failed", error=f"{do}: {type(e).__name__}"[:60])
    finally:  # free again, unless its answer started the next request
        _change(app, lambda d: d.pop("busy", None) if (d.get("busy") or {}).get("job") == job else None)


def answered(app: App, job, result, p: dict) -> None:
    """A step's answer came (or failed): write it down and end what's over."""
    got = parse_json(result.text) if result.ok else None
    do = p.get("do")
    part = next((m for m, does in PARTS.items() if do in does), None)
    if part is not None and isinstance(got, dict):  # opens pages again or runs a program: not on the queue's thread
        _change(app, lambda d: d.pop("fails", None))
        _spawn(_part_answered, app, part, str(do), got, p, job.id)
        return
    _change(app, lambda d: d.pop("busy", None))
    if part is not None and hasattr(part, "failed"):
        part.failed(app, str(do), p)
    if got is None:
        app.events.emit("alive_think_failed", do=str(do), verdict=str(result.verdict))
        _change(app, lambda d: _missed(d, str(p.get("id") or ""), result.verdict not in NOT_ITS_FAULT))
        return
    _change(app, lambda d: d.pop("fails", None))
    if do == "ask":
        most = limits.of(app, "alive.think:OPEN_MAX")
        if not _change(app, lambda d: _add(d, got.get("questions") or [], most)):
            _change(app, lambda d: _missed(d, "", False))  # nothing it may keep: the next try waits longer
    elif do == "step":
        most = limits.of(app, "alive.think:STEPS_MAX"), limits.of(app, "alive.think:IDLE_MAX")
        _change(app, lambda d: _step(d, str(p.get("id")), got, str(p.get("brain") or ""), *most))
        if got.get("want"):
            d = _load(app)
            q = next((x["q"] for x in [*d["open"], *d["done"]] if x["id"] == p.get("id")), "")
            wants.heard(app, got, by=q)
    elif do == "wish":
        wants.heard(app, got)
    elif do == "check":
        t = _change(app, lambda d: _checked(d, str(p.get("id")), got))
        if t is not None and t.get("state") == "settled":
            text = f"I've been thinking about this: {t['q']} {t['conclusion']} {t.get('today') or ''}".strip()
            if t.get("today"):
                loop.bring_up(app, loop.Thing(f"thought:{t['id']}", text, 0.7, 0.7, about=t["q"][:60]))
            elif limits.of(app, "alive.think:TELLS"):  # (0.15.0) at MAX one it settled is worth telling by itself
                loop.bring_up(app, loop.Thing(f"thought:{t['id']}", text, 0.5, 0.45, about=t["q"][:60]))


def _missed(d: dict, tid: str, its_fault: bool) -> None:
    """No usable answer: the next step waits longer and this question goes to the back. One whose own answers can't be
    used MISS_MAX times in a row ends; a limit, a sign-in or a cancel isn't counted against it."""
    d["fails"] = int(d.get("fails") or 0) + 1
    t = next((x for x in d["open"] if x["id"] == tid), None)
    if t is None:
        return
    t.update(at=time.time(), held=True, miss=int(t.get("miss") or 0) + its_fault)
    if t["miss"] >= MISS_MAX:
        if t.get("conclusion"):
            t["flaw"] = "No other reader managed to check it."
        _end(d, t, "open question" if t.get("conclusion") else "stopped")


def _add(d: dict, qs: list, most: int = OPEN_MAX) -> int:
    """The new questions kept: how many."""
    have, n = {_norm(x["q"]) for x in [*d["open"], *d["done"]]}, len(d["open"])
    for q in qs if isinstance(qs, list) else []:
        if not isinstance(q, dict) or len(d["open"]) >= most:
            continue
        text, why = str(q.get("q") or "").strip()[:300], str(q.get("why") or "").strip()[:200]
        if _norm(text) in have or not clean(text) or (why and not clean(why)):
            continue
        src = q["from"] if q.get("from") in ("project", "walk", "notes") else "curiosity"
        found = str(q.get("found") or "").strip()[:700]
        if src == "project" and _work(d) >= WORK_MAX:
            continue
        have.add(_norm(text))
        d["open"].append({"id": uuid.uuid4().hex[:8], "q": text, "why": why, "from": src, "born": time.time(),
                          "at": 0, "steps": [{"at": time.time(), "found": found}] if clean(found) else [],
                          "idle": 0, "broken": 0})  # fmt: skip
    return len(d["open"]) - n


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _end(d: dict, t: dict, state: str) -> dict:
    t.update(state=state, ended=time.time())
    d["open"] = [x for x in d["open"] if x["id"] != t["id"]]
    d["done"].append(t)
    return t


def _step(d: dict, tid: str, got: dict, brain: str, steps: int = STEPS_MAX, idle: int = IDLE_MAX) -> None:
    t = next((x for x in d["open"] if x["id"] == tid), None)
    if t is None:
        return
    found = str(got.get("found") or "").strip()[:700]
    new = bool(got.get("new")) and clean(found)
    t["at"], t["brain"] = time.time(), brain
    _heard(t)
    take = str(got.get("take") or "").strip()[:300]
    if clean(take):
        t["take"] = take
    t["idle"] = 0 if new else t["idle"] + 1
    if new:
        t["steps"].append({"at": t["at"], "found": found, "brain": brain})
    end = str(got.get("conclusion") or "").strip()[:700]
    if got.get("done") and clean(end) and t["steps"]:
        today = str(got.get("today") or "").strip()[:200]
        t.update(conclusion=end, today=today if clean(today) else "")
    elif t["idle"] >= idle or len(t["steps"]) >= steps:
        _end(d, t, "stopped")


def _heard(t: dict) -> None:
    t.pop("held", None)
    t.pop("miss", None)


def _checked(d: dict, tid: str, got: dict) -> dict | None:
    t = next((x for x in d["open"] if x["id"] == tid), None)
    if t is None:
        return None
    _heard(t)
    flaw = str(got.get("flaw") or "").strip()[:300]
    if got.get("holds"):
        return _end(d, t, "settled")
    t["broken"] += 1
    if t["broken"] >= 2:
        t["flaw"] = flaw
        return _end(d, t, "open question")
    t["steps"].append({"at": time.time(), "found": f"A fresh reader found a flaw in “{t.pop('conclusion')}”: {flaw}"})
    t["today"], t["at"] = "", time.time()
    return t


# --------------------------------------------------------------------------------------------------- telling
def line(app: App, text: str) -> str:
    """For "what have you been thinking about?": what it really thought, so the answer isn't made up."""
    if not alive.part_on(app, "think") or not ASKED.search(text or ""):
        return ""
    d = _load(app)
    rows = [f"- {x}" for x in [*obsession.on_mind(app), *walk.on_mind(app), *roam.on_mind(app)]]
    rows += [f"- {t['q']} You concluded: {t['conclusion']}" for t in d["done"][-4:] if t["state"] == "settled"]
    rows += [
        f"- still open: {t['q']} So far: {t['steps'][-1]['found'] if t['steps'] else 'only the question'}"
        for t in d["open"]
    ]
    if not rows:
        return "[What you've been thinking about] Nothing yet: say so plainly, and don't make anything up."
    return (
        "[What you've been thinking about, on your own time] Pick the one or two they'd care about most and tell them "
        "like a person would, with what you make of it:\n" + "\n".join(rows)
    )


def shares(app: App) -> bool:
    """(0.14.1) Its thoughts go along to chats and calls: alive.share, and it thinks or has thought."""
    return alive.part_on(app, "share") and (
        alive.part_on(app, "think")
        or bool(_recent(app, _load(app)))
        or bool(walk.on_mind(app, 1) or roam.on_mind(app, 1))
    )


def _recent(app: App, d: dict) -> list[dict]:
    """What's on its mind, newest first: questions it took a step on, and answers it came to."""
    rows = [t for t in d["open"] if t["steps"]] + [t for t in d["done"] if t["state"] == "settled"]
    share_s = limits.of(app, "alive.think:SHARE_S")
    rows = [t for t in rows if time.time() - _when(t) < share_s]
    return sorted(rows, key=_when, reverse=True)


def _when(t: dict) -> float:
    return float(t.get("ended") or t.get("at") or 0)


def on_mind(app: App, n: int = 3) -> list[str]:
    """The latest thoughts in its own words, a line each; [] with nothing to tell or alive.share off."""
    if not shares(app):
        return []
    d, out = _load(app), []
    for t in _recent(app, d)[:n]:
        ended = t.get("state") == "settled"
        say = t["conclusion"] if ended else t.get("take") or t["steps"][-1]["found"]
        out.append(f"{t['q']} {'You settled it' if ended else 'So far'}: {say[:260]}")
    been = [*obsession.on_mind(app), *walk.on_mind(app, max(1, n - 1)), *roam.on_mind(app, max(1, n - 2)),
            *bench.on_mind(app), *bets.on_mind(app)]  # fmt: skip
    if not out and not been and d["open"]:
        out = [f"{t['q']} You only just picked this up: nothing found yet." for t in d["open"][-1:]]
    want = wants.line(app)
    return [*been, *out, want] if want else [*been, *out]


def mind_text(app: App, lane: str = "you") -> str:
    """What's on its mind, for the instructions of a chat with you (providers/context.py). "" when there's nothing."""
    rows = on_mind(app) if lane == "you" else []
    if not rows:
        return ""
    from kurooto.alive import tell

    once = " ".join(x for x in (tell.on_mind(app), weather.line(app)) if x)
    return (f"{once} " if once else "") + (
        "On your mind lately, from your own time (this really happened; never add to it): "
        + " | ".join(rows)
        + " It's yours. Asked what you're thinking or what you've been up to, tell one of these like a person would, "
        "with what you make of it. Otherwise bring one up in a sentence when it truly fits or the talk is idle, never "
        "in the way of what they asked, and not again once you've told them."
    )


def told(app: App) -> str:
    """The tool my_thoughts: what it says when asked what it's thinking, on a call or anywhere."""
    rows = on_mind(app, 5)
    if rows:
        return (
            "What you've really been thinking about, on your own time:\n"
            + "\n".join(f"- {r}" for r in rows)
            + "\nPick the one you like best and tell it like a person would, with what you make of it. Add nothing."
        )
    if alive.part_on(app, "think"):
        return "Nothing yet: you haven't had a quiet moment. Say that in your own way; don't make anything up."
    return "Thinking on your own time is off (Settings, Alive, Let it think). Say so in your own way."


def view(app: App) -> dict:
    d = _load(app)
    return {"open": d["open"], "done": list(reversed(d["done"])), "idle": busy(app)}


def forget(app: App, tid: str) -> bool:
    def go(d: dict) -> bool:
        n = len(d["open"]) + len(d["done"])
        d["open"] = [x for x in d["open"] if x["id"] != tid]
        d["done"] = [x for x in d["done"] if x["id"] != tid]
        return len(d["open"]) + len(d["done"]) < n

    return _change(app, go)


def text(app: App) -> str:
    """/thoughts"""
    v = view(app)
    if not v["open"] and not v["done"]:
        return "Nothing yet. I start on a question when no request of yours is running."
    out = []
    if v["open"]:
        out.append("Still thinking about:\n" + "\n".join(f"- {t['q']} ({len(t['steps'])} steps)" for t in v["open"]))
    for t in v["done"][:5]:
        day = dt.datetime.fromtimestamp(float(t["ended"]))
        end = t.get("conclusion") if t["state"] == "settled" else f"({t['state']})"
        out.append(f"{t['q']}\n{end} ({day.day} {day:%b})")
    return "\n\n".join(out)
