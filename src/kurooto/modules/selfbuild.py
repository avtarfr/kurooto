"""Build plugins (0.12.0): "build X into yourself" becomes a plugin of yours, written by your AI, tried in a sandbox and
kept in a repository of its own. The steps are in kurooto/selfbuild/; docs/wiki/dev/selfbuild.md has the design."""

from __future__ import annotations

import re
import time

from kurooto.core.config import register_defaults
from kurooto.core.events import subscribe
from kurooto.modules.base import Command, Incoming, Intent, Module
from kurooto.modules.calls.tools import Tool, arg
from kurooto.selfbuild import make, store

register_defaults(
    "selfbuild",
    {
        "folder": "",  # where your plugins' repositories are; "" is my-plugins in Kurooto's data folder
        "github": True,  # Add also pushes it to your GitHub (private unless you picked public), when gh is signed in
        "repo_name": "kurooto-{name}",  # what its repository there is called; {name} is the plugin's
        "switch_off": True,  # a plugin made here that keeps failing is switched off, and you're offered a fix
        "wishes": True,  # (0.15.0) what it wants for itself while it thinks (Alive) may become a plugin of its own
        "add_itself": False,  # ...added without a tap, when it needs nothing but its sandbox (on at Alive's MAX)
    },
)

FAILS, WINDOW_S = 3, 3600  # this many failures within an hour: it's broken
ASKED = (
    re.compile(r"(?is)^(?:please\s+|can you\s+|could you\s+)?(?:build|add|put|make)\s+(?P<what>.+?)\s+(?:in)?to\s+"
               r"your\s?self\b(?P<rest>.*)$"),
    re.compile(r"(?is)^(?:please\s+|can you\s+|could you\s+)?(?:build|make|write)\s+(?:me\s+|yourself\s+)?a\s+"
               r"(?:new\s+)?plug-?in\s+(?:that\s+|which\s+|to\s+|for\s+)(?P<what>.+?)(?P<rest>)$"),
    re.compile(r"(?is)^(?:please\s+)?teach yourself\s+(?:how\s+)?(?:to\s+)?(?P<what>.+?)(?P<rest>)$"),
)  # fmt: skip
REPO = re.compile(r"(?i)[,;]?\s*(?:and\s+)?(?:put it\s+)?(?:in(?:to)?|as|with)\s+a\s+(?P<kind>private|public)\s+"
                  r"repo(?:sitory)?(?:\s+and\s+add\s+it(?:\s+in)?)?")  # fmt: skip
ALSO = re.compile(r"(?is)^(?:please\s+)?(?:make|have|let)\s+(?P<name>.+?)\s+(?:also|now)\s+(?P<what>.+)$")


def asked(text: str) -> dict | None:
    """{"what", "public"} when it asks for something to be built in."""
    t = text.strip()
    for rx in ASKED:
        m = rx.match(t)
        if not m:
            continue
        what = f"{m['what']} {m['rest'] or ''}".strip()
        kind = REPO.search(what)
        what = REPO.sub("", what).strip(" ,.;!?")
        if len(what) >= 6:
            return {"what": what, "public": bool(kind and kind["kind"].lower() == "public")}
    return None


class SelfBuild(Module):
    id = "selfbuild"
    title = "Build plugins"
    description = (
        'Ask for something Kurooto can\'t do ("build a water log into yourself") and your AI writes it as a plugin of '
        "yours: you see what it may reach, it's tried in a sandbox, and one tap adds it."
    )
    privacy = (
        "What you ask for goes to your Claude Code or Antigravity, which writes the code. With GitHub's gh signed in, "
        "adding a plugin puts its code (never your data) in a repository of yours, private unless you pick public."
    )
    extra = True  # in no preset: on only when you pick it yourself
    setup_notes = (
        (
            "Optional: keep your plugins on GitHub",
            "install GitHub's gh, then run gh auth login in a terminal",
            "gh auth logout",
        ),
    )

    def __init__(self, app):
        super().__init__(app)
        self._off = None
        self._fails: dict[str, list[float]] = {}

    def ready(self) -> tuple[bool, str]:
        return (True, "") if make.builder(self.app) else (False, make.NEEDS_AI)

    def start(self) -> None:
        app = self.app
        app.jobs.then_actions[make.PLANNED] = lambda j, r, p: make.planned(app, j, r, p)
        app.jobs.then_actions[make.BUILT] = lambda j, r, p: make.built(app, j, r, p)
        app.ask.hooks[make.CHANGE] = lambda q, a: self._answer(make.change_with, q, a)
        app.ask.hooks[make.TRY] = lambda q, a: self._answer(make.try_with, q, a)
        if self._off is None:
            self._off = subscribe(self._event)
        make.resume(app)

    def stop(self) -> None:
        if self._off is not None:
            self._off()
            self._off = None
        super().stop()

    def _answer(self, fn, q: dict, answer: str) -> str:
        if q.get("nothing"):
            return "Left it as it was."
        return fn(self.app, (q.get("hook_payload") or {}).get("id", ""), answer)

    def _event(self, rec: dict) -> None:
        """A plugin's feature failed (core/overlay.py): one made here that keeps at it goes off."""
        if rec.get("kind") != "addon_failed" or not self.setting("switch_off"):
            return
        from kurooto.core import addons

        mid = str(rec.get("where") or "").split(".")[0]
        name = next((n for n, r in addons.installed(self.app.paths).items()
                     if mid in ((r.get("manifest") or {}).get("features") or [])), "")  # fmt: skip
        if not name or not self.app.is_on(mid):
            return
        t = time.time()
        fails = self._fails[name] = [x for x in self._fails.get(name, []) if t - x < WINDOW_S] + [t]
        if len(fails) >= FAILS and name in store.built(self.app):
            self._fails.pop(name, None)
            make._spawn(make.broke, self.app, name, str(rec.get("error") or ""))

    # ------------------------------------------------------------------------------------------ asking for it
    def _build(self, msg: Incoming, arg_: str) -> str:
        got = (self._also(arg_) or asked(f"build {arg_} into yourself")) if arg_.strip() else None
        return self._start(msg, got or {"what": "", "public": False})

    def _start(self, msg: Incoming, s: dict) -> str:
        name, public = s.get("name", ""), s.get("public", False)
        return make.ask(self.app, s["what"], reply_to=msg.message_id, name=name, public=public)

    def _also(self, text: str) -> dict | None:
        m = ALSO.match(text.strip())
        b = store.named(self.app, m["name"]) if m else None
        return {"what": m["what"].strip(" .!"), "name": b["name"]} if m and b else None

    def take(self, msg: Incoming, text: str) -> str:
        """A request too long for the instant ones (App.handle): what to build is often said in a few sentences."""
        for name, find in (("selfbuild.also", self._also), ("selfbuild.build", asked)):
            s = find(text)
            if s:
                self.app.events.emit("intent", name=name)
                return self._start(msg, s)
        return ""

    def commands(self):
        return [
            Command("build", "build something new into Kurooto, as a plugin of yours", self._build,
                    usage="<what it should be able to do>"),
            Command("built", "the plugins built here, and how far each is", lambda m, a: make.listing(self.app)),
        ]  # fmt: skip

    def intents(self):
        return [
            Intent("selfbuild.also", "change a plugin of yours", self._also, self._start,
                   examples=("make the water log also count coffee",)),
            Intent("selfbuild.build", "build something new into Kurooto", asked, self._start,
                   examples=("build a water log into yourself", "make a plugin that counts my reading pages")),
        ]  # fmt: skip

    def callbacks(self):
        return {"bld": lambda ref, act: make.button(self.app, ref, act)}

    def _tool(self) -> Tool:
        def run(a: dict) -> str:
            mine = str(a.get("plugin") or "").strip()
            b = store.named(self.app, mine) if mine else None
            if mine and b is None:
                have = ", ".join(store.built(self.app)) or "none"
                return f"There's no plugin {mine} that was built here. The ones there are: {have}."
            return make.ask(self.app, str(a.get("what") or ""), name=b["name"] if b else "")

        return Tool(
            "build_into_yourself",
            "Plan a new ability for Kurooto as a plugin of theirs. It only makes a plan: they see what it would do and "
            "reach, and decide. Use it only when they ask for Kurooto itself to gain an ability.",
            run,
            {
                "what": arg("what they want Kurooto to be able to do, in full, in their words"),
                "plugin": arg("only to change a plugin that was built here: its name"),
            },
            ("what",),
            writes=True,
            asks=True,
            hint="'build X into yourself' or 'I wish you could X' (after they say yes): build_into_yourself.",
        )

    def agent_tools(self):
        return [self._tool()]

    def call_tools(self):
        return [self._tool()]
