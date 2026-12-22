"""Alive (0.11.0): reacts when something happens instead of only on a timetable, does what it says it will, and thinks
on its own time. The parts are in kurooto/alive/, each with its own switch; docs/wiki/dev/alive.md has the design."""

from __future__ import annotations

import threading

from kurooto import alive
from kurooto.alive import current, follow, hello, loop, state, think, wants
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
        "think_min": 20,  # minutes at least between two steps of its thinking
        "no_limits": True,  # (0.15.0) at MAX the limits that only keep it quiet or small are lifted (core/limits.py)
        "asks": True,  # (0.15.0) while it thinks it may ask you for something it wants or needs
        "share": True,  # (0.14.1) its latest thoughts go along to every chat and call, so it can bring them up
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
        "latest thoughts go along with your chats and calls."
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
            self._off = [
                subscribe(self._event),
                state.add_listener(self._moved),
                lambda: promises.MADE.remove(self._promised) if self._promised in promises.MADE else None,
            ]
        app.jobs.rescue = lambda job, result, steps: loop.rescue(app, job, result, steps)
        app.jobs.then_actions[follow.THEN] = lambda j, r, p: follow.done(app, j, r, p)
        app.jobs.then_actions[think.THEN] = lambda j, r, p: think.answered(app, j, r, p)
        app.ask.hooks[wants.HOOK] = lambda q, a: wants.answered(app, q, a)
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

    # ------------------------------------------------------------------------------------------ on a call
    def call_tools(self) -> list:
        """(0.14.1) "What are you thinking about?", on a call and anywhere, from what it really thought."""
        from kurooto.modules.calls.tools import Tool

        if not think.shares(self.app):
            return []
        return [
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
            )
        ]

    # ------------------------------------------------------------------------------------------ asking it
    def commands(self):
        return [
            Command("where", "where Kurooto thinks you are now, and why", self._where),
            Command("alive", "how much Kurooto speaks up by itself, and what it did lately", self._cmd,
                    usage="[quiet|normal|max|limits]"),
            Command("thoughts", "what Kurooto has been thinking about on its own", lambda m, a: think.text(self.app)),
            Command("wants", "what Kurooto would like for itself, and what came of it",
                    lambda m, a: wants.text(self.app)),
        ]  # fmt: skip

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
        if want in loop.choose.LEVELS:
            self.app.settings.set("alive.level", want)
            return f"Set to {name_of(want)}. {SAYS[want]}"
        if want:
            return "It's /alive quiet, /alive normal, /alive max or /alive limits."
        lv = loop.level(self.app)
        out = [f"{name_of(lv)}: {SAYS[lv]}"]
        out += [f"- {r['text']}\n  ({r['why']})" for r in loop.log(self.app, 5)]
        kept = loop.kept(self.app)
        if kept:
            out.append("Kept for when we next talk:")
            out += [f"- {k['text']}" for k in kept]
        return "\n".join(out)

    def intents(self):
        import re

        rx = re.compile(r"(?i)^\s*(?:(?:set|put|turn|go)\s+)?(?:yourself\s+|alive\s+)?(?:to|on)\s+(quiet|normal|max)"
                        r"(?:\s+mode)?[.!]?\s*$")  # fmt: skip
        return [
            Intent(
                "alive.level",
                "how much Kurooto speaks up by itself",
                lambda t: (m := rx.match(t)) and {"to": m[1].lower()},
                lambda msg, s: self._cmd(msg, s["to"]),
                examples=("go to MAX", "set yourself to quiet"),
            )
        ]

    def call_brief(self) -> dict:
        out = {}
        said = current.brief(self.app)
        if said:
            out["what you two were last on"] = f'{said} ("that" may mean one of these)'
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
            "limits": {
                "on": limits.on(app),
                "switch": app.settings.get(limits.SWITCH) is not False,
                "rows": limits.rows(app),
            },  # fmt: skip
        }


SAYS = {
    "quiet": "I only speak up for what really can't wait; the rest is kept for when we talk.",
    "normal": "I speak up for what matters, and call when it can't wait.",
    "max": "I bring up everything worth knowing as it happens, call sooner, and drop the limits that keep me quiet "
    "(/alive limits lists them).",
}


def name_of(level: str) -> str:
    return "MAX" if level == "max" else level.capitalize()
