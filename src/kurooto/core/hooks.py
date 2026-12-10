"""Hooks (0.10.3, hooks.on): your own commands, run when the AI uses a tool or an AI request ends, as Claude Code's
hooks are: "run my formatter after every note the AI edits", "refuse writes outside ~/thesis", "log every request".

    hooks.list   [{"when": "before_tool" | "after_tool" | "job_end", "match": "edit_note|write_*", "run": ["cmd", ...]}]
                 match: tool names (before_tool, after_tool) or AI ids (job_end), "|" between choices, * and ?
                 as wildcards; empty or "*" matches everything

What a hook gets: one JSON object on its standard input (and KUROOTO_HOOK=<when> in its environment):
    before_tool  {"tool", "args", "job"}                 exit 2: the tool isn't run; what the hook printed (or a
                                                         line saying a hook refused it) is the tool's result, so the
                                                         AI reads why. Any other exit: it runs.
    after_tool   {"tool", "args", "job", "result"}       what it prints is ignored
    job_end      {"job", "title", "ok", "brain", "model", "seconds", "answer"}   (the answer's first 4000 characters)
Each hook gets TIMEOUT_S; one that's slow or fails is logged (event hook_failed) and never blocks the AI, except a
before_tool hook that exits 2. They run in Kurooto's state folder, as you, with your environment. Only you add them
(settings, or the dashboard's Settings), never the AI. Turned off, none runs."""

from __future__ import annotations

import fnmatch
import json
import os
import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.app import App

WHENS = ("before_tool", "after_tool", "job_end")
TIMEOUT_S = 10
SAY_MAX = 2000
BLOCK = 2  # a before_tool hook's exit code that stops the tool


def on(app: App) -> bool:
    return app.settings.get("hooks.on") is not False


def hooks(app: App, when: str) -> list[dict]:
    raw = app.settings.get("hooks.list") or []
    out = []
    for h in raw if isinstance(raw, list) else []:
        run = h.get("run") if isinstance(h, dict) else None
        if h.get("when") == when and isinstance(run, list) and run and all(isinstance(x, str) for x in run):
            out.append(h)
    return out


def matches(pattern, name: str) -> bool:
    p = str(pattern or "*").strip() or "*"
    return any(fnmatch.fnmatchcase(name or "", x.strip()) for x in p.split("|"))


def _run(app: App, h: dict, when: str, payload: dict) -> tuple[int, str]:
    """(exit code, what it printed); (-1, "") when it couldn't run or took too long."""
    try:
        r = subprocess.run(  # noqa: S603 (a command you set in hooks.list)
            h["run"], input=json.dumps(payload, ensure_ascii=False, default=str), capture_output=True, text=True,
            timeout=TIMEOUT_S, cwd=str(app.paths.state), env={**os.environ, "KUROOTO_HOOK": when},
        )  # fmt: skip
    except (OSError, subprocess.SubprocessError) as e:
        app.events.emit("hook_failed", when=when, error=f"{type(e).__name__}"[:60])
        return -1, ""
    if r.returncode not in (0, BLOCK):
        app.events.emit("hook_failed", when=when, code=r.returncode)
    return r.returncode, (r.stdout or "").strip()[:SAY_MAX]


def before_tool(app: App, name: str, args: dict, job: str | None) -> str | None:
    """None to go on, or the result the AI gets instead (a hook exited 2)."""
    if not on(app):
        return None
    for h in hooks(app, "before_tool"):
        if matches(h.get("match"), name):
            code, out = _run(app, h, "before_tool", {"tool": name, "args": args, "job": job or ""})
            if code == BLOCK:
                app.events.emit("hook_blocked", tool=name)
                return out or f"A hook of theirs stopped {name} (hooks.list). Don't try it another way; say so."
    return None


def after_tool(app: App, name: str, args: dict, job: str | None, result) -> None:
    if not on(app):
        return
    for h in hooks(app, "after_tool"):
        if matches(h.get("match"), name):
            text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
            _run(app, h, "after_tool", {"tool": name, "args": args, "job": job or "", "result": text[:4000]})


def job_end(app: App, job, ok: bool, brain: str | None, model: str | None, seconds: float) -> None:
    if not on(app) or job is None:
        return
    for h in hooks(app, "job_end"):
        if matches(h.get("match"), brain or ""):
            _run(app, h, "job_end", {"job": job.id, "title": job.title, "ok": ok, "brain": brain or "",
                                     "model": model or "", "seconds": seconds,
                                     "answer": str(job.result or "")[:4000]})  # fmt: skip
