"""Project threads (0.13.0): the feature over kurooto/crew. A project gets a main chat and threads, an overview, and an
agent if you want one; an Agent chat works across all of them.

    /thread <task>                    a thread in this chat's project (or the Agent chat's, in no project)
    /thread in <project>: <task>
    /thread every monday 9:00 <task>  one that runs on a schedule
    /thread stop | done | open <thread>
    /thread, /thread list <project>   the overview (/threads is core/threads.py: what you're in the middle of)
/project convert | back | agent | threads are in modules/projects.py; docs/wiki/dev/threads.md has the design."""

from __future__ import annotations

import re

from kurooto import crew
from kurooto.core import projectspace
from kurooto.crew import ALL, agent, convert, threads, view
from kurooto.modules.base import Answer, Command, Incoming, Intent, Module
from kurooto.modules.calls.tools import Tool, arg

NAME = r"(?:my |the )?(?P<name>[\w .'’&-]{2,60}?)(?: project)?"
SAY = re.compile(r"(?is)^(?:please )?(?:start|open|make|begin) (?:a |another )?(?:new )?thread (?:in|on|for) " + NAME
                 + r"\s*(?:[:,]|\bto\b|\babout\b)\s*(?P<task>\S.{3,})$")  # fmt: skip
IN = re.compile(r"(?is)^in " + NAME + r"\s*:\s*(?P<task>\S.*)$")


class Threads(Module):
    id = "threads"
    title = "Project threads"
    description = (
        "A project gets a main chat and threads: separate chats that each work on one thing at the same time. You see "
        "which wait for you, and a project can have an agent that looks after it."
    )
    privacy = (
        "Threads go to the AI you use, with the project's instructions and files, as its chats do. The project's agent "
        "sends nothing outside; what a thread wants to change waits for your tap."
    )
    requires = ("calls",)
    extra = True  # in no preset: it uses more of your AI's limits

    def __init__(self, app):
        super().__init__(app)
        self._watch = lambda job, result, info: threads.finished(app, job, result, info)

    def ready(self) -> tuple[bool, str]:
        calls = self.app.modules.get("calls")
        if calls is not None and self.app.is_on("calls") and not calls.sessions.on():
            return False, "Threads are separate chats: turn those on first (Settings: calls.chat_sessions)."
        return True, ""

    def start(self) -> None:
        app = self.app
        if self._watch not in app.jobs.watchers:
            app.jobs.watchers.append(self._watch)
        app.jobs.then_actions[agent.LOOKED] = lambda j, r, p: agent.looked(app, j, r, p)
        app.scheduler.action("threads.every", lambda p: threads.scheduled(app, p or {}))
        for slug in [ALL, *crew.spaces(app)]:
            for r in crew.load(app, slug)["every"]:
                threads._schedule(app, slug, r)
        self.every("agent", "every 10m", lambda p: agent.tick(app), thread=True)
        if crew.active(app, ALL):
            threads.main(app, ALL)
        app.modules["calls"].sessions.push()

    def stop(self) -> None:
        if self._watch in self.app.jobs.watchers:
            self.app.jobs.watchers.remove(self._watch)
        super().stop()

    # ------------------------------------------------------------------------------------------------- commands
    def commands(self):
        return [
            Command("thread", "a project's threads: see them, start one (a separate chat that works on one thing)",
                    self._thread,
                    "/thread; /thread <task>; /thread in <project>: <task>; /thread every monday 9:00 <task>; "
                    "/thread stop | done | open <thread>; /thread list <project>"),
        ]  # fmt: skip

    def _here(self, msg: Incoming) -> str:
        """The project this chat is in, or the Agent chat's space."""
        sid = str(getattr(msg, "session", "") or "")
        chat = self.app.modules.get("chat")
        slug = chat._project_of(msg, "" if sid == "main" else sid)[0] if chat is not None else ""
        return slug

    def _thread(self, msg: Incoming, arg_: str) -> str:
        app, text = self.app, arg_.strip()
        if not crew.on(app):
            return convert.NEEDS
        slug = self._here(msg)
        if m := IN.match(text):
            rec = projectspace.find(app, m["name"])
            if rec is None:
                return f"There's no project called {m['name']}. /project lists them."
            slug, text = rec["slug"], m["task"].strip()
        first, _, rest = text.partition(" ")
        word = first.lower()
        if not text or word == "list":
            return self._list(msg, rest)
        if not crew.active(app, slug):
            if slug == ALL:
                return "Say which project: /thread in <project>: <task>. (The Agent chat is off: threads.everything.)"
            return f"{crew.title(app, slug)} has no threads yet: /project convert {crew.title(app, slug)}."
        if word == "every":
            try:
                return threads.every(app, slug, rest)
            except ValueError as e:
                return str(e).replace("/every", "/thread every")
        if word in ("stop", "done", "open") and (rest or crew.where(app, str(msg.session or ""))):
            sid = threads.find(app, slug, rest) if rest else str(msg.session)
            if not sid or sid == crew.load(app, slug)["main"]:
                return "Which thread? /thread lists them; a title or its first letters will do."
            return {"stop": threads.stop, "done": threads.done,
                    "open": lambda a, s, t: threads.done(a, s, t, False)}[word](app, slug, sid)  # fmt: skip
        return threads.start(app, slug, text)[1]

    def _list(self, msg: Incoming, arg_: str):
        app = self.app
        if not crew.on(app):
            return convert.NEEDS
        slug = self._here(msg)
        if arg_.strip():
            rec = projectspace.find(app, arg_)
            if rec is None:
                return f"There's no project called {arg_.strip()}. /project lists them."
            slug = rec["slug"]
        if slug != ALL and not crew.active(app, slug):
            return f"{crew.title(app, slug)} has no threads yet: /project convert {crew.title(app, slug)}."
        text, buttons = view.text(app, slug)
        if slug == ALL:
            text += "\n\n" + view.everything(app)
        return Answer(text, buttons) if buttons else text

    def intents(self):
        def match(t: str):
            m = SAY.match(t.strip())
            rec = projectspace.find(self.app, m["name"]) if m and crew.on(self.app) else None
            return {"slug": rec["slug"], "task": m["task"].strip()} if rec else None

        def go(msg, s):
            if msg.via == "voice" and self.setting("voice") is False:
                return "Starting threads by voice is off (Settings: threads.voice)."
            return threads.start(self.app, s["slug"], s["task"])[1]

        return [Intent("threads.start", "start a thread in one of your projects", match, go,
                       examples=("start a thread in thesis: check the references",))]  # fmt: skip

    def callbacks(self):
        def card(ref: str, act: str) -> str:
            return threads.button(self.app, ref, act)

        def conv(ref: str, act: str) -> str:
            if act != "go":
                return "Left as it is."
            return convert.every(self.app) if ref == "*" else convert.do(self.app, ref)

        def sched(ref: str, act: str) -> str:
            for slug in [ALL, *crew.spaces(self.app)]:
                if any(r["id"] == ref for r in crew.load(self.app, slug)["every"]):
                    return threads.unschedule(self.app, slug, ref)
            return "That isn't on the schedule."

        return {"ptr": card, "ptc": conv, "pte": sched}

    # -------------------------------------------------------------------------------------------------- by voice
    def call_tools(self):
        if self.setting("voice") is False or not crew.on(self.app):
            return []
        names = [crew.title(self.app, s) for s in crew.spaces(self.app)]
        if not names:
            return []
        return [
            Tool("start_thread", "Start a thread in one of their projects: work that goes on by itself while you talk. "
                 f"Projects: {', '.join(names[:12])}.", self._tool_start,
                 {"project": arg("the project's name"), "task": arg("the whole task, in full")}, ("project", "task"),
                 offline="queue"),
            Tool("threads_now", "What the threads of their projects are at: what waits for them, what's done.",
                 lambda a: view.everything(self.app), {}, (), writes=False),
        ]  # fmt: skip

    def _tool_start(self, a: dict) -> str:
        rec = projectspace.find(self.app, str(a.get("project") or ""))
        if rec is None:
            return "There's no project with that name."
        return threads.start(self.app, rec["slug"], str(a.get("task") or ""))[1]
