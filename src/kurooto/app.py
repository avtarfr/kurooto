"""The running assistant: core services, the modules you've turned on, and where your messages go."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from kurooto.core.availability import Availability
from kurooto.core.config import Settings, register_defaults
from kurooto.core.events import Events
from kurooto.core.notify import Notifier, counts
from kurooto.core.paths import Paths, paths
from kurooto.core.power import Power
from kurooto.core.scheduler import Scheduler
from kurooto.core.secrets import Secrets
from kurooto.modules.base import Command, Incoming, Module
from kurooto.modules.text import QUESTION, tidy, too_complex

register_defaults(
    "you",
    {
        "name": "",  # what Kurooto calls you
        "timezone": "",  # IANA name, e.g. Europe/Berlin; empty = this computer's
        "workspace": "",  # your notes folder; empty = Documents/Kurooto
        "assistant_name": "Kurooto",
        "language": "follow",  # answer in the language you write in
    },
)
register_defaults("modules", {"enabled": []})
# commands that answer even while their feature is off (/help and /jobs are Kurooto's own); /addons also lists the
# add-ons by link, which need no folder (core/addons.py)
ALWAYS = ("status", "addons")


def met(need: str, on, m: Module | None = None) -> bool:
    """A feature's requirement is on. "telegram" means somewhere to talk to you: Telegram, or the phone app's chat
    (Phone calls) for every feature that isn't Telegram-only (0.5.18: Telegram is optional)."""
    if need in on:
        return True
    return need == "telegram" and "calls" in on and not getattr(m, "telegram_only", False)


def default_workspace(home: Path | None = None) -> Path:
    if os.environ.get("KUROOTO_HOME") and home is None:  # tests and portable installs stay inside their folder
        return Path(os.environ["KUROOTO_HOME"]) / "workspace"
    home = home or Path.home()
    docs = home / "Documents"
    return (docs if docs.is_dir() or sys.platform in ("win32", "darwin") else home) / "Kurooto"


class App:
    def __init__(self, p: Paths | None = None):
        self.paths = (p or paths()).ensure()
        self.settings = Settings(self.paths.config / "settings.json")
        self.secrets = Secrets(self.paths.config)
        from kurooto.core import egress  # every request on the internet is checked and counted (core/egress.py)

        egress.attach(self)
        self.events = Events(self.paths.state)
        self.availability = Availability(self.paths.state, self.settings)
        self.availability.app = self  # (0.9.0) Brain's sleep and the phone's senses for its soft holds
        self.scheduler = Scheduler(self.paths.state / "schedule.db", tz=self.settings.get("you.timezone") or None)
        self.scheduler.gates["quiet"] = self.availability.quiet_gate
        self.scheduler.gates["call_block"] = self.availability.call_gate
        self.scheduler.on_result = self._job_done
        self.notifier = Notifier(self)
        self.power = Power(self)
        from kurooto.core.aboutyou import AboutYou

        self.about = AboutYou(self)
        self.scheduler.hold = self.power.hold
        from kurooto.core.quota import Quota  # free AI limits: counted, learned, kept for you (core/quota.py)

        self.quota = Quota(self)
        from kurooto.core.jobs import Jobs

        self.jobs = Jobs(self)
        from kurooto.update.service import Updates

        self.updates = Updates(self)
        self.jobs.then_actions["aboutyou.save"] = self.about.save_profile
        from kurooto.core import meetings  # notes after a meeting become minutes through your AI (core/meetings.py)

        self.jobs.then_actions["meetings.minutes"] = lambda job, result, p: meetings.minutes_written(
            self, job, result, p
        )
        from kurooto.core import repoproject  # a project set up from its repository (core/repoproject.py)

        self.jobs.then_actions["repoproject.understood"] = lambda job, result, p: repoproject.understood(
            self, job, result, p
        )
        from kurooto.core import runall  # noqa: F401 (/run all's switch, runall.on, in Settings)
        from kurooto.core.ask import Ask  # questions and approvals for you, from any feature (app.ask)

        self.ask = Ask(self)
        from kurooto.providers.agy import consent_answer  # may agy use Kurooto's tools? (asked once, providers/agy.py)

        self.ask.hooks["agy.tools"] = lambda q, answer: consent_answer(self, q, answer)
        from kurooto.core import tap  # never without a tap: an AI's alarm or call runs on Approve (core/tap.py)

        self.ask.hooks[tap.HOOK] = lambda q, answer: tap.approved(self, q, answer)
        from kurooto.core import uninstall  # Remove / Keep what a feature installed, once it's off

        self.ask.hooks[uninstall.HOOK] = lambda q, answer: uninstall.answered(self, q, answer)
        from kurooto.core import proposals  # the AI's changes to your files wait as proposals (core/proposals.py)

        proposals.attach(self)
        from kurooto import providers

        providers.drop_retired(self)  # an AI that's no longer offered (Codex) isn't left as the main one
        from kurooto.core.presence import Presence  # "going offline" / "back online" messages (core/presence.py)

        self.presence = Presence(self)
        from kurooto.core.health import Health  # Kurooto keeps itself working: checks, the daily pass, fixes

        self.health = Health(self)
        from kurooto.core.calm import Calm  # (calm) why each message came, Less of this, the daily limit

        self.calm = Calm(self)
        from kurooto.core.keep import Keep  # what you use of each feature; day 10 and monthly: Keep, Quiet or Off

        self.keep = Keep(self)
        from kurooto.core.rhythm import Rhythm  # when you're around, lighter days, noticing absence (core/rhythm.py)

        self.rhythm = Rhythm(self)
        from kurooto.core.helper import Helper  # the offline helper: quick decisions here, waiting for the internet

        self.helper = Helper(self)
        self.stop_reason = ""  # why it's stopping, for the "going offline" message ("stopped", "turned off")
        self.restart_requested = False
        self._stop = None  # the daemon's stop event, so an update can ask for a restart
        self._loop = None
        self._background: dict = {}  # module id -> its running background task (Telegram polling, the call line)
        self.modules: dict[str, Module] = {}
        from kurooto.modules.catalog import CATALOG

        for cls in CATALOG:
            self.modules[cls.id] = cls(self)
        from kurooto.core import overlay  # your own add-ons (core/overlay.py), only when you've turned them on

        overlay.load(self)

    @property
    def name(self) -> str:
        return self.settings.get("you.assistant_name") or "Kurooto"

    @property
    def workspace(self) -> Path:
        w = self.settings.get("you.workspace")
        ws = Path(w) if w else default_workspace()
        ws.mkdir(parents=True, exist_ok=True)
        return ws

    def notify(self, text: str, **kw):
        return self.notifier.send(text, **kw)

    # -------------------------------------------------------------------------------------- modules
    def enabled(self) -> list[Module]:
        on = set(self.settings.get("modules.enabled") or [])
        return [m for m in self.modules.values() if m.id in on]

    def is_on(self, module_id: str) -> bool:
        return module_id in (self.settings.get("modules.enabled") or [])

    def enable(self, module_id: str) -> tuple[bool, str]:
        m = self.modules.get(module_id)
        if not m:
            return False, f"no feature called {module_id}"
        on = set(self.settings.get("modules.enabled") or [])
        missing = [r for r in m.requires if not met(r, on, m)]
        if missing:
            return False, f"{m.title} needs {', '.join(self.need_title(r, m) for r in missing)} first"
        ok, why = m.ready()
        if not ok:
            return False, why
        on = list(self.settings.get("modules.enabled") or [])
        if module_id not in on:
            self.settings.set("modules.enabled", [*on, module_id])
        m.start()
        self.start_background(m)
        self.events.emit("module_enabled", module=module_id)
        on_hook = getattr(m, "turned_on", None)  # a bundle's members come on with it (modules/research_addon.py)
        if on_hook:
            on_hook()
        return True, f"{m.title} is on"

    def disable(self, module_id: str) -> tuple[bool, str]:
        on = set(self.settings.get("modules.enabled") or [])
        users = [  # what would lose something it needs (Telegram and the phone app's chat stand in for each other)
            m.title
            for m in self.enabled()
            if any(met(r, on, m) and not met(r, on - {module_id}, m) for r in m.requires)
        ]
        if users:
            return False, f"turn off {', '.join(users)} first; they use it"
        m = self.modules.get(module_id)
        if m:
            off_hook = getattr(m, "turned_off", None)  # a bundle's members go off with it
            if off_hook and module_id in on:
                off_hook()
            m.stop()
            self.stop_background(m)
        self.settings.set(
            "modules.enabled", [x for x in (self.settings.get("modules.enabled") or []) if x != module_id]
        )
        self.events.emit("module_disabled", module=module_id)
        from kurooto.core import uninstall  # what it installed that nothing else uses: Remove / Keep (uninstall.offer)

        said = uninstall.after_off(self, module_id) if m else ""
        return True, f"{m.title if m else module_id} is off" + (f".{said}" if said else "")

    def away_from_desk(self) -> bool:
        """Face presence is on and says you've stepped away (face.away.on); False otherwise."""
        m = self.modules.get("face")
        try:
            return bool(m is not None and self.is_on("face") and m.away_now())
        except Exception:
            return False

    def need_title(self, need: str, m: Module | None = None) -> str:
        """A requirement in words: "the phone app (Phone calls) or Telegram" when either does."""
        title = self.modules[need].title if need in self.modules else need
        if need == "telegram" and not getattr(m, "telegram_only", False):
            return "the phone app (Phone calls) or Telegram"
        return title

    def app_main(self) -> bool:
        """The phone app's chat is where Kurooto talks to you: Telegram isn't on, Phone calls is (0.5.18)."""
        return not self.is_on("telegram") and self.is_on("calls")

    def chat_place(self) -> str:
        """Where you talk to Kurooto, as a sentence names it ("in ..."): Telegram while it's on, else the phone app,
        else the dashboard."""
        if self.is_on("telegram"):
            return "Telegram"
        return "the phone app" if self.is_on("calls") else "the dashboard"

    def basics(self) -> list[Module]:
        """Telegram's own commands and requests (/pause, /resume, /status, /hold, /calls, /focus) are Kurooto's basics:
        with the phone app's chat standing in for Telegram, they answer there too."""
        tg = self.modules.get("telegram")
        return [tg] if tg is not None and self.app_main() else []

    def start_background(self, m: Module) -> None:
        """Start a module's long-running part (its `background(stop)` coroutine) on the daemon's loop, once."""
        loop, stop = self._loop, self._stop
        if loop is None or stop is None or not hasattr(m, "background") or not loop.is_running():
            return
        if not self.power.listens(m):  # on battery or paused: it starts when that ends
            return

        def go():
            t = self._background.get(m.id)
            if t is None or t.done():
                self._background[m.id] = loop.create_task(self._guard(m, stop), name=m.id)

        loop.call_soon_threadsafe(go)

    async def _guard(self, m: Module, stop) -> None:
        import asyncio

        while not stop.is_set():
            try:
                await m.background(stop)
                return
            except asyncio.CancelledError:
                raise
            except Exception as e:  # a crash in one feature never takes the others down
                self.events.emit("module_failed", module=m.id, error=f"{type(e).__name__}: {e}"[:300])
                try:
                    await asyncio.wait_for(stop.wait(), timeout=30)
                except TimeoutError:
                    pass

    def stop_background(self, m: Module) -> None:
        t, loop = self._background.pop(m.id, None), self._loop
        if t is not None and loop is not None and loop.is_running():
            loop.call_soon_threadsafe(t.cancel)

    def request_stop(self) -> None:
        """Stop, and don't come back (exit 0: the launcher and supervisor leave it stopped)."""
        if self._stop is not None:
            loop = getattr(self, "_loop", None)
            (loop.call_soon_threadsafe(self._stop.set) if loop else self._stop.set())

    def request_restart(self) -> None:
        """Stop, and tell the launcher to start again (on whatever version current.json now names)."""
        self.restart_requested = True
        if self._stop is not None:
            loop = getattr(self, "_loop", None)
            (loop.call_soon_threadsafe(self._stop.set) if loop else self._stop.set())

    def start(self) -> None:
        """Start the update checks and every enabled module (register its jobs and actions)."""
        try:
            from kurooto.core import upgrade  # coming from an older version: what changes once (core/upgrade.py)

            upgrade.run(self)
        except Exception as e:
            self.events.emit("module_failed", module="upgrade", error=f"{type(e).__name__}: {e}"[:300])
        try:
            from kurooto.core import upgrade  # a feature Kurooto no longer has (Attendance) is turned off, settings go

            upgrade.drop_retired(self)
        except Exception as e:
            self.events.emit("module_failed", module="upgrade", error=f"{type(e).__name__}: {e}"[:300])
        try:
            from kurooto.core import zones  # a time zone saved under an old name gets today's (core/zones.py)

            zones.settle(self)
        except Exception as e:
            self.events.emit("module_failed", module="zones", error=f"{type(e).__name__}: {e}"[:300])
        try:  # a newer official add-on came with this version: said once, never applied by itself (core/official.py)
            from kurooto.core import official

            official.start(self)
        except Exception as e:
            self.events.emit("module_failed", module="addons", error=f"{type(e).__name__}: {e}"[:300])
        try:
            self.updates.start()
        except Exception as e:
            self.events.emit("module_failed", module="updates", error=str(e)[:300])
        self.scheduler.action("telegram.focus_end", lambda p: self.notifier.flush_queue())  # /focus, Telegram or not
        try:
            self.ask.start()
        except Exception as e:
            self.events.emit("module_failed", module="ask", error=str(e)[:300])
        try:
            self.presence.start()  # back after being away? (core/presence.py)
        except Exception as e:
            self.events.emit("module_failed", module="presence", error=str(e)[:300])
        try:  # (ws5) your skills as slash commands in agy and other agents, when that's on (core/agent_export.py)
            from kurooto.core import agent_export

            agent_export.start(self)
            from kurooto.core import reserve

            reserve.start(self)  # Markdown copies of alarms, deadlines, settings... an AI program can just open
        except Exception as e:
            self.events.emit("module_failed", module="agent_export", error=str(e)[:300])
        for m in self.enabled():
            try:
                m.start()
                self.start_background(m)
            except Exception as e:
                self.events.emit("module_failed", module=m.id, error=f"{type(e).__name__}: {e}"[:300])
        try:
            self.health.start()  # the daily pass, after the features' timers are in (core/health.py)
        except Exception as e:
            self.events.emit("module_failed", module="health", error=f"{type(e).__name__}: {e}"[:300])
        try:
            self.calm.start()  # (calm) the evening bundle and the monthly suggestion (core/calm.py)
        except Exception as e:
            self.events.emit("module_failed", module="calm", error=f"{type(e).__name__}: {e}"[:300])
        try:
            self.keep.start()  # day 10, then monthly: features you don't use (core/keep.py)
        except Exception as e:
            self.events.emit("module_failed", module="keep", error=f"{type(e).__name__}: {e}"[:300])
        try:
            self.rhythm.start()  # quiet hours learned, lighter days, absence (core/rhythm.py)
        except Exception as e:
            self.events.emit("module_failed", module="rhythm", error=f"{type(e).__name__}: {e}"[:300])
        try:  # (0.10.3, mcp.on) the MCP hub: servers' tool lists, idle programs ended (core/mcphub.py)
            from kurooto.core import checkpoints, mcphub

            mcphub.start(self)
            checkpoints.start(self)  # (0.10.3) old checkpoints go, daily
            from kurooto.core import plans

            plans.register(self)  # (0.10.3, jobs.plan) /plan's then-actions
            from kurooto.core import loops

            loops.register(self)  # (0.10.4, jobs.loop) /loop's then-actions
            from kurooto.arena import team

            team.register(self)  # (0.12.1, jobs.agents) /agents' then-actions
        except Exception as e:
            self.events.emit("module_failed", module="mcp", error=f"{type(e).__name__}: {e}"[:300])
        try:
            self.helper.start()  # the offline helper: the internet down or back, and its offer (core/helper.py)
        except Exception as e:
            self.events.emit("module_failed", module="local_helper", error=f"{type(e).__name__}: {e}"[:300])
        try:
            from kurooto.core import retention  # what's older than privacy.keep_days goes, daily (core/retention.py)

            retention.start(self)
        except Exception as e:
            self.events.emit("module_failed", module="retention", error=f"{type(e).__name__}: {e}"[:300])
        try:
            from kurooto.core import ledger  # the memory ledger: notes read again, old threads closed (core/ledger.py)

            ledger.start(self)
        except Exception as e:
            self.events.emit("module_failed", module="memory", error=f"{type(e).__name__}: {e}"[:300])
        try:
            from kurooto.core import infer  # the one pass over your chats and journal, nightly (core/infer.py)

            infer.start(self)
        except Exception as e:
            self.events.emit("module_failed", module="infer", error=f"{type(e).__name__}: {e}"[:300])
        try:
            from kurooto.core import proposals  # scratch folders cleaned, the night's proposals in the morning

            proposals.start(self)
        except Exception as e:
            self.events.emit("module_failed", module="proposals", error=f"{type(e).__name__}: {e}"[:300])

    # ------------------------------------------------------------------------------------- messages
    def after_turn(self, text: str, via: str) -> None:
        """(0.9.0) A turn of yours answered outside handle() (desk Live, modules/voice/live.py, which takes only the
        owner's turns): it counts as a message from you (message_in, so "first up" and the rest see it), and with
        voice.listen.live_after on, what handle() notices in a message is noticed in it too: Brain's tone (on this
        computer) and the answer to its own message, what it states (core/infer.py) and the threads it opens or closes
        (core/threads.py). Never raises."""
        text = (text or "").strip()
        self.events.emit("message_in", via=via, chars=len(text), files=0)
        if not text or text.startswith("/") or not self.settings.get("voice.listen.live_after"):
            return
        try:
            from kurooto.core import infer, threads
            from kurooto.mind import pest, tone

            tone.seen(self, text)
            pest.heard(self, text)
            infer.observe(self, text, via=via)
            threads.observe(self, text, via="chat")
        except Exception as e:
            self.events.emit("after_turn_failed", error=f"{type(e).__name__}"[:60])

    def handle(self, msg: Incoming, also: list[Module] | None = None) -> None:
        """Route one message from you: a reply to something Kurooto asked, a /command, files, a plain-English
        request that runs instantly, or (if Chat is on) a request for the AI. `also`: features that answer this
        message as if they were on (the setup page's try-it box, web/tryit.py)."""
        mods = self.enabled() + [m for m in also or [] if not self.is_on(m.id)]
        mods += [m for m in self.basics() if m not in mods]  # /pause, /focus... without Telegram (the app's chat)
        self.events.emit("message_in", via=msg.via, chars=len(msg.text), files=len(msg.files))
        if msg.speaker not in ("", "owner"):  # (voice id) someone else's voice, or unsure: chat only (core/guest.py)
            from kurooto.core import guest

            guest.handle(self, msg)
            return
        sid = str(getattr(msg, "session", "") or "")
        if sid and not msg.text.strip().startswith("/") and self.is_on("chat"):  # (0.12.1) a fresh chat: straight to
            chat = self.modules["chat"]  # the AI, and nothing here reads, learns from or acts on what's said in it
            if chat.is_fresh(sid):
                msg.reply(chat.ask_fresh(msg, sid))
                return
        from kurooto.mind import (
            tone,
        )  # (Brain, stage 04) its tone tag, on this computer only; nothing without Brain's tone switch

        tone.seen(self, msg.text)
        from kurooto.mind import pest  # (Brain, 0.8.8) an answer to its unprompted message, and the talk reward's fact

        pest.heard(self, msg.text)
        from kurooto.mind import records  # (Brain, 0.8.14) a reply closes what its own message expected

        records.heard(self, msg.reply_to)
        msg.mark("mind")
        if msg.reply_to:  # (calm) you answered one of its messages (core/calm.py)
            self.calm.touched(map_kind=msg.reply_to.get("kind"), map_ref=msg.reply_to.get("ref"))
        if msg.reply_to and msg.reply_to.get("kind") == "ask":  # an answer to a question (core/ask.py)
            out = self.ask.reply(msg, msg.reply_to.get("ref"))
            if out:
                msg.reply(out)
            return
        if msg.reply_to:
            for m in mods:
                h = m.replies().get(msg.reply_to.get("kind"))
                if h:
                    self.notifier.retract(msg.reply_to.get("kind"), msg.reply_to.get("ref"))  # off your phones
                    self.keep.used(m.id, "reply", msg.via)
                    out = h(msg, msg.reply_to.get("ref"))
                    if out:
                        msg.reply(out)
                    return
        text = msg.text.strip()
        if text.startswith("/"):
            name, arg = (text[1:].split(None, 1) + ["", ""])[:2]  # "/journal\nmy day" works too
            name = name.split("@")[0].lower()
            if name in ("start", "help"):  # the command table, by group (core/commands.py)
                for part in self.help_parts(arg if name == "help" else ""):
                    msg.reply(part)
                return
            if name == "aboutme":  # your profile's In-brief part, and where to edit it (core/aboutyou.py)
                msg.reply(self.about.for_chat())
                return
            if name == "persona":  # your persona card: show it, set a line, clear it (core/persona.py)
                from kurooto.core import persona

                msg.reply(persona.command(self, arg))
                return
            if name in ("q", "questions"):  # open questions, with their buttons (core/ask.py)
                out = self.ask.command(msg, arg.strip())
                if out:
                    msg.reply(out)
                return
            if name == "health":  # what isn't working, with Fix buttons (core/health.py)
                text, buttons = self.health.command(arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "keep":  # what you used of each feature, with Quiet and Off (core/keep.py)
                text, buttons = self.keep.command(arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "fixme":  # what to do, by rules: it works when the AI is what broke (core/fixme.py)
                from kurooto.core import fixme

                text, buttons = fixme.command(self, msg, arg)
                msg.reply(text, buttons=buttons)
                return
            if name in ("calm", "why"):  # (calm) the daily limit, what's turned down; why the last one came
                text, buttons = self.calm.command(arg) if name == "calm" else self.calm.why_last()
                msg.reply(text, buttons=buttons)
                return
            if name == "inferred":  # what was set up from what you said, with undo (core/infer.py)
                from kurooto.core import infer

                msg.reply(infer.command(self, arg))
                return
            if name == "project":  # your projects: set up from a repository (core/repoproject.py), the AI's help as
                from kurooto.modules import projects  # proposals, checks (modules/projects.py): one /project

                msg.reply(projects.command(self, msg, arg))
                return
            if name == "proposals":  # the AI's changes waiting for your OK: Apply / Change / Discard
                from kurooto.core import proposals

                text, buttons = proposals.command(self, arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "tidied":  # duplicates it sorted out by itself, each with Undo (core/tidy.py)
                from kurooto.core import tidy as tidied  # not the tidy() of modules/text.py

                text, buttons = tidied.command(self, arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "jobs":  # what the AI is working on and what waits, with Cancel buttons (core/jobs.py)
                text, buttons = self.jobs.command(arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "plan":  # (0.10.3) a plan first, then Go (core/plans.py)
                from kurooto.core import inchat, plans

                msg.reply(plans.start(self, arg, inchat.note(self, msg)))
                return
            if name in ("loop", "agent"):  # (0.10.4) a plan, then rounds of work and a check until done (core/loops.py)
                from kurooto.core import inchat, loops

                msg.reply(loops.command(self, arg, inchat.note(self, msg)))
                return
            if name == "agents":  # (0.12.1) a task split among AIs that work at the same time (arena/team.py)
                from kurooto.arena import team
                from kurooto.core import inchat

                msg.reply(team.command(self, arg, inchat.note(self, msg)))
                return
            if name == "rewind":  # (0.10.3) wind an AI request's file changes back (core/checkpoints.py)
                from kurooto.core import checkpoints

                msg.reply(checkpoints.command(self, arg))
                return
            if name == "mcp":  # (0.10.3) the MCP hub: servers whose tools every AI gets (core/mcphub.py)
                from kurooto.core import mcphub

                msg.reply(mcphub.command(self, arg))
                return
            if name == "egress":  # where Kurooto's requests went this week, per host and feature (core/egress.py)
                from kurooto.core import egress

                msg.reply(egress.command(self, arg))
                return
            if name == "run":  # /run all: every nightly process that's on, now, in order (core/runall.py)
                from kurooto.core import runall

                out = runall.command(self, msg, arg)
                if out:
                    msg.reply(out)
                return
            if name == "installed":  # what Kurooto installed, with sizes; Remove… asks first (core/uninstall.py)
                from kurooto.core import uninstall

                text, buttons = uninstall.command(self, arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "helper":  # the offline helper: /helper, /helper on, off, test (core/helper.py)
                msg.reply(self.helper.command(arg))
                return
            if name == "forget":  # forget the last 7 days (or all) of what's kept now (core/retention.py)
                from kurooto.core import retention

                text, buttons = retention.command(self, arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "gists":  # one line of what each forgotten conversation decided (core/gists.py)
                from kurooto.core import gists

                msg.reply(gists.command(self, arg))
                return
            if name == "memory":  # everything remembered, encrypted: find, forget, export (core/ledger.py)
                from kurooto.core import ledger

                msg.reply(ledger.command(self, arg))
                return
            if name == "threads":  # what you're in the middle of, with Done, Drop and Undo (core/threads.py)
                from kurooto.core import threads

                text, buttons = threads.command(self, arg)
                msg.reply(text, buttons=buttons)
                return
            if name == "notes" and arg.strip().lower().split(" ", 1)[0] == "pdf":  # a course's notes as one PDF
                from kurooto.core import coursepdf  # (core/coursepdf.py; /notes <words> is the notes brain's)

                msg.reply(coursepdf.command(self, arg.strip()[3:]))
                return
            for m in mods:
                for c in m.commands():
                    if c.name == name:
                        self.keep.used(m.id, "command", msg.via)
                        out = c.handler(msg, arg.strip())
                        if out:
                            msg.reply(out)
                        return
            found = self.off_command(name, mods)  # a feature that's off: how to turn it on, never the AI
            if found is not None:
                m, c = found
                if c is not None and name in ALWAYS:  # /status answers with Telegram off too (from a terminal)
                    out = c.handler(msg, arg.strip())
                    if out:
                        msg.reply(out)
                    return
                title = m.title.split(" (")[0]  # "Google (Classroom, Gmail drafts)": Google
                msg.reply(f"{title} is off: Features → {title} → Turn on.")
                return
            skills = self.modules.get("skills")  # not a command: a skill (/journal, /study-log, yours), if it's one
            if skills is not None and self.is_on("skills"):
                out = skills.typed(msg, name, arg.strip())
                if out is not None:
                    msg.reply(out)
                    return
        learning = self.modules.get("learning") if self.is_on("learning") else None
        if learning is not None and text:  # "no, ..." just after a skill's answer teaches it (it goes on as usual)
            learning.heard(msg, text)
        if text and not text.startswith("/") and self.is_on("dreaming"):  # "that's not what I asked": a miss
            from kurooto.core import tuning  # for the effort replay and proposed fixes (Dream RSI part three)

            tuning.heard(self, text)
        if text and not text.startswith("/"):  # "I got a project under Prof X": set up what it states (core/infer.py)
            from kurooto.core import infer

            infer.observe(self, text, via=msg.via)
            from kurooto.core import threads  # "I'll send the draft tonight": an open thread (core/threads.py)

            threads.observe(self, text, via="chat")
            from kurooto.mind.tom import model as tom  # (0.9.0) goals and due dates you state (mind.tom.from_chat)

            tom.from_chat(self, text)
            from kurooto.core import meetings  # "about the meeting with X: ...": minutes in its project note

            if meetings.take(self, msg, text):
                return
            from kurooto.core import repoproject  # "set up my project from github.com/x/y": Set it up / Not now

            got = repoproject.intent(self, text)
            if got:
                self.events.emit("intent", name="repo_project")
                msg.reply(got[0], buttons=got[1] or None)
                return
        if msg.files and self.modules.get("deadlines") in mods:  # a photo with "dates" as its caption: its dates
            from kurooto.modules import photodates  # come back as buttons (modules/photodates.py)

            if photodates.wants(self, msg):
                msg.reply(photodates.start(self, msg.files, via=msg.via))
                return
        drafts = self.modules.get("drafts")  # "check this" with a file, or just after one (modules/drafts.py)
        if drafts is not None and self.is_on("drafts"):
            out = drafts.take(msg)
            if out:
                msg.reply(out)
                return
        books = self.modules.get("books")  # a PDF sent as "book for <subject>" goes to that subject's books
        if msg.files and books is not None and self.is_on("books"):
            out = books.take_book(msg)
            if out:
                msg.reply(out)
                return
        packs = self.modules.get("classpacks")  # a .kurooto-course file: a class pack to review (modules/classpacks.py)
        if msg.files and packs is not None:
            out = packs.take_pack(msg)
            if out is not None:
                if out:
                    msg.reply(out)
                return
        if msg.files:
            for m in mods:
                h = getattr(m, "take_files", None)
                if h:
                    out = h(msg)
                    if out is None:  # not its to take (a question about the file): on to Chat
                        continue
                    if out:
                        msg.reply(out)
                    return
        calls = self.modules.get("calls")  # (livefallback) a call that went on as text: what you write is part of it
        if calls is not None and self.is_on("calls") and calls.textcall.takes(msg):
            return
        from kurooto.core import persona  # health, relationship and money decisions: not its to make (core/persona.py)

        said = persona.keeps(self, text) if text and not text.startswith("/") and not msg.files else None
        if said:
            msg.reply(said)
            return
        plain = tidy(text)
        if msg.via == "voice" and plain:  # (0.9.0) going through what waits, aloud, after the greeting offered it
            from kurooto.core import walkthrough

            said = walkthrough.take(self, msg, plain)
            if said:
                self.events.emit("intent", name="walkthrough")
                msg.reply(said)
                return
        cases = self.modules.get("cases") if self.is_on("cases") else None  # (wrong) Wrong button, taught phrasings
        taught = cases.watch(msg, plain, mods) if cases is not None else None  # (request, slots), "ai" or None
        if taught and taught != "ai":
            self.events.emit("intent", name=taught[0].name, via="taught")
            self.keep.used(self.keep.intent_owner(taught[0].name, mods), "intent", msg.via)
            msg.reply(taught[0].run(msg, taught[1]) or "Done.")
            return
        if plain and too_complex(plain) and self.is_on("selfbuild"):  # (0.12.0) a long "build ... into yourself"
            took = self.modules["selfbuild"].take(msg, plain)
            if took:
                msg.reply(took)
                return
        if plain and not too_complex(plain) and taught != "ai":
            asks = bool(QUESTION.search(plain))
            from kurooto.core import overlay  # (ws5) an add-on's intent classifier goes first (core/overlay.py)

            picked = overlay.classify(self, plain, mods, asks)
            msg.mark("addon_intents")
            if picked:
                self.events.emit("intent", name=picked[0].name, via="classifier")
                self.keep.used(self.keep.intent_owner(picked[0].name, mods), "intent", msg.via)
                msg.reply(picked[0].run(msg, picked[1]) or "Done.")
                return
            from kurooto.core import ledger, threads  # "when did I last talk to ...?", "did I finish that thing?"

            got = threads.intent(self, plain)
            got = ("that_thing", *got) if got else ledger.intent(self, plain)
            if got:
                self.events.emit("intent", name=got[0])
                msg.reply(got[1], buttons=got[2] if len(got) > 2 else None)
                return
            for m in mods:
                for it in m.intents():
                    if asks and not it.questions:
                        continue
                    slots = it.match(plain)
                    if slots is not None:
                        self.events.emit("intent", name=it.name)
                        self.keep.used(m.id, "intent", msg.via)
                        msg.reply(it.run(msg, slots) or "Done.")
                        return
            calm = getattr(self, "calm", None)  # (0.9.0) "why did you send that?", "less of this", "send me what's
            got = calm.intent(plain) if calm is not None else None  # waiting", after every feature's own (core/calm.py)
            if got:
                self.events.emit("intent", name=got[0])
                msg.reply(got[1], buttons=got[2])
                return
            msg.mark("intents")
        if plain and not too_complex(plain) and taught != "ai" and msg.via != "voice":
            # (0.8.17) not by voice: these are buttons it can't see, and the helper's pick is a wait for nothing
            from kurooto.core import repair  # two close readings: ask which, with both as buttons (core/repair.py)

            near = repair.readings(plain, mods, asks) if self.helper.ready() else []
            hit = self.helper.pick(plain, near) if near else None  # the offline helper picks one (core/helper.py)
            if hit is not None and repair.run(self, hit, msg, via="helper"):
                return
            if repair.offer(self, msg, plain, mods, asks):
                return
            from kurooto.core import turnon  # a feature that's off would do it: [Turn on] [Not now]

            if turnon.offer(self, msg, plain, mods, asks):
                return
        from kurooto.core import syncall  # "sync everything", and /sync while Notes sync is off (core/syncall.py)

        if syncall.wanted(text) or text.lower().split("@")[0] == "/sync":
            msg.reply(syncall.start(self)[1])
            return
        from kurooto.core import meetings  # a voice note or long note just after a meeting: its minutes

        if text and meetings.take(self, msg, text, window=True):
            return
        chat = self.modules.get("chat")
        if chat and chat in mods and (text or msg.files):  # a photo or file comes with it, for the AI to open
            out = chat.ask(msg)
            if out:
                msg.reply(out)
            return
        if msg.files:  # saved (Telegram puts what you send in your notes' inbox), but nothing here reads it
            from kurooto.core import layout

            msg.reply(
                f"Saved to {', '.join(layout.shown(self, f) for f in msg.files)}. To have your AI look at it, turn on "
                "Chat; to have it filed into your notes, turn on Files into notes (Features)."
            )
            return
        msg.reply(
            "I can't answer free text yet: turn on Chat (it uses the AI you picked) in Settings. /help lists "
            "what works now."
        )

    def off_command(self, name: str, mods: list[Module]) -> tuple[Module, Command | None] | None:
        """The feature that's off whose /command this is (with the command), or Skills for one of your skills while
        Skills is off; None otherwise. /sync isn't one: it syncs everything while Notes sync is off."""
        if not name or name in ("sync", "start", "help"):
            return None
        for m in self.modules.values():
            if m in mods:
                continue
            try:
                cmds = m.commands()
            except Exception as e:  # one feature's mistake never hides the others' commands
                self.events.emit("commands_failed", module=m.id, error=str(e)[:200])
                cmds = []
            for c in cmds:
                if c.name == name:
                    return m, c
        sk = self.modules.get("skills")
        if sk is not None and sk not in mods:
            from kurooto.modules.skills import load_skill

            s = load_skill(self, name.replace("_", "-"))
            if s is not None and not s.internal:
                return sk, None
        return None

    def callback(self, data: str) -> str:
        """A button you tapped: "<prefix>:<ref>:<action>"."""
        prefix, ref, act = (data.split(":", 2) + ["", ""])[:3]
        if not counts(data):  # the phone app's copy of that message goes; a +1 stays to be tapped again (notify.py)
            self.notifier.retract(button=data)
        self.calm.touched(button=data)  # (calm) you tapped it: answered (core/calm.py)
        from kurooto.mind import pest  # (Brain, 0.8.8) acting on one of its messages, or Less of this on it

        pest.tapped(self, data)
        from kurooto.mind import records  # (Brain, 0.8.14) acting on one of its messages closes what it expected

        records.tapped(self, data)
        self.events.emit("button_tapped", prefix=prefix)  # you're around (core/rhythm.py)
        if prefix == "calm":  # Why? / Less of this / Undo / the monthly suggestion (core/calm.py)
            return self.calm.button(ref, act)
        if prefix == "upd":
            return self.updates.button(ref, act)
        if prefix == "ask":
            return self.ask.button(ref, act)
        if prefix == "health":  # a Fix button (core/health.py)
            return self.health.button(ref, act)
        if prefix == "fixme":  # Ask my AI under /fixme's answer (core/fixme.py)
            from kurooto.core import fixme

            return fixme.button(self, ref, act)
        if prefix == "job":  # a Cancel button under /jobs (core/jobs.py)
            return self.jobs.button(ref, act)
        if prefix == "prop":  # Apply / Change / Discard / Undo / Show under a proposal (core/proposals.py)
            from kurooto.core import proposals

            return proposals.button(self, ref, act)
        if prefix == "fgt":  # Forget everything / Keep it under /forget all (core/retention.py)
            from kurooto.core import retention

            return retention.button(self, ref, act)
        if prefix == "tdy":  # Undo under /tidied (core/tidy.py)
            from kurooto.core import tidy as tidied

            return tidied.button(self, ref, act)
        if prefix == "thr":  # Done / Drop / Undo / which one, under /threads and "that thing" (core/threads.py)
            from kurooto.core import threads

            return threads.button(self, ref, act)
        if prefix == "pln":  # (0.10.3) Go / Cancel / Continue under a plan (core/plans.py)
            from kurooto.core import plans

            return plans.button(self, ref, act)
        if prefix == "sub":  # (0.12.1) Go / Cancel / Stop under sub-agents (arena/team.py)
            from kurooto.arena import team

            return team.button(self, ref, act)
        if prefix == "lop":  # (0.10.4) Go / Edit / Cancel / Continue under a loop (core/loops.py)
            from kurooto.core import loops

            return loops.button(self, ref, act)
        if prefix == "prj":  # Undo / Forget / Remove it / Keep it in a project (core/projectspace.py)
            from kurooto.core import projectspace

            return projectspace.button(self, ref, act)
        if prefix == "inf":  # Undo under something set up from what you said (core/infer.py)
            from kurooto.core import infer

            return infer.undo(self, ref)
        if prefix == "rpo":  # Set it up / Not now under "set up my project from <repository>" (core/repoproject.py)
            from kurooto.core import repoproject

            return repoproject.button(self, ref, act)
        if prefix == "mtg":  # a meeting's action items, None, Later, Not about the meeting (core/meetings.py)
            from kurooto.core import meetings

            return meetings.button(self, ref, act)
        if prefix == "ton":  # Turn on / Not now under a request a feature that's off would do (core/turnon.py)
            from kurooto.core import turnon

            return turnon.button(self, ref, act)
        if prefix == "keep":  # Keep / Quiet / Off under the day-10 and monthly question (core/keep.py)
            return self.keep.button(ref, act)
        if prefix == "rhy":  # Undo, Not today, I'm fine / Busy (core/rhythm.py)
            return self.rhythm.button(ref, act)
        if prefix == "lh":  # Install / Not now under the offline helper's offer (core/helper.py)
            return self.helper.button(ref, act)
        if prefix == "rpr":  # one of two readings, or Neither (core/repair.py)
            from kurooto.core import repair

            return repair.button(self, ref, act)
        if prefix == "oad":  # an official add-on's Add / Update, then yes or no to its card (core/official.py)
            from kurooto.core import official

            return official.button(self, ref, act)
        if prefix == "aut":  # Do it / Not now / Never under Brain's question, Undo and Seen it under the digest
            from kurooto.mind import act as autonomy  # (`act` is the button's own action here)

            return autonomy.button(self, ref, act)
        if prefix == "mmd":  # Yes/No/Not now under Brain's ask, Wrong/Forget this/Off under /mood (mind/mood.py)
            from kurooto.mind import mood

            return mood.button(self, ref, act)
        if prefix == "mgt":  # Undo under a quieter message, Unmute under /mind gate (mind/gate.py)
            from kurooto.mind import gate

            return gate.button(self, ref, act)
        if prefix == "mnd":  # Delete Brain's data / Keep it, after Brain was turned off (modules/mind.py)
            from kurooto.modules import mind as brain

            return brain.button(self, ref, act)
        if prefix == "uni":  # Remove… under /installed: asks Remove / Keep for that one (core/uninstall.py)
            from kurooto.core import uninstall

            return uninstall.button(self, ref, act)
        if prefix == "fce":  # Forget / Delete my face data / Keep it (modules/face; it may be off by then)
            from kurooto.modules import face

            return face.button(self, ref, act)
        if prefix == "dof":  # Add / Add all / None under dates from a photo, a mail or a class calendar
            from kurooto.core import dateoffers

            return dateoffers.button(self, ref, act)
        for m in self.enabled():
            h = m.callbacks().get(prefix)
            if h:
                self.keep.used(m.id, "button")
                try:
                    return h(ref, act) or "ok"
                except Exception as e:
                    return f"error: {e}"[:190]
        return "that button is from a feature that's off now"

    def help(self, arg: str = "") -> str:
        """/help as one text (core/commands.py makes it; the chat gets help_parts(), one message each)."""
        return "\n\n".join(self.help_parts(arg))

    def help_parts(self, arg: str = "") -> list[str]:
        """/help: the commands and plain words of the features that are on, by group, with the user wiki's page for
        each; /help <group>, /help all, /help <word> (core/commands.py). Each part fits one Telegram message."""
        from kurooto.core import commands

        return commands.help(self, arg)

    def _job_done(self, job, outcome: str, err: BaseException | None) -> None:
        if outcome in ("error", "missing-action"):
            why = str(err) if err else f"no action {job.action!r}"  # job.last_result is the run before this one
            self.events.emit("job_failed", key=job.key, outcome=outcome, error=why[:300])

    def close(self) -> None:
        if self._stop is not None:  # the assistant itself is stopping (not a `kurooto` command): last words
            self.jobs.halt()  # running AI requests stop where they are; they run again at the next start
            for m in self.enabled():
                down = getattr(m, "shutdown", None)  # e.g. Notes sync sends up what's left
                if down:
                    try:
                        down()
                    except Exception as e:
                        self.events.emit("module_failed", module=m.id, error=f"at shutdown: {e}"[:300])
        self.scheduler.close()
        self.jobs.close()
        from kurooto.core import mcphub  # (0.10.3) the MCP servers' programs end with it

        mcphub.stop_all(self)
        if self.__dict__.get("_boxes"):  # (0.15.0) the plugins it made for itself end with it
            from kurooto.selfbuild import box

            box.stop_all(self)
        from kurooto.providers.claude import close_sessions  # (brain.claude.session) its kept programs end

        close_sessions()
        from kurooto.core import ledger

        ledger.close(self)
