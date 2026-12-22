"""Work a command starts stays in the chat it was asked in (0.12.1): /plan, /loop, /agents, /compete and /ring.

    note(app, msg)       where it was asked: {"reply_to", "session"}, kept with the work, so it outlives a restart
    context(app, chat)   what was last said in that chat, for the AIs that do the work (chat.commands_see)
    say(app, chat, ..)   a message there, with buttons
    show(app, chat, ..)  a line there that changes in place as the work goes on
    submit(app, chat..)  an ordinary request whose answer is a turn of that chat
    keep(app, chat, ..)  what was asked and what came of it, as a turn of that chat: "do the second one" works after it

A chat is None for work asked for elsewhere (a button on a page): messages then go to Kurooto's own chat."""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

SEEN = 8000  # characters of the chat the work starts with
KEPT = 4000  # of each side of a turn kept in the chat's history
FRESH = "A fresh chat only talks: it can't use your files or tools. Ask in one of your usual chats."


def note(app: App, msg) -> dict:
    from kurooto.modules.calls.sessions import MAIN

    sid = str(getattr(msg, "session", "") or "")
    ref = getattr(msg, "message_id", None)
    return {"reply_to": None if ref is None else ref, "session": "" if sid == MAIN else sid}


def _chat(app: App):
    return app.modules.get("chat")


def fresh(app: App, chat: dict | None) -> bool:
    c = _chat(app)
    return bool(chat and chat.get("session") and c is not None and c.is_fresh(chat["session"]))


def _file(app: App, chat: dict):
    c = _chat(app)
    return c.session_file(chat["session"]) if chat.get("session") else c.history_file


def context(app: App, chat: dict | None) -> str:
    """ "What was said in this chat so far: ..." or ""."""
    if not chat or _chat(app) is None or app.settings.get("chat.commands_see") is False:
        return ""
    turns = [h for h in jload(_file(app, chat), []) or [] if isinstance(h, dict)]
    out, size = [], 0
    for h in reversed(turns):
        t = f"Them: {h.get('user', '')}\nKurooto: {h.get('assistant', '')}"
        if out and size + len(t) > SEEN:
            break
        out.append(t[-SEEN:])
        size += len(t)
    if not out:
        return ""
    return "What was said in this chat so far, for what they refer to:\n" + "\n".join(reversed(out)) + "\n\n"


def say(app: App, chat: dict | None, text: str, buttons=None):
    kw = {"buttons": buttons} if buttons else {}
    return app.notify(text, kind="result", why="asked", reply_to=(chat or {}).get("reply_to"), **kw)


def show(app: App, chat: dict | None, ref, text: str, buttons=None):
    """The work's own line: changed in place where that can be done. The ref to change next time."""
    from kurooto.core.notify import Message

    if ref is None:
        return say(app, chat, text, buttons) or "-"  # "-": sent where it can't be changed, so said once
    if ref == "-":
        return ref
    app.notifier.edit(ref, Message(text=text, kind="result", buttons=buttons or None))
    return ref


def submit(app: App, chat: dict | None, prompt: str, turn: bool = True, **kw) -> str:
    """A request made in that chat: its project goes with it, and its answer lands there and in its history.
    turn=False: a step of the work (a loop's round, a sub-agent's part); its answer isn't a turn of the chat."""
    from kurooto.modules.base import Incoming

    c, chat = _chat(app), chat or {}
    sid = chat.get("session") or ""
    if c is not None:
        project, _ = c._project_of(Incoming(text="", session=sid), sid)
        if project:
            kw["project"] = project
    jid = app.jobs.submit(prompt, reply_to=chat.get("reply_to") if turn else None, **kw)
    if c is not None and turn:
        c.own(jid)
        if sid:
            c._job_session(jid, sid)
    return jid


def keep(app: App, chat: dict | None, asked: str, answer: str) -> None:
    c = _chat(app)
    if c is None or chat is None or not str(answer).strip():
        return
    sid = chat.get("session") or ""
    if sid and not c._session_lives(sid):  # deleted meanwhile
        return
    f = _file(app, chat)
    turns = jload(f, []) or []
    turns.append(
        {"user": asked[:KEPT], "assistant": re.sub(r"\n{3,}", "\n\n", str(answer))[:KEPT].strip(), "at": time.time()}
    )
    f.parent.mkdir(parents=True, exist_ok=True)
    jsave(f, turns[-(200 if sid else 10) :])
