"""Alive (0.11.0): reacts when something happens instead of only on a timetable, does what it says it will, and thinks
on its own time. The parts are in kurooto/alive/, each with its own switch; docs/wiki/dev/alive.md has the design."""

from __future__ import annotations

import re
import threading

from kurooto import alive, providers
from kurooto.alive import (
    argue,
    bench,
    bets,
    current,
    follow,
    hello,
    looked,
    loop,
    obsession,
    oncall,
    roam,
    shared,
    state,
    tell,
    think,
    walk,
    wants,
    watch,
)
from kurooto.core import limits
from kurooto.core.config import register_defaults
from kurooto.core.events import subscribe
from kurooto.mind import promises
from kurooto.modules.base import Command, Incoming, Intent, Module

register_defaults(
    "alive",
    {
        "level": "normal",  # how much it takes for it to speak up by itself: quiet, normal or max
        "state": True,  # one answer to where you are (asleep, at the desk, in class ...), from the senses that are on
        "events": True,  # what happens is brought up at once, the way it deserves: later, aloud, a message, a call
        "calls": True,  # ...a call among them, when it can't wait and you can act on it
        "leave_min": 0,  # minutes you need to get to an event with a place: it says when to leave (0: never)
        "restart": True,  # a request of yours that failed before it did anything is started again once
        "hello": True,  # at the desk: the one thing that matters, not a list
        "follow": True,  # "I'll check that tonight" becomes a task, and the result comes back
        "current": True,  # "that file" works wherever you say it: the desk, the phone, a call
        "character": True,  # opinions, curiosity, dry humour; feelings show in how it talks, not in messages
        "think": False,  # it follows its own questions with your AIs, day and night (this uses their limits)
        "brain": "",  # (0.16.10) the one AI all of its own time runs on, e.g. "agy" ("": your AIs, in turns)
        "think_min": 20,  # minutes at least between two steps of its thinking
        "no_limits": True,  # (0.15.0) at MAX the limits that only keep it quiet or small are lifted (core/limits.py)
        "asks": True,  # (0.15.0) while it thinks it may ask you for something it wants or needs
        "share": True,  # (0.14.1) its latest thoughts go along to every chat and call, so it can bring them up
        # (0.16.0) what it does with its own time (all of it only while alive.think is on)
        "walk": True,  # it wanders the web, from pages dealt by chance, and brings home what it liked
        "roam": True,  # (0.16.2) it wanders through your concept notes too, for what hangs together unsaid
        "roam_links": True,  # ... and draws the link itself, with its reason (/tidied has the Undo)
        "obsession": True,  # what it keeps going back to has it for weeks, until it's done with it
        "argue": True,  # it stands by its views, goes and checks when you object, and takes back what was wrong
        "bench": True,  # it builds small things that run, in a sandbox, because it doubts something or wants to see it
        "bets": True,  # it takes a side on something real with a date, and you may take the other
        "bets_call": False,  # how a bet ended may come as a call
        "looked": True,  # a run of yours that died or came out odd: it reads the code before you're back
        "weather": True,  # its own day (a lost bet, a thing that ran) colours its wording and how much it goes out
        # ... and how you get to hear of it
        "told_once": True,  # a good find is told once, wherever you are, then it's spent
        "huh": True,  # at the desk it says "Huh." and waits for your "what?"
        "been_there": True,  # you send a page it has read: it says so, and how far it got
        "shared_past": True,  # what the two of you did with a thing, with its date, when it comes up again
        "watch": True,  # it watches videos: YouTube links, Shorts, and the ones you send
        "watch_model": "",  # the Gemini model that watches ("": the newest Flash)
        "hold_on": True,  # on a call: its guess first, then it looks it up while you talk on
        "walk_with": True,  # on a call: "go on", and you wander together
        "cold_open": True,  # now and then a call you start finds it in the middle of something
    },
)


class Alive(Module):
    id = "alive"
    title = "Alive"
    description = (
        "Kurooto notices when something happens (you sit down, a class ends, a deadline moves) and picks how to bring "
        "it up: later, aloud, as a message or a call. It does what it said it would, and can think on its own time."
    )
    privacy = (
        "Where you are is worked out on this computer and never goes to an AI. Its own thinking (off until you turn it "
        "on) sends questions to your AIs and the web, never your health, money, mood or other people's details. Its "
        "latest thoughts go along with your chats and calls. The concept notes it wanders through go to your AI, never "
        "one marked private. The code of a run you gave it (kurooto watch, runlog) "
        "goes to your AI when it died, and a video you ask it to watch goes to Google."
    )
    requires = ("mind",)
    extra = True  # in no preset: on only when you pick it yourself

    def __init__(self, app):
        super().__init__(app)
        self._off: list = []

    def start(self) -> None:
        app = self.app
        if not self._off:
            promises.MADE.append(self._promised)
            promises.SPOKE.append(self._said)
            self._off = [
                subscribe(self._event),
                state.add_listener(self._moved),
                lambda: promises.MADE.remove(self._promised) if self._promised in promises.MADE else None,
                lambda: promises.SPOKE.remove(self._said) if self._said in promises.SPOKE else None,
            ]
        app.jobs.rescue = lambda job, result, steps: loop.rescue(app, job, result, steps)
        app.jobs.then_actions[follow.THEN] = lambda j, r, p: follow.done(app, j, r, p)
        app.jobs.then_actions[think.THEN] = lambda j, r, p: think.answered(app, j, r, p)
        app.jobs.then_actions[oncall.THEN] = lambda j, r, p: oncall.came_back(app, j, r, p)
        app.ask.hooks[wants.HOOK] = lambda q, a: wants.answered(app, q, a)
        app.ask.hooks[bets.HOOK] = lambda q, a: bets.side(app, q, a)
        app.ask.hooks[bets.SEND] = lambda q, a: bets.send(app, q, a)
        app.scheduler.action(follow.ACTION, lambda p: follow.run(app, p) and None)
        self.every("state", "every 1m", lambda p: self._minute(), thread=True)
        self.every("think", "every 5m", lambda p: self._think(), thread=True)

    def stop(self) -> None:
        for fn in self._off:
            fn()
        self._off = []
        self.app.jobs.rescue = None
        for name in ("state", "think"):
            self.app.scheduler.cancel(f"alive:{name}")
        super().stop()

    # ---------------------------------------------------------------------------------------- what happens
    def _mine(self, app) -> bool:
        return app is self.app

    def _minute(self) -> None:
        if alive.part_on(self.app, "state"):
            state.tick(self.app)
        loop.tick(self.app)
        tell.tick(self.app)

    def _think(self) -> None:
        if alive.part_on(self.app, "think"):
            wants.tick(self.app)
        think.tick(self.app)

    def _event(self, rec: dict) -> None:
        if alive.part_on(self.app, "state") and str(rec.get("kind") or "") in state.EVENTS:
            state.on_event(self.app, rec)
        if rec.get("kind") in ("deadline_moved", "owner_state"):  # its own thread: it may speak, or place a call
            threading.Thread(target=loop.on_event, args=(self.app, rec), name="alive-event", daemon=True).start()

    def _moved(self, app, now: str, was: str) -> None:
        if self._mine(app):
            threading.Thread(target=hello.arrived, args=(app, now, was), name="alive-hello", daemon=True).start()

    def _promised(self, app, row: dict, text: str) -> None:
        if self._mine(app):
            follow.made(app, row, text)

    def _said(self, app, text: str, where: str) -> None:
        if self._mine(app):
            tell.heard(app, text, where)

    # ------------------------------------------------------------------------------------------ on a call
    def agent_tools(self) -> list:
        """(0.16.0) For your AI in a chat: a view of its own you argue with, a video to watch."""
        return [*argue.tools(self.app), *watch.tools(self.app)]

    def call_tools(self) -> list:
        """(0.14.1) "What are you thinking about?", on a call and anywhere, from what it really thought; (0.16.0)
        looking something up while you talk on, wandering together, a view it stands by."""
        from kurooto.modules.calls.tools import Tool

        more = [*oncall.tools(self.app), *argue.tools(self.app), *watch.tools(self.app)]
        if not think.shares(self.app):
            return more
        return [
            *more,
            Tool(
                "my_thoughts",
                "What you (the assistant) have been thinking about on your own time lately: your open questions, what "
                "you found, what you made of it.",
                lambda a: think.told(self.app),
                offline="brief",
                writes=False,
                hint="For 'what are you thinking?', 'what's on your mind?' or 'what have you been up to?', tell one "
                "thing that's on your mind (above), as yourself, with what you make of it; call my_thoughts for more, "
                "or when nothing is given above. Never answer that you don't think.",
            ),
        ]

    # ------------------------------------------------------------------------------------------ asking it
    def commands(self):
        return [
            Command("where", "where Kurooto thinks you are now, and why", self._where),
            Command("alive", "how much Kurooto speaks up by itself, and what it did lately", self._cmd,
                    usage="[quiet|normal|max|limits|ai <name>]"),
            Command("thoughts", "what Kurooto has been thinking about on its own", lambda m, a: think.text(self.app)),
            Command("wants", "what Kurooto would like for itself, and what came of it",
                    lambda m, a: wants.text(self.app)),
            Command("walk", "send Kurooto out for a walk on the web, anywhere or to something", self._walk,
                    usage="[where]"),
            Command("walks", "where Kurooto has been on the web by itself, with the pages",
                    lambda m, a: walk.text(self.app)),
            Command("roam", "send Kurooto wandering through your notes, anywhere or to something", self._roam,
                    usage="[what]"),
            Command("roams", "where Kurooto has been in your notes by itself, and what it made of it",
                    lambda m, a: roam.text(self.app)),
            Command("obsession", "what Kurooto can't leave alone at the moment", lambda m, a: obsession.text(self.app)),
            Command("views", "what Kurooto thinks, and what would change its mind", lambda m, a: argue.text(self.app)),
            Command("bench", "what Kurooto is building for the fun of it", self._bench, usage="[again <how>]"),
            Command("bets", "the bets Kurooto made, with you or alone, and how they went",
                    lambda m, a: bets.text(self.app)),
            Command("looked", "runs of yours that died and what Kurooto found in the code", self._looked,
                    usage="[now|wrong]"),
        ]  # fmt: skip

    def _walk(self, msg: Incoming, arg: str) -> str:
        if not walk.on(self.app):
            return "Walks are off (Settings, Alive, Let it wander)."
        if arg and not think.public(arg, theirs=True):
            return "Not there. Pick something else."
        if think.go(self.app, " ".join(arg.split())[:120] or "anywhere you like"):
            return "On my way. I'll tell you what I find." if arg else "Out I go."
        return "I'm in the middle of something. After that."

    def _roam(self, msg: Incoming, arg: str) -> str:
        what = " ".join(arg.split())[:120]
        if not roam.on(self.app):
            return "Wandering in your notes is off (Settings, Alive, Wander in your notes)."
        if what and not think.clean(what):
            return "Not there. Pick something else."
        if not roam.finds(self.app, what):
            return f"There's nothing on {what} in your notes." if what else roam.text(self.app)
        if think.go(self.app, what, notes=True):
            return "Going in. I'll tell you what I find." if what else "In I go. /roams shows where I end up."
        return "I'm in the middle of something. After that."

    def _bench(self, msg: Incoming, arg: str) -> str:
        how = arg.strip()
        if how.lower().startswith("again"):
            return bench.again(self.app, how[5:].strip(" :,"))
        return bench.text(self.app)

    def _looked(self, msg: Incoming, arg: str) -> str:
        want = arg.strip().lower()
        return looked.now(self.app) if want == "now" else looked.wrong(self.app) if want == "wrong" else (
            looked.text(self.app)
        )  # fmt: skip

    def _where(self, msg: Incoming, arg: str) -> str:
        if not alive.part_on(self.app, "state"):
            return "That's off (Settings → Alive → Know where you are)."
        return state.line(self.app)

    def _cmd(self, msg: Incoming, arg: str) -> str:
        want = arg.strip().lower()
        if want == "limits":
            return limits.text(self.app)
        if want in ("limits on", "limits off"):
            self.app.settings.set(limits.SWITCH, want.endswith("on"))
            return "At MAX I'll lift them." if want.endswith("on") else "They're back, at MAX too."
        if want.split()[:1] == ["ai"]:
            return self._ai(want[2:].strip())
        if want in loop.choose.LEVELS:
            self.app.settings.set("alive.level", want)
            return f"Set to {name_of(want)}. {SAYS[want]}"
        if want:
            return "It's /alive quiet, /alive normal, /alive max, /alive limits or /alive ai."
        lv = loop.level(self.app)
        out = [f"{name_of(lv)}: {SAYS[lv]}"]
        out += [f"- {r['text']}\n  ({r['why']})" for r in loop.log(self.app, 5)]
        kept = loop.kept(self.app)
        if kept:
            out.append("Kept for when we next talk:")
            out += [f"- {k['text']}" for k in kept]
        return "\n".join(out)

    def _ai(self, want: str) -> str:
        """(0.16.10) /alive ai: which AI its own time runs on. /alive ai agy; /alive ai all."""
        have = providers.choices(self.app)
        if want in ("all", "any"):
            self.app.settings.set("alive.brain", "")
            return "My own time runs on your AIs again, in turns."
        if want in have:
            self.app.settings.set("alive.brain", want)
            return f"My own time runs on {have[want]} only now. When it can't, I wait; no other AI steps in."
        now = think.pinned(self.app)
        on = f"{have.get(now, now)} only" if now else "your AIs, in turns"
        return f"My own time runs on {on}. Change it with /alive ai <name>: {', '.join(have)}, or all."

    def intents(self):
        rx = re.compile(r"(?i)^\s*(?:(?:set|put|turn|go)\s+)?(?:yourself\s+|alive\s+)?(?:to|on)\s+(quiet|normal|max)"
                        r"(?:\s+mode)?[.!]?\s*$")  # fmt: skip
        return [
            Intent(
                "alive.level",
                "how much Kurooto speaks up by itself",
                lambda t: (m := rx.match(t)) and {"to": m[1].lower()},
                lambda msg, s: self._cmd(msg, s["to"]),
                examples=("go to MAX", "set yourself to quiet"),
            ),
            Intent(
                "alive.what",
                'your "what?" after Kurooto said "Huh."',
                lambda t: {"ok": 1} if tell.asked(self.app, t) else None,
                lambda msg, s: tell.what(self.app, voice=msg.via.startswith("voice")),
                questions=True,
                examples=("what?",),
            ),
            Intent(
                "alive.again",
                "the last thing Kurooto built, run again your way",
                lambda t: (m := AGAIN.match(t)) and bench.on(self.app) and {"how": m[1].strip()} or None,
                lambda msg, s: bench.again(self.app, s["how"]),
                examples=("run that again with noise",),
            ),
            Intent(
                "alive.roam",
                "send Kurooto wandering through your notes",
                lambda t: (m := ROAM.match(t)) and roam.on(self.app) and {"to": (m[1] or "").strip(" .!")} or None,
                lambda msg, s: self._roam(msg, s["to"]),
                examples=("wander through my notes", "go for a walk in my notes about chaos"),
            ),
            Intent(
                "alive.walk",
                "send Kurooto for a walk on the web",
                lambda t: (m := GO.match(t)) and walk.on(self.app) and {"to": (m[1] or "").strip(" .!")} or None,
                lambda msg, s: self._walk(msg, s["to"]),
                examples=("go for a walk", "go for a walk to Belgian tax law"),
            ),
            Intent(
                "alive.looked",
                "why your last run died, from the code",
                lambda t: (
                    (LOOK.match(t) and looked.on(self.app) and {"do": "now"})
                    or (NOT_IT.match(t) and looked.just_told(self.app) and {"do": "wrong"})
                    or None
                ),
                lambda msg, s: self._looked(msg, s["do"]),
                questions=True,
                examples=("why did my run crash?",),
            ),
        ]

    def call_brief(self) -> dict:
        out = {}
        said = current.brief(self.app)
        if said:
            out["what you two were last on"] = f'{said} ("that" may mean one of these)'
        if tell.held(self.app):
            out["something you've wanted to tell them, once"] = tell.held(self.app)["text"]
        kept = [k["text"] for k in loop.kept(self.app)[:3]] if alive.part_on(self.app, "events") else []
        if kept:
            out["kept for when you next talk"] = kept
        return out

    def page(self) -> dict:
        """GET /api/alive: the Alive page."""
        app = self.app
        r = state.current(app) if alive.part_on(app, "state") else None
        return {
            "on": app.is_on(self.id),
            "level": loop.level(app),
            "state": {**r, "label": state.LABELS[r["state"]]} if r else None,
            "senses": state.senses(app) if r else [],
            "log": loop.log(app),
            "kept": loop.kept(app),
            "promised": follow.waiting(app),
            "thoughts": think.view(app),
            "think": alive.part_on(app, "think"),
            "wants": wants.view(app)[:30],
            "walks": [w for w in walk.view(app, 30) if w.get("trail")][:12],
            "roams": [w for w in roam.view(app, 30) if w.get("trail")][:12],
            "obsession": obsession.view(app),
            "views": argue.view(app)[:20],
            "bench": bench.view(app),
            "bets": bets.view(app),
            "shared": shared.view(app)[:20],
            "looked": looked.view(app)[:8],
            "limits": {
                "on": limits.on(app),
                "switch": app.settings.get(limits.SWITCH) is not False,
                "rows": limits.rows(app),
            },  # fmt: skip
        }


HOW = r"with|without|for|at|but|slower|faster|bigger|smaller|twice|using|on"
AGAIN = re.compile(rf"(?i)^\s*(?:now )?(?:run|do|try) (?:that|it) again(?: but)? ((?:{HOW})\b.{{0,160}}?)[.!]?\s*$")
GO = re.compile(
    r"(?i)^\s*(?:kurooto,? )?go (?:out )?(?:for|on) a (?:walk|wander)"
    r"(?:\s+(?:to|through|around|about|in)\s+(.{2,120}))?[.!]?\s*$"
)
ROAM = re.compile(
    r"(?i)^\s*(?:kurooto,? )?(?:(?:go (?:out )?(?:for|on)|take) a (?:walk|wander)|(?:go )?(?:wander|roam)(?:ing)?)"
    r"(?:\s+(?:in|through|around|about))?\s+my (?:concept )?notes"
    r"(?:\s+(?:about|on|for|near|to)\s+(.{2,120}?))?[.!]?\s*$"
)
LOOK = re.compile(
    r"(?i)^\s*why did (?:my|the|that|this) (?:last )?(?:run|script|job|training|simulation) "
    r"(?:crash|die|fail|stop|break|blow up)[?.! ]*$"
)
NOT_IT = re.compile(
    r"(?i)^\s*(?:no,? )?(?:that'?s|it'?s|that is|it was|that was) "
    r"(?:not (?:it|the (?:line|problem|bug|cause))|wrong)[.! ]*$"
)
SAYS = {
    "quiet": "I only speak up for what really can't wait; the rest is kept for when we talk.",
    "normal": "I speak up for what matters, and call when it can't wait.",
    "max": "I bring up everything worth knowing as it happens, call sooner, and drop the limits that keep me quiet "
    "(/alive limits lists them).",
}


def name_of(level: str) -> str:
    return "MAX" if level == "max" else level.capitalize()
