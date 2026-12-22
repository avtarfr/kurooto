"""The phone app's chats ("sessions", 0.8.10): besides the chat with Kurooto itself (id "main", always there, where
Kurooto's own messages land), each session is a separate AI conversation whose context carries over for as long as
it lives (modules/chat.py keeps each one's turns), like an AI web app. Telegram and "main" keep the old 2-hour window.

Kept in <state>/calls/sessions.json: {"rev", "sessions": {id: {id, title, created, updated, pinned, last, read,
named, project}}}. An id is 16 hex characters the phone makes (so it can start a chat with the computer off) or "main";
(0.9.1) the Desk chat (DESK, calls.chat_desk) has a fixed one of that shape and holds what you said at the desk. A
session's title is its first message's first words, or with calls.chat_titles = "ai" a short title the AI writes
after the first answer; a title you gave it (session.rename) is never replaced. The list, with the commands from
/help, goes to the call line (op "chat-sessions") after each change, so a phone can catch up with the computer off;
the call line keeps each session's last 50 messages (worker.js). calls.chat_sessions off: everything is "main" again
and the session ops are refused (the sessions and their context stay until it's back on).

(0.10.0) A session may belong to one project (core/projectspace.py): `project` is its slug, set when the chat is made
(session.new with `project`) or later (session.project, "" clears it). The request of a chat in a project is told the
project's instructions, memory and files and has its tools; chats are listed with `project` and `project_title`
(both "" for a chat in none, and with projects.chat.on off, when a project chat is a normal chat again). The app
changes for it come in 0.10.1; the field is in the protocol already.

The protocol is in docs/wiki/dev/calls-and-phone.md ("The chat's protocol")."""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from kurooto.core.lock import Lock
from kurooto.core.state import jload, jsave
from kurooto.providers.base import DEEP

if TYPE_CHECKING:
    from kurooto.modules.calls import Calls

MAIN = "main"
SID = re.compile(r"[0-9a-f]{16}")
# (0.9.1, calls.chat_desk) the Desk chat: what you say at the desk (spoken, Live, the board's talk box) as one chat. A
# fixed id of the same shape as the phone's own (16 hex), so the call line and the apps take it as any other chat
DESK = "de5c000000000000"
DESK_TITLE = "Desk"
MAX = 200  # sessions at most (main included; 0.13.0: threads are sessions too)
TITLE_MAX = 80
LAST_MAX = 120
WORDS = 6  # a title from the first message: this many words at most
COMMANDS_MAX = 300
BRAINS_S = 60.0  # (0.10.2) the AIs the app may pick are checked again after this long


def _clip(s: str, n: int) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def first_words(text: str) -> str:
    """A title from a message: its first few words, without Markdown marks."""
    words = re.sub(r"[*_`#>\[\]]+", "", str(text or "")).split()
    return _clip(" ".join(words[:WORDS]), 40)


MODEL = re.compile(r"[\w.:/-]{1,80}")  # (0.10.1) a model id a chat may name
EFFORTS = ("", "low", "medium", "high")  # (0.10.0) a chat's effort: "" lets Kurooto decide (providers/effort.py)


class Sessions:
    def __init__(self, calls: Calls):
        self.calls = calls
        self.app = calls.app
        self.file = calls.dir / "sessions.json"
        self._brains: list[dict] = []  # (0.10.2) pickable(): the AIs a chat can pick, asked at most once a minute
        self._brains_at = 0.0
        self.dirty = False  # a change the call line hasn't heard yet (sent again by flush). Nothing goes at start:
        # the line gets the list with the first change or the app's first `sync`, so nothing of it leaves unless used

    def on(self) -> bool:
        return bool(self.calls.setting("chat_sessions"))

    def desk_on(self) -> bool:
        """(0.9.1) The Desk chat: calls.chat_desk, inside separate chats (calls.chat_sessions)."""
        return self.on() and bool(self.calls.setting("chat_desk"))

    def ensure_desk(self) -> bool:
        """The Desk chat's row, made the first time something is said at the desk. False with it off."""
        if not self.desk_on():
            return False
        with self._lock():
            d = self._load()
            if DESK in d["sessions"]:
                return True
            if len(d["sessions"]) >= MAX:
                return False
            t = int(time.time())
            d["sessions"][DESK] = {"id": DESK, "title": DESK_TITLE, "created": t, "updated": t, "pinned": False,
                                   "last": "", "read": "", "named": "fixed"}  # fmt: skip
            self._save(d)
        self.push()
        return True

    def _lock(self):
        return Lock(self.app.paths.state, "calls-sessions")

    def _main(self, t: float) -> dict:
        return {"id": MAIN, "title": self.app.name or "Kurooto", "created": int(t), "updated": int(t), "pinned": True,
                "last": "", "read": "", "named": "fixed"}  # fmt: skip

    def _load(self) -> dict:
        d = jload(self.file, {}) or {}
        rows = {
            k: v
            for k, v in (d.get("sessions") or {}).items()
            if isinstance(v, dict) and (k == MAIN or SID.fullmatch(k))
        }
        if MAIN not in rows:
            rows[MAIN] = self._main(time.time())
        rows[MAIN]["title"] = self.app.name or "Kurooto"  # Kurooto's own chat carries the assistant's name
        return {"rev": int(d.get("rev") or 0), "sessions": rows}

    def _save(self, d: dict) -> None:
        d["rev"] = int(d.get("rev") or 0) + 1
        jsave(self.file, d)
        self.dirty = True

    # ------------------------------------------------------------------------------------- reading
    def norm(self, sid) -> str | None:
        """The session a message belongs to: "main" for none (old app versions) or with sessions off; None for an
        id that can't be one."""
        sid = str(sid or "").strip()
        if not sid or sid == MAIN or not self.on():
            return MAIN
        return sid if SID.fullmatch(sid) else None

    def get(self, sid: str) -> dict | None:
        return self._load()["sessions"].get(sid)

    def listing(self) -> list[dict]:
        """For the phone: main first, then pinned, then the latest."""
        rows = list(self._load()["sessions"].values()) if self.on() else [self._load()["sessions"][MAIN]]
        if not self.desk_on():  # (0.9.1) the Desk chat stays out of sight with calls.chat_desk off (kept until back on)
            rows = [r for r in rows if r["id"] != DESK]
        rows.sort(key=lambda r: (r["id"] != MAIN, not r.get("pinned"), -int(r.get("updated") or 0)))
        keys = ("id", "title", "created", "updated", "pinned", "last", "read")
        out = [{k: r.get(k, "" if k in ("title", "last", "read") else 0) for k in keys} for r in rows]
        titles = self._project_titles() if any(r.get("project") for r in rows) else {}
        roles = self._roles()
        for o, r in zip(out, rows, strict=True):  # (0.10.0) the project a chat belongs to, "" for none
            slug = str(r.get("project") or "")
            o["project"] = slug if slug in titles else ""
            o["project_title"] = titles.get(slug, "")
            o["brain"], o["effort"] = str(r.get("brain") or ""), str(r.get("effort") or "")  # (0.10.0) "" the default
            o["model"] = str(r.get("model") or "")  # (0.10.1) a model of that AI, "" the effort's own
            o["fresh"] = bool(r.get("fresh"))  # (0.12.1) none of your notes or memory in it
            o.update(roles.get(r["id"]) or {"role": "", "state": ""})  # (0.13.0) a project's main chat, a thread
            o["archived"] = bool(r.get("archived"))  # (0.10.0, dashboard.chat_archive) out of the dashboard's list
        return out

    def _roles(self) -> dict[str, dict]:
        """(0.13.0) {chat: {role: main | thread | agent, state}} for projects with threads (kurooto/crew)."""
        from kurooto.crew import view

        try:
            return view.roles(self.app)
        except Exception as e:  # the list of chats never waits on them
            self.app.events.emit("threads_view_failed", error=f"{type(e).__name__}: {e}"[:200])
            return {}

    def _project_titles(self) -> dict[str, str]:
        """slug -> title of the projects chats may be in; {} with projects.chat.on off."""
        from kurooto.core import projectspace

        if not projectspace.on(self.app):
            return {}
        try:
            return {k: v["title"] for k, v in projectspace.projects(self.app).items()}
        except Exception:
            return {}

    def commands(self) -> list[dict]:
        """The commands the "/" list offers, as Telegram's menu has them (/help, each feature's that's on, skills)."""
        tg = self.app.modules.get("telegram")
        try:
            menu = tg.menu(COMMANDS_MAX) if tg is not None else []
        except Exception:
            menu = []
        return [{"name": m["command"], "help": m["description"]} for m in menu][:COMMANDS_MAX]

    def message(self, commands: bool = True) -> dict:
        """The `kind: "sessions"` message."""
        out: dict = {"kind": "sessions", "srev": self._load()["rev"], "sessions": self.listing()}
        if commands:
            out["commands"] = self.commands()
        out["switches"] = {k: bool(self.calls.setting(k)) for k in ("chat_sessions", "chat_files_inline", "chat_edit")}
        s = self.app.settings  # (0.9.1) what the phone may send: its place names (L60), its other calls (L87)
        out["switches"]["place_names"] = bool(s.get("reminders.places") and s.get("reminders.place_names"))
        out["switches"]["phone_busy"] = bool(s.get("calls.phone_busy") or s.get("voice.listen.phone_call"))
        # (0.10.2) what the app's chat menus may offer: a chat's project, its AI, archive, ask again
        from kurooto.core import projectspace

        out["switches"]["chat_projects"] = projectspace.on(self.app)
        from kurooto import crew

        out["switches"]["threads"] = crew.on(self.app)  # (0.13.0) the app's Threads sheet
        out["switches"]["chat_pick_brain"] = s.get("chat.pick_brain") is not False
        out["switches"]["chat_archive"] = s.get("dashboard.chat_archive") is not False
        out["switches"]["chat_again"] = s.get("dashboard.chat_again") is not False
        out["switches"]["chat_compare"] = s.get("dashboard.chat_compare") is not False  # (0.10.3) the app's catch-up
        out["switches"]["chat_inspect"] = s.get("jobs.inspect") is not False
        out["switches"]["chat_handoff"] = s.get("chat.handoff") is not False
        if commands:  # (0.10.2) the projects a chat can be in and the AIs it can pick, for the app's menus
            out["projects"], out["brains"] = self.pickable()
        return out

    def pickable(self) -> tuple[list[dict], list[dict]]:
        """(0.10.2) The projects ([{slug, title}]) and the AIs ([{id, label, main, models}]) the app's chat menus
        offer, as the dashboard's Chat page has them; the AIs are asked whether they're available at most once a
        minute (an agent program's check can take a moment)."""
        from kurooto.web.chat_api import _brains, _projects

        t = time.time()
        if t - self._brains_at > BRAINS_S:
            try:
                self._brains = _brains(self.app)
            except Exception:
                self._brains = []
            self._brains_at = t
        return _projects(self.app), list(self._brains)

    def push(self, quiet: bool = False) -> bool:
        """The list (and the commands) to the call line, which keeps it and tells the phones (quiet: only the ones
        connected straight to it, no push notification: a read mark)."""
        m = self.message()
        self.calls.chat.live("sessions")  # the dashboard's Chat page asks for the list again

        def done(res):
            if res and not res.get("error"):
                self.dirty = False

        return self.calls.connector.admin_later(
            "chat-sessions",
            then=done,
            rev=m["srev"],
            sessions=m["sessions"],
            commands=m["commands"],
            switches=m["switches"],
            projects=m.get("projects", []),
            brains=m.get("brains", []),
            quiet=quiet,
        )

    # ------------------------------------------------------------------------------------- changing
    def touch(self, sid: str, m: dict) -> bool:
        """A message in a session: its last line and time; a session the computer hasn't heard of yet (made on the
        phone while it was off, its session.new lost) is made now, titled from this message. True if it was new."""
        with self._lock():
            d = self._load()
            rows = d["sessions"]
            new = sid not in rows
            if new:
                if len(rows) >= MAX or m.get("from") != "you":
                    return False
                rows[sid] = {"id": sid, "title": "", "created": int(m.get("at") or time.time()), "pinned": False,
                             "read": "", "named": ""}  # fmt: skip
            r = rows[sid]
            r["updated"] = int(m.get("at") or time.time())
            r["last"] = _clip(m.get("text") or (m.get("file") or {}).get("name") or "", LAST_MAX)
            r.pop("archived", None)  # (0.10.0) a new message brings an archived chat back to the list
            named = False
            if not r.get("title") and m.get("from") == "you":
                r["title"] = first_words(m.get("text") or "") or _clip((m.get("file") or {}).get("name") or "", 40)
                r["named"] = "words" if r["title"] else ""
                named = bool(r["title"])
            if new or named:
                self._save(d)  # a new chat or a new title: the call line hears (pushed below)
            else:  # the last line changes with every message: the call line keeps its own (worker.js chatSay)
                jsave(self.file, d)
        if new or named:
            self.push()
        return new

    def valid_project(self, project: str) -> tuple[str, str]:
        """(the slug, "") for a project a chat may be in, or ("", why not). "" asks for none."""
        project = str(project or "").strip()
        if not project:
            return "", ""
        from kurooto.core import projectspace

        if not projectspace.on(self.app):
            return "", "Projects are off (Settings: projects.chat.on)."
        rec = projectspace.find(self.app, project)
        return (rec["slug"], "") if rec else ("", f"There's no project {project}.")

    def fresh(self, sid: str) -> bool:
        """(0.12.1, chat.fresh) A chat whose AI gets none of your notes, memory or profile (modules/chat.py)."""
        row = self.get(sid) if sid and sid != MAIN else None
        return bool(row and row.get("fresh"))

    def new(self, sid: str, title: str = "", project: str = "", fresh: bool = False) -> tuple[bool, str]:
        if fresh and self.app.settings.get("chat.fresh") is False:
            return False, "Fresh chats are off (Settings: chat.fresh)."
        if fresh and project:
            return False, "A fresh chat has no notes or memory, so it can't be in a project."
        if sid == MAIN or not SID.fullmatch(sid or ""):
            return False, "That isn't a new chat's id."
        slug, why = self.valid_project(project)
        if why:
            return False, why
        with self._lock():
            d = self._load()
            rows = d["sessions"]
            if sid in rows:  # sent again (the phone retried): the same chat
                return True, "That chat is there already."
            if len(rows) >= MAX:
                return False, f"You have {MAX} chats; delete one first."
            t = int(time.time())
            title = _clip(title, TITLE_MAX)
            rows[sid] = {"id": sid, "title": title, "created": t, "updated": t, "pinned": False, "last": "",
                         "read": "", "named": "you" if title else ""}  # fmt: skip
            if slug:
                rows[sid]["project"] = slug
            if fresh:
                rows[sid]["fresh"] = True
            self._save(d)
        self.app.events.emit("chat_session", op="new")
        self.push()
        return True, "Fresh chat: it knows nothing about you." if fresh else "New chat."

    def rename(self, sid: str, title: str) -> tuple[bool, str]:
        title = _clip(title, TITLE_MAX)
        if not title:
            return False, "A chat needs a name."
        if sid == MAIN:
            return False, "Kurooto's own chat keeps its name."
        if sid == DESK:
            return False, "The Desk chat keeps its name."
        return self._change(sid, {"title": title, "named": "you"}, "Renamed.")

    def set_project(self, sid: str, project: str) -> tuple[bool, str]:
        """(0.10.0, op session.project) The chat's project, or none with "". The chat keeps its history; its next
        request is made in that project. Kurooto's own chat is scoped with /project use instead."""
        if sid == MAIN:
            return False, "Kurooto's own chat is scoped with /project use <name>."
        if project and self.fresh(sid):
            return False, "A fresh chat has no notes or memory, so it can't be in a project."
        slug, why = self.valid_project(project)
        if why:
            return False, why
        return self._change(sid, {"project": slug}, "In that project." if slug else "Out of its project.")

    def set_brain(self, sid: str, brain: str, effort: str, model: str = "") -> tuple[bool, str]:
        """(0.10.0, op session.brain, chat.pick_brain) Which AI answers in this chat and how hard it thinks: a brain id
        Kurooto offers (providers.choices) or "" for your main AI; "low", "medium", "high" or "" for "decide". Kurooto's
        own chat is shared with Telegram, so it takes an @name per message instead."""
        from kurooto import providers

        if self.app.settings.get("chat.pick_brain") is False:
            return False, "Picking the AI per chat is off (Settings: chat.pick_brain)."
        if sid == MAIN:
            return False, "Kurooto's own chat follows your main AI; start a message with @claude, @gemini ... instead."
        brain, effort = str(brain or "").strip(), str(effort or "").strip().lower()
        if brain and brain not in providers.choices(self.app):
            return False, f"There's no AI {brain} to pick."
        deep = effort in DEEP and self.app.settings.get("brain.claude.efforts_extra") is not False
        if deep:  # (0.10.4) xhigh and max are Claude Code's: its chat, or your main AI when that's it
            whose = brain or str(self.app.settings.get("brain.main") or "")
            deep = whose.split(":")[0] == "claude"
        if effort not in EFFORTS and not deep:
            return False, "How hard it thinks: low, medium, high (Claude Code: xhigh, max), or empty to let it decide."
        model = str(model or "").strip()
        if model and (not brain or not MODEL.fullmatch(model)):  # (0.10.1) a model belongs to an AI you picked
            return False, "Pick the AI first; a model's name is letters, digits and . : / _ - only."
        said = f"This chat: {providers.label(brain) if brain else 'your main AI'}" + (f" ({model})" if model else "")
        said += f", {effort}." if effort else "."
        return self._change(sid, {"brain": brain, "effort": effort, "model": model}, said)

    def archive(self, sid: str, on: bool) -> tuple[bool, str]:
        """(0.10.0, op session.archive, dashboard.chat_archive) Out of the dashboard's list of chats (or back): kept
        with its messages and its AI context; a new message in it brings it back."""
        if self.app.settings.get("dashboard.chat_archive") is False:
            return False, "Archiving chats is off (Settings: dashboard.chat_archive)."
        if sid in (MAIN, DESK):
            return False, "Kurooto's own chat and the Desk chat stay in the list."
        return self._change(sid, {"archived": bool(on)}, "Archived." if on else "Back in the list.")

    def pin(self, sid: str, on: bool) -> tuple[bool, str]:
        if sid == MAIN:
            return True, "Kurooto's own chat is always first."
        return self._change(sid, {"pinned": bool(on)}, "Pinned." if on else "Unpinned.")

    def read(self, sid: str, upto: str) -> tuple[bool, str]:
        return self._change(sid, {"read": str(upto or "")[:16]}, "", quiet=True)

    def _change(self, sid: str, fields: dict, said: str, quiet: bool = False) -> tuple[bool, str]:
        with self._lock():
            d = self._load()
            r = d["sessions"].get(sid)
            if r is None:
                return False, "There's no such chat."
            r.update(fields)
            self._save(d)
        self.push(quiet=quiet)
        return True, said

    def delete(self, sid: str) -> tuple[bool, str]:
        """The chat, its AI context and its messages here go; files sent in it stay where they were saved."""
        if sid == MAIN:
            return False, "Kurooto's own chat can't be deleted."
        with self._lock():
            d = self._load()
            if d["sessions"].pop(sid, None) is None:
                return True, "That chat is gone already."
            self._save(d)
        chat = self.app.modules.get("chat")
        if chat is not None and hasattr(chat, "forget_session"):
            chat.forget_session(sid)
        self.calls.chat.drop_session(sid)
        self.app.events.emit("chat_session", op="delete")
        self.push()
        return True, "Deleted."

    def set_title(self, sid: str, title: str, how: str) -> bool:
        """A title the AI wrote (how "ai"): kept only while you haven't named the chat yourself."""
        title = _clip(title, TITLE_MAX)
        with self._lock():
            d = self._load()
            r = d["sessions"].get(sid)
            if not title or r is None or r.get("named") in ("you", "fixed"):
                return False
            r.update(title=title, named=how)
            self._save(d)
        self.push()
        return True

    # --------------------------------------------------------------------------------------- titles
    def first_answer(self, sid: str, user: str, reply: str) -> str | None:
        """The first answer in a session: with calls.chat_titles = "ai", a short AI request names it (quiet, text
        only; the title lands through the then-action calls.chat_title). The job's id, or None."""
        if sid == MAIN or str(self.calls.setting("chat_titles") or "") != "ai":
            return None
        r = self.get(sid)
        if r is None or r.get("fresh") or r.get("named") in ("you", "fixed", "ai"):
            return None
        prompt = (
            "Write a short title (at most 6 words, no quotes, no full stop) for a chat that starts like this. "
            f"Answer with the title only.\n\nUser: {user[:600]}\n\nAssistant: {reply[:600]}"
        )
        return self.app.jobs.submit(prompt, title="A chat's title", effort="low", quiet=True, text_only=True,
                                    lane="chk", then="calls.chat_title", then_payload={"session": sid})  # fmt: skip

    def titled(self, job, result, payload: dict) -> None:
        """(then-action calls.chat_title) The AI's title, its first line without quotes."""
        if not getattr(result, "ok", False) or not getattr(result, "text", ""):
            return
        line = next((x for x in str(result.text).splitlines() if x.strip()), "")
        title = line.strip().strip("\"'“”‘’*#").rstrip(".").strip()
        self.set_title(str(payload.get("session") or ""), title, "ai")
