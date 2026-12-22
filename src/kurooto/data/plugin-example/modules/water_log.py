"""Water log: /water adds a glass, /water 2 adds two, "I drank a glass of water" works too."""

from __future__ import annotations

import re

from kurooto.core.clock import now
from kurooto.core.config import register_defaults
from kurooto.core.state import jload, jsave
from kurooto.modules.base import Command, Incoming, Intent, Module
from kurooto.modules.calls.tools import Tool

register_defaults(
    "water_log",
    {
        "goal": 8,  # glasses a day you want to reach
    },
)

SAID = re.compile(r"(?i)^i (?:just )?(?:drank|had) (?:a|(?P<n>\d+)) glass(?:es)? of water[.!]?$")


class WaterLog(Module):
    id = "water_log"
    title = "Water log"
    description = "Counts the glasses of water you drink and tells you in the evening when you're short."
    privacy = "Stays on this computer."

    def start(self) -> None:
        self.every("evening", "daily 20:00", self.evening)

    # what it keeps: a JSON file of its own in Kurooto's state folder
    def _file(self):
        return self.app.paths.state / "water-log.json"

    def today(self) -> int:
        return int(jload(self._file(), {}).get(now().date().isoformat(), 0))

    def add(self, n: int) -> str:
        d = jload(self._file(), {})
        day = now().date().isoformat()
        d[day] = int(d.get(day, 0)) + n
        jsave(self._file(), d)
        return f"Logged. That's {d[day]} of {self.setting('goal')} today."

    def _water(self, msg: Incoming, arg: str) -> str:
        arg = arg.strip()
        if arg and not arg.isdigit():
            return "It's /water, or /water 2 for two glasses."
        return self.add(int(arg or 1))

    def commands(self) -> list[Command]:
        return [Command("water", "log a glass of water", self._water, usage="[how many]")]

    def intents(self) -> list[Intent]:
        def match(text: str) -> dict | None:
            m = SAID.match(text.strip())
            return {"n": int(m["n"] or 1)} if m else None

        return [
            Intent("water_log.add", "log water", match, lambda msg, s: self.add(s["n"]),
                   examples=("I drank a glass of water",))
        ]  # fmt: skip

    def agent_tools(self) -> list[Tool]:
        return [Tool("water_today", "How many glasses of water they had today, and their goal.",
                     lambda a: f"{self.today()} of {self.setting('goal')}", writes=False)]  # fmt: skip

    def evening(self, payload: dict | None = None) -> None:
        short = int(self.setting("goal")) - self.today()
        if short > 0:
            self.app.notify(f"You're {short} glasses short of your water goal today.", kind="info")
