"""Competition and Ring mode (0.12.1): two features, each with its own switch; the steps are in kurooto/arena/.
docs/wiki/dev/arena.md has the design."""

from __future__ import annotations

import re

from kurooto import arena
from kurooto.arena import compete, ring
from kurooto.core import inchat
from kurooto.core.config import register_defaults
from kurooto.modules.base import Command, Incoming, Intent, Module

register_defaults(
    "compete",
    {
        "a": "claude:sonnet@high",  # the first of the two that answer: <AI>[:<model>][@<effort>]
        "b": "agy@high",  # the second
        "judge": "claude:opus@medium",  # the one that judges them
        "judged": True,  # an AI judges too; off: only you pick
        "twice": True,  # it judges twice with the order swapped, so the first place is no advantage
        "knows_you": True,  # the two get your profile and memory, as your AI usually does
        "page": True,  # on the dashboard's Arena page
    },
)
register_defaults(
    "ring",
    {
        "seats": ["claude:sonnet@medium", "agy@medium", "claude:opus@medium"],  # 2 to 5 AIs, in the order they sit
        "chair": "claude:opus@medium",  # the one that writes the result
        "rounds": 3,  # 2 ideas and answers, 3 picks as well, 4 a second round of answers
        "ask_first": True,  # who sits and what it costs, with Go, before anything runs
        "knows_you": True,  # the panel gets your profile and memory
        "page": True,  # the Arena page on the dashboard, live
    },
)

COMPETE = re.compile(
    r"(?:have|let|make) (?:claude and (?:antigravity|agy|gemini)|(?:antigravity|agy|gemini) and claude|them|two ais) "
    r"compete (?:on|over|at|about)[: ]+(?P<q>.{8,})", re.I | re.S,
)  # fmt: skip
RING = re.compile(
    r"(?:get|ask|run|start|have) (?:a |the |an )?(?:panel|ring|agent ring)(?: of ais)?"
    r"(?: to (?:argue|discuss|debate|think))? (?:on|about|over|through)[: ]+(?P<q>.{8,})", re.I | re.S,
)  # fmt: skip


def _match(rx: re.Pattern):
    return lambda text: {"q": m["q"].strip()} if (m := rx.fullmatch(text.strip())) else None


def page(app) -> dict:
    """GET /api/arena: what each of the two has to show, None for one that's off (or off the page)."""
    has = {k: app.is_on(k) and app.settings.get(f"{k}.page") is not False for k in ("compete", "ring")}
    return {"on": any(has.values()), "compete": compete.page(app) if has["compete"] else None,
            "ring": ring.page(app) if has["ring"] else None}  # fmt: skip


def act(app, b: dict) -> str:
    """POST /api/arena: {what, q} starts one, {what, id, act} is a tap on one. Your own words and taps only."""
    what = b.get("what")
    if what not in ("compete", "ring") or not app.is_on(what):
        return "That's off: turn it on on the Features page."
    if b.get("id"):
        return {"compete": compete.pick, "ring": ring.button}[what](app, str(b["id"]), str(b.get("act") or ""))
    q = str(b.get("q") or "")
    if len(q.strip()) < 8:
        return "Write the question first."
    return compete.start(app, q) if what == "compete" else ring.start(app, q, card=False)


class Compete(Module):
    id = "compete"
    title = "Competition"
    description = (
        "The same question to two AIs, for example Claude against Antigravity. You pick the better answer without "
        "knowing whose it is, a third AI judges them too, and the score is kept."
    )
    privacy = (
        "Your question goes to both AIs and the judge you picked, with your profile and memory if you leave that on."
    )
    extra = True

    def ready(self) -> tuple[bool, str]:
        a, b = str(self.setting("a") or ""), str(self.setting("b") or "")
        if arena.ready(self.app, a) and arena.ready(self.app, b) and a != b:
            return True, ""
        return (
            False,
            "Competition needs two AIs set up here, for example Claude Code and Antigravity. Settings → AI has both.",
        )

    def start(self) -> None:
        app = self.app
        app.jobs.then_actions[compete.ANSWERED] = lambda j, r, p: compete.answered(app, j, r, p)
        app.jobs.then_actions[compete.JUDGED] = lambda j, r, p: compete.judged(app, j, r, p)
        compete.settle(app)

    def commands(self):
        return [Command("compete", "two AIs answer the same question; you and a judge pick. Alone: the score",
                        lambda m, a: compete.start(self.app, a, inchat.note(self.app, m)),
                        "/compete <question>")]  # fmt: skip

    def intents(self):
        return [Intent("compete.start", "have two AIs compete", _match(COMPETE),
                       lambda m, s: compete.start(self.app, s["q"], inchat.note(self.app, m)),
                       examples=("have Claude and Antigravity compete on: explain Itô's lemma",))]  # fmt: skip

    def callbacks(self):
        return {"cmp": lambda ref, act: compete.pick(self.app, ref, act)}


class Ring(Module):
    id = "ring"
    title = "Ring mode"
    description = (
        "A panel of three AIs argues your question out: each writes ideas, answers the others, and picks the best. You "
        "see who sits and what it costs before it starts, and get one written result."
    )
    privacy = (
        "Your question and what the panel writes go to the AIs you seated, with your profile and memory if you leave "
        "that on."
    )
    extra = True

    def ready(self) -> tuple[bool, str]:
        if len(ring.seats(self.app)) > 1:
            return True, ""
        return False, "Ring mode needs an AI set up here, such as Claude Code or Antigravity. Settings → AI has both."

    def start(self) -> None:
        app = self.app
        app.jobs.then_actions[ring.POSTED] = lambda j, r, p: ring.posted(app, j, r, p)
        app.jobs.then_actions[ring.SUMMED] = lambda j, r, p: ring.summed(app, j, r, p)
        ring.resume(app)

    def commands(self):
        def run(msg: Incoming, arg: str) -> str:
            return ring.start(self.app, arg, inchat.note(self.app, msg))

        return [Command("ring", "a panel of AIs argues a question out; stop ends it", run, "/ring <question>")]

    def intents(self):
        return [Intent("ring.start", "get a panel of AIs on a question", _match(RING),
                       lambda m, s: ring.start(self.app, s["q"], inchat.note(self.app, m)),
                       examples=("get a panel to argue about: which thesis topic to take",))]  # fmt: skip

    def callbacks(self):
        return {"ring": lambda ref, act: ring.button(self.app, ref, act)}
