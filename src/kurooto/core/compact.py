"""Long chats keep their beginning (0.10.3, chat.compact): a chat's request carries its latest turns that fit
SESSION_CHARS (modules/chat.py); before 0.10.3 everything older simply fell out. Now the turns that no longer fit are
folded into a running summary of the chat, and each request starts with that summary, then the latest turns in full.

    when       after a turn is kept in a chat (Chat.record_turn, session_turn): once the turns outside the window that
               the summary doesn't cover yet reach FOLD_MIN characters, or the oldest of them is about to be dropped
               (SESSION_KEEP)
    who        the offline helper's model on this computer when it's ready (core/helper.py); else one quiet, text-only,
               low-effort request in the "chk" lane to the chat's own AI (its brain and model when it has them), with
               the then-action chat.compacted
    what       the summary so far plus those turns, asked for SUMMARY_MAX characters at most: decisions, facts, open
               questions, names of files and things referred to later
    kept       <state>/chat/sessions/<id>.summary.json {"text", "upto" (the time of the last turn folded in), "at"};
               /new and deleting the chat remove it

Kurooto's own chat and Telegram keep their 2-hour window and get no summary. Turned off, the summary isn't made or
sent (one already made stays until the chat is cleared). Nothing goes anywhere new: the chat's turns go to the chat's
own AI, as they did with each message."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App


FOLD_MIN = 3000  # characters of turns outside the window before they're folded into the summary
SUMMARY_MAX = 3000  # characters of summary at most
FOLD_CHARS = 24000  # of turns (the oldest first) sent in one fold
THEN = "chat.compacted"


def on(app: App) -> bool:
    return app.settings.get("chat.compact") is not False


def summary_file(chat, sid: str) -> Path:
    return chat.dir / "sessions" / f"{sid}.summary.json"


def summary(chat, sid: str) -> dict:
    """{"text", "upto"} or {} for a chat with none."""
    d = jload(summary_file(chat, sid), {}) or {}
    return d if isinstance(d, dict) and str(d.get("text") or "").strip() else {}


def forget(chat, sid: str) -> None:
    summary_file(chat, sid).unlink(missing_ok=True)


def window(history: list[dict], budget: int) -> int:
    """The index of the first turn that fits the request (the latest ones, `budget` characters at most)."""
    size, start = 0, len(history)
    for i in range(len(history) - 1, -1, -1):
        h = history[i]
        size += len(str(h.get("user") or "")) + len(str(h.get("assistant") or ""))
        if size > budget:
            break
        start = i
    return start


def line(chat, sid: str, history: list[dict], start: int) -> str:
    """What goes before the latest turns: the summary, when the chat has turns that don't fit and one was made."""
    if start <= 0 or not on(chat.app):
        return ""
    s = summary(chat, sid)
    return f"Earlier in this chat (a summary of the turns before the ones below):\n{s['text'].strip()}" if s else ""


def unfolded(chat, sid: str, history: list[dict], budget: int) -> list[dict]:
    """The turns outside the window that the summary doesn't cover yet, oldest first."""
    upto = float(summary(chat, sid).get("upto") or 0)
    return [h for h in history[: window(history, budget)] if float(h.get("at") or 0) > upto]


def fits(turns: list[dict]) -> list[dict]:
    """The oldest turns that fit one fold (FOLD_CHARS), at least one."""
    out, size = [], 0
    for h in turns:
        size += len(str(h.get("user") or "")) + len(str(h.get("assistant") or ""))
        if out and size > FOLD_CHARS:
            break
        out.append(h)
    return out


def prompt(old: str, turns: list[dict]) -> str:
    said = "".join(f"They: {h.get('user', '')}\nYou: {h.get('assistant', '')}\n\n" for h in turns)[: FOLD_CHARS + 2000]
    return (
        "Keep a running summary of a long chat, so later turns can follow on from what was said earlier. Merge the "
        "summary so far with the turns below into one summary of at most 2500 characters: decisions made, facts and "
        "numbers they gave, what they're working on, open questions, files and names referred to. Plain sentences or "
        "short bullets; no preamble.\n\n"
        f"The summary so far:\n{old.strip() or '(none yet)'}\n\nThe turns to fold in:\n{said.strip()}"
    )


def maybe(app: App, chat, sid: str, budget: int, keep: int) -> bool:
    """After a turn is kept: fold the turns that fell out of the window into the summary when they're enough, or about
    to be dropped. True when a fold started."""
    if not on(app) or not sid or sid == "main":
        return False
    history = [h for h in jload(chat.session_file(sid), []) or [] if isinstance(h, dict)]
    turns = unfolded(chat, sid, history, budget)
    if not turns:
        return False
    chars = sum(len(str(h.get("user") or "")) + len(str(h.get("assistant") or "")) for h in turns)
    if chars < FOLD_MIN and len(history) < keep - 2:
        return False
    turns = fits(turns)  # one fold at a time: the rest go in the next one
    upto = float(turns[-1].get("at") or 0)
    if float((jload(summary_file(chat, sid), {}) or {}).get("asking") or 0) >= upto:
        return False  # this fold is asked already
    text = prompt(str(summary(chat, sid).get("text") or ""), turns)
    helper = getattr(app, "helper", None)
    if helper is not None and helper.ready():
        got = helper.text(text, 700, 90.0)
        if got:
            save(chat, sid, got, upto)
            return True
    d = jload(summary_file(chat, sid), {}) or {}
    d["asking"] = upto
    jsave(summary_file(chat, sid), d)
    calls = app.modules.get("calls")
    row = calls.sessions.get(sid) if calls is not None and hasattr(calls, "sessions") else None
    app.jobs.submit(
        text, title="Summing up a long chat", effort="low", quiet=True, text_only=True, lane="chk", then=THEN,
        then_payload={"session": sid, "upto": upto},
        brain=str((row or {}).get("brain") or "") or None, model=str((row or {}).get("model") or "") or None,
    )  # fmt: skip
    return True


def save(chat, sid: str, text: str, upto: float) -> None:
    text = str(text or "").strip()
    if not text:
        return
    if len(text) > SUMMARY_MAX:
        text = text[:SUMMARY_MAX].rsplit("\n", 1)[0].rstrip() + "\n[…]"
    jsave(summary_file(chat, sid), {"text": text, "upto": upto, "at": time.time()})
    chat.app.events.emit("chat_compacted", chars=len(text))


def compacted(app: App, job, result, payload: dict) -> None:
    """(then-action THEN) The AI's summary."""
    chat = app.modules.get("chat")
    sid = str(payload.get("session") or "")
    if chat is None or not sid:
        return
    if not getattr(result, "ok", False) or not getattr(result, "text", ""):
        d = jload(summary_file(chat, sid), {}) or {}
        d.pop("asking", None)  # asked again after the next turn
        jsave(summary_file(chat, sid), d)
        return
    if chat._session_lives(sid):
        save(chat, sid, str(result.text), float(payload.get("upto") or 0))
