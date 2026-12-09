"""(0.10.1, brain.claude.ask_permission) Approvals from anywhere: when Claude Code, working on one of your requests,
wants to do something its run isn't allowed to (a command outside the harmless ones, a file outside its folders), it
asks you instead of stopping there. The question is an approval (core/ask.py): Allow, Allow for this run, Deny, on
Telegram, the phone app, the dashboard and your next call; the first answer wins.

How: Claude Code's runs get `--permission-prompt-tool mcp__kurooto__ask_permission` (providers/claude.py), so it calls
this tool, through `kurooto mcp`, for anything it may not do by itself. The answer goes back as Claude Code expects it:
{"behavior": "allow", "updatedInput": ...} or {"behavior": "deny", "message": ...}.

- Only your own requests ask (lane "you"); automatic work nobody waits for is refused as before, and a guest's request
  has no tools at all.
- It waits brain.claude.ask_wait_min (10 minutes); no answer by then is Deny, and so is a request cancelled meanwhile.
- "Allow for this run" allows that tool again, without asking, for the rest of that request (memory only).
- agy has no such hook: its runs keep their allow-list, and what's refused is said in the answer, as before.
"""

from __future__ import annotations

import datetime as dt
import json
import threading
import time
from typing import TYPE_CHECKING

from kurooto.core.config import register_defaults

if TYPE_CHECKING:
    from kurooto.app import App

register_defaults("brain", {"claude.ask_permission": True, "claude.ask_wait_min": 10})

TOOL = "ask_permission"  # Claude Code calls it as mcp__kurooto__ask_permission
ALLOW, ALWAYS, DENY = "Allow", "Allow for this run", "Deny"
POLL_S = 1.0
_allowed: dict[str, set[str]] = {}  # job -> tools allowed for the rest of that run
_lock = threading.Lock()


def on(app: App) -> bool:
    return app.settings.get("brain.claude.ask_permission") is not False


def _what(tool: str, inp: dict) -> str:
    """The thing it wants to do, in a line: the command, the file, the address, else the tool's input."""
    for key in ("command", "file_path", "path", "url", "pattern"):
        if isinstance(inp, dict) and inp.get(key):
            return f"{tool}: {str(inp[key])[:300]}"
    try:
        return f"{tool}: {json.dumps(inp, ensure_ascii=False, default=str)[:300]}"
    except (TypeError, ValueError):
        return tool


def deny(message: str) -> str:
    return json.dumps({"behavior": "deny", "message": message})


def allow(inp: dict) -> str:
    return json.dumps({"behavior": "allow", "updatedInput": inp if isinstance(inp, dict) else {}})


def decide(app: App, job: str | None, args: dict) -> str:
    """Claude Code's permission prompt for one tool use in request `job`: ask the owner and wait; the JSON answer."""
    tool = str((args or {}).get("tool_name") or "a tool")[:80]
    inp = (args or {}).get("input")
    inp = inp if isinstance(inp, dict) else {}
    if not on(app):
        return deny("Asking the owner is off (brain.claude.ask_permission): don't do this; say what you'd need.")
    j = app.jobs.get(job) if job else None
    if j is None or j.status != "running":
        return deny("This isn't one of the owner's running requests.")
    if (j.lane or "you") != "you":
        return deny("Automatic work can't ask the owner for permission: do without it, and say what you'd need.")
    with _lock:
        if tool in _allowed.get(j.id, set()):
            return allow(inp)
    wait = max(1, int(app.settings.get("brain.claude.ask_wait_min") or 10))
    qid = app.ask.approval(
        f"Claude Code, working on “{(j.title or 'your request')[:80]}”, wants to use {_what(tool, inp)}",
        choices=[ALLOW, ALWAYS, DENY],
        source="claude-permission",
        title="Claude Code asks",
        expires=dt.timedelta(minutes=wait),
        why="asked",
        about=tool,
    )
    app.events.emit("permission_asked", tool=tool)
    stop = getattr(app.jobs, "_stops", {}).get(j.id)
    end = time.monotonic() + wait * 60
    while time.monotonic() < end:
        q = app.ask.get(qid) or {}
        if q.get("status") == "answered":
            said = str(q.get("answer") or "").strip().lower()
            if said == ALWAYS.lower():
                with _lock:
                    _allowed.setdefault(j.id, set()).add(tool)
            if said in (ALLOW.lower(), ALWAYS.lower()):
                app.events.emit("permission_answered", tool=tool, allowed=True)
                return allow(inp)
            app.events.emit("permission_answered", tool=tool, allowed=False)
            return deny("The owner said no. Don't try it another way; carry on without it, and say what was left.")
        if q.get("status") not in (None, "open", "later") or (stop is not None and stop.is_set()):
            break
        time.sleep(POLL_S)
    app.ask.expire(qid)
    return deny(f"The owner didn't answer within {wait} minutes: carry on without it, and say what was left.")


def forget(job: str) -> None:
    """The run is over: what it was allowed goes with it."""
    with _lock:
        _allowed.pop(job, None)
