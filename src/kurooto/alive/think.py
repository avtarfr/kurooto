"""Thinking on its own time: open questions it follows by itself, day and night (0.11.0, alive.think).

Up to OPEN_MAX questions are open at once. They come from what surprised it, your projects and subjects, and plain
curiosity. Every alive.think_min minutes, when no request of yours runs, it takes one step on the question that waited
longest: look something up, work something out, write down what it found. There's no daily cap; the queue's own rules
hold it back (your requests first, the part of each limit kept for you, battery, a pause).

    step      one request: what's known so far in, one finding out. Two steps in a row with nothing new end the thread
    check     a conclusion goes to a fresh reader (another AI when you have one) that only gets the question, the
              conclusion and the evidence, and tries to break it. Broken once, the thread goes on with the flaw; twice,
              it ends as "not settled"
    then      it's on the Thoughts page. It interrupts you only when it changes something today (alive/loop.py)

What never goes in: health, money, mood, chat exports, other people's details. A question that looks like one is
dropped (clean()), the requests say so too, and searches may not name you.

    tick(app)        a step, if it's time and nothing is in the way
    line(app, text)  "what have you been thinking about?": the last thoughts, for your AI to answer from
    view(app)        the Thoughts page and /thoughts
    forget(app, id)  one thought deleted
"""

from __future__ import annotations

import datetime as dt
import re
import threading
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import loop
from kurooto.core.integrate_ai import parse_json
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "alive-thoughts.json"
THEN = "alive_think"
OPEN_MAX = 5
IDLE_MAX = 2  # steps in a row with nothing new, then it stops
STEPS_MAX = 12  # a thread that long is wound up into a conclusion or let go
KEEP_DONE = 60
STUCK_S = 3 * 3600  # a step whose answer never came: the thread may be picked again
ASKED = re.compile(
    r"(?i)\b(?:what(?:'s| is| are| have| were)? (?:you |have you )?(?:been )?(?:thinking|wondering|pondering)|"
    r"what(?:'s| is) on your mind|any(?:thing)? (?:new )?(?:thoughts|ideas)(?: lately| today)?|been thinking about)\b"
)
RULES = (
    "Never think, search or write about their health, money, mood or relationships, or about any other person's "
    "private details, and don't open notes about those or chat exports. A search never contains their name, school, "
    "address or anything else that points at them."
)
ASK = """You think on your own time. You need {n} new question{s} worth following by yourself over the next days, \
one step at a time, with the web and their notes.

What there is to go on:
{ground}

Already followed or ended (don't repeat or rephrase):
{past}

Pick ones where an answer would really be worth having: something that surprised you, something a project of theirs \
hangs on, or something you're curious about for its own sake (at most one of those). Specific enough to be settled. \
{rules}

Answer with ONE JSON object and nothing else: {{"questions": [{{"q": "the question, one sentence", \
"from": "surprise|project|curiosity", "why": "why it's worth it, one short sentence"}}]}}"""
STEP = """You're following a question on your own time: {q}
Why: {why}

What you found so far:
{found}

Take exactly ONE next step: look one thing up, check one thing against a source, or work one thing out. Prefer what \
could prove your current idea wrong. {rules}

Answer with ONE JSON object and nothing else: {{"found": "what this step showed, at most three sentences, with the \
source's address if there is one", "new": true or false (does it add anything to the list above?), "done": true or \
false (can the question be settled now?), "conclusion": "only when done: the answer in at most three sentences", \
"today": "only if it changes something they should do today: what, in one sentence; else empty"}}"""
CHECK = """Someone concluded this. You're a fresh reader: try to break it.

Question: {q}
Conclusion: {conclusion}
What it rests on:
{found}

Look for a wrong step, a source that doesn't say that, a simpler explanation, a case it fails in; check the key claim \
yourself if you can. {rules}

Answer with ONE JSON object and nothing else: {{"holds": true or false, "flaw": "when it doesn't hold: the strongest \
reason, one sentence", "sure": 0.0 to 1.0}}"""
_lock = threading.RLock()


# ------------------------------------------------------------------------------------------------- the store
def _load(app: App) -> dict:
    d = jload(app.paths.state / FILE, {})
    d = d if isinstance(d, dict) else {}
    rest = {k: d[k] for k in ("busy", "last", "asked") if k in d}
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


FEEL = re.compile(
    r"(?i)\b(?:mood|depress\w*|anxi\w*|lonel\w*|girlfriend|boyfriend|breakup|therap\w*|whatsapp|diets?|calories?|"
    r"symptoms?|doctors?|medication|injur\w*|pregnan\w*)\b"
)


# --------------------------------------------------------------------------------------------- what to think on
def ground(app: App) -> str:
    """What a new question may come from: names of projects and subjects, titles of what's due, what surprised it.
    A line that looks private is left out."""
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
    subj = app.modules.get("subjects")
    if subj is not None and app.is_on("subjects"):
        add("their courses", tried(lambda: [s.get("name") for s in (app.settings.get("subjects.list") or {}).values()]))
    dl = app.modules.get("deadlines")
    if dl is not None and app.is_on("deadlines"):
        add("due soon", tried(lambda: [it["title"] for _i, it, _h in dl.upcoming(336)]))
    add("what surprised you lately", tried(lambda: surprises(app)))
    return "\n".join(out) or "- nothing in particular: follow your own curiosity"


def surprises(app: App) -> list[str]:
    """Things that went differently than expected, from the event log, in plain words."""
    said = {
        "deadline_moved": "a deadline's date changed at its source",
        "job_again": "a request failed and had to be started again",
    }
    seen: dict[str, int] = {}
    for e in app.events.tail(3000, set(said)):
        seen[e["kind"]] = seen.get(e["kind"], 0) + 1
    return [f"{said[k]} ({n} times)" for k, n in seen.items()]


# ------------------------------------------------------------------------------------------------------ steps
def _brains(app: App) -> list[str]:
    """The AIs it may think with: your main one, and the other agent program set up (Claude Code, Antigravity)."""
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


def _submit(app: App, prompt: str, title: str, payload: dict, brain: str = "") -> str:
    jid = app.jobs.submit(
        prompt, title=title[:80], quiet=True, background=True, then=THEN, then_payload=payload, why="alive.think",
        **({"brain": brain} if brain else {}),
    )  # fmt: skip
    _change(app, lambda d: d.update(busy={"job": jid, "at": time.time()}, last=time.time()))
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
    b = d.get("busy") or {}
    if b and time.time() - float(b.get("at") or 0) < STUCK_S:
        return "a step is under way"
    if any(j.lane == "you" for j in app.jobs.active()):
        return "a request of yours goes first"
    gap = max(5, int(app.settings.get("alive.think_min") or 20)) * 60
    if time.time() - float(d.get("last") or 0) < gap:
        return "it took a step a moment ago"
    return ""


def tick(app: App) -> str:
    """One step, when it may. Returns what it did ("ask", "step", "check") or ""."""
    if busy(app):
        return ""
    d = _load(app)
    brains = _brains(app)
    t = next((x for x in d["open"] if x.get("conclusion")), None)
    if t is not None:
        other = next((b for b in brains if b != t.get("brain")), "")
        prompt = CHECK.format(q=t["q"], conclusion=t["conclusion"], found=_found(t), rules=RULES)
        _submit(app, prompt, f"Checking a thought: {t['q']}", {"do": "check", "id": t["id"]}, other)
        return "check"
    room = OPEN_MAX - len(d["open"])
    if not d["open"] or (room >= 2 and time.time() - float(d.get("asked") or 0) > 6 * 3600):
        n = min(room, 3)
        past = [x["q"] for x in [*d["open"], *d["done"][-30:]]]
        prompt = ASK.format(n=n, s="" if n == 1 else "s", ground=ground(app), rules=RULES,
                            past="\n".join(f"- {q}" for q in past) or "- none")  # fmt: skip
        _submit(app, prompt, "Looking for something to think about", {"do": "ask"})
        _change(app, lambda x: x.update(asked=time.time()))
        return "ask"
    t = min(d["open"], key=lambda x: float(x.get("at") or 0))
    brain = brains[len(t["steps"]) % len(brains)] if brains else ""  # the AIs take turns on a thread
    prompt = STEP.format(q=t["q"], why=t.get("why") or "-", found=_found(t), rules=RULES)
    _submit(app, prompt, f"Thinking: {t['q']}", {"do": "step", "id": t["id"], "brain": brain}, brain)
    return "step"


# --------------------------------------------------------------------------------------------------- answers
def answered(app: App, job, result, p: dict) -> None:
    """A step's answer came (or failed): write it down and end what's over."""
    _change(app, lambda d: d.pop("busy", None))
    got = parse_json(result.text) if result.ok else None
    if got is None:
        app.events.emit("alive_think_failed", do=str(p.get("do")), verdict=str(result.verdict))
        return
    do = p.get("do")
    if do == "ask":
        _change(app, lambda d: _add(d, got.get("questions") or []))
    elif do == "step":
        _change(app, lambda d: _step(d, str(p.get("id")), got, str(p.get("brain") or "")))
    elif do == "check":
        t = _change(app, lambda d: _checked(d, str(p.get("id")), got))
        if t is not None and t.get("state") == "settled" and t.get("today"):
            text = f"I've been thinking about this: {t['q']} {t['conclusion']} {t['today']}"
            loop.bring_up(app, loop.Thing(f"thought:{t['id']}", text, 0.7, 0.7, about=t["q"][:60]))


def _add(d: dict, qs: list) -> None:
    have = {_norm(x["q"]) for x in [*d["open"], *d["done"]]}
    for q in qs:
        if not isinstance(q, dict) or len(d["open"]) >= OPEN_MAX:
            continue
        text, why = str(q.get("q") or "").strip()[:300], str(q.get("why") or "").strip()[:200]
        if _norm(text) in have or not clean(text) or (why and not clean(why)):
            continue
        src = q.get("from") if q.get("from") in ("surprise", "project", "curiosity") else "curiosity"
        have.add(_norm(text))
        d["open"].append({"id": uuid.uuid4().hex[:8], "q": text, "why": why, "from": src, "born": time.time(),
                          "at": 0, "steps": [], "idle": 0, "broken": 0})  # fmt: skip


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _end(d: dict, t: dict, state: str) -> dict:
    t.update(state=state, ended=time.time())
    d["open"] = [x for x in d["open"] if x["id"] != t["id"]]
    d["done"].append(t)
    return t


def _step(d: dict, tid: str, got: dict, brain: str) -> None:
    t = next((x for x in d["open"] if x["id"] == tid), None)
    if t is None:
        return
    found = str(got.get("found") or "").strip()[:700]
    new = bool(got.get("new")) and clean(found)
    t["at"], t["brain"] = time.time(), brain
    t["idle"] = 0 if new else t["idle"] + 1
    if new:
        t["steps"].append({"at": t["at"], "found": found, "brain": brain})
    end = str(got.get("conclusion") or "").strip()[:700]
    if got.get("done") and clean(end) and t["steps"]:
        today = str(got.get("today") or "").strip()[:200]
        t.update(conclusion=end, today=today if clean(today) else "")
    elif t["idle"] >= IDLE_MAX or len(t["steps"]) >= STEPS_MAX:
        _end(d, t, "stopped")


def _checked(d: dict, tid: str, got: dict) -> dict | None:
    t = next((x for x in d["open"] if x["id"] == tid), None)
    if t is None:
        return None
    flaw = str(got.get("flaw") or "").strip()[:300]
    if got.get("holds"):
        return _end(d, t, "settled")
    t["broken"] += 1
    if t["broken"] >= 2:
        t["flaw"] = flaw
        return _end(d, t, "open question")
    t["steps"].append({"at": time.time(), "found": f"A fresh reader found a flaw in “{t.pop('conclusion')}”: {flaw}"})
    t["today"] = ""
    return t


# --------------------------------------------------------------------------------------------------- telling
def line(app: App, text: str) -> str:
    """For "what have you been thinking about?": what it really thought, so the answer isn't made up."""
    if not alive.part_on(app, "think") or not ASKED.search(text or ""):
        return ""
    d = _load(app)
    rows = [f"- {t['q']} You concluded: {t['conclusion']}" for t in d["done"][-4:] if t["state"] == "settled"]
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
