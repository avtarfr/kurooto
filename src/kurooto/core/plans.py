"""Plan, then do (0.10.3, jobs.plan): "/plan migrate my thesis to the new template" first asks your AI for a short
plan, shows it to you with Go / Cancel, and only on Go runs the task, step by step, with checkpoints:

    1. planning   one quiet, text-only request: at most STEPS_MAX numbered steps (then-action jobs.planned)
    2. you        the plan, with Go and Cancel (buttons pln:<id>:go / :no); nothing runs before Go
    3. doing      one request with the task and the plan; its own tool plan_step(n, note) ticks a step off as it goes,
                  and every file it changes is kept by step (core/checkpoints.py: /rewind <job> <step>)
    4. if it stops before the last step (a failure, a limit, a timeout): Continue (pln:<id>:more) starts a request
                  with the steps done and their notes, from the next one

Kept in <state>/plans/<id>.json: the task, the steps, which are done (with notes), the requests. Off: /plan says so."""

from __future__ import annotations

import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto.core import inchat
from kurooto.core.state import jload, jsave
from kurooto.modules.calls.tools import Tool, arg

if TYPE_CHECKING:
    from kurooto.app import App

STEPS_MAX = 8
THEN = "jobs.planned"
STEP = re.compile(r"^\s*(\d{1,2})[.)]\s+(.+)$")


def on(app: App) -> bool:
    return app.settings.get("jobs.plan") is not False


def _file(app: App, pid: str):
    return app.paths.state / "plans" / f"{pid}.json"


def load(app: App, pid: str) -> dict:
    return jload(_file(app, pid), {}) or {}


def save(app: App, plan: dict) -> None:
    jsave(_file(app, plan["id"]), plan)


def steps_of(text: str) -> list[str]:
    """The numbered lines of an answer, in order, at most STEPS_MAX."""
    out = []
    for ln in str(text or "").splitlines():
        m = STEP.match(ln)
        if m:
            out.append(re.sub(r"\*\*|__", "", m[2]).strip()[:300])
    return out[:STEPS_MAX]


def start(app: App, task: str, chat: dict | None = None) -> str:
    """/plan <task>: the planning request."""
    task = task.strip()
    if not on(app):
        return "Planning first is off (Settings: jobs.plan)."
    if len(task) < 8:
        return "What's the task? /plan <what to do>, e.g. /plan tidy my thesis bibliography and fix broken citations."
    if inchat.fresh(app, chat):
        return inchat.FRESH
    pid = uuid.uuid4().hex[:8]
    seen = inchat.context(app, chat)  # (0.12.1) it's asked in a chat: what was said there goes with it
    save(
        app,
        {
            "chat": chat,
            "seen": seen,
            "id": pid,
            "task": task[:4000],
            "steps": [],
            "done": {},
            "jobs": [],
            "made": time.time(),
            "state": "planning",
        },
    )
    prompt = (
        f"{seen}Make a short plan for this task, to be done by an AI with tools on their computer (their notes and "
        f"files). At most {STEPS_MAX} numbered steps, one line each, concrete and checkable, in the order to do them; "
        f"no preamble.\n\nThe task: {task}"
    )
    app.jobs.submit(
        prompt,
        title=f"A plan for: {task[:50]}",
        effort="medium",
        quiet=True,
        text_only=True,
        lane="you",
        then=THEN,
        then_payload={"plan": pid},
    )
    return "Making a plan first; you'll see it with Go and Cancel before anything is done."


def planned(app: App, job, result, payload: dict) -> None:
    """(then-action THEN) The plan to you, with Go and Cancel."""
    plan = load(app, str(payload.get("plan") or ""))
    if not plan:
        return
    steps = steps_of(getattr(result, "text", "")) if getattr(result, "ok", False) else []
    if not steps:
        plan["state"] = "failed"
        save(app, plan)
        inchat.say(
            app, plan.get("chat"), "I couldn't make a plan for that; ask it directly, or /plan it again in other words."
        )
        return
    plan["steps"], plan["state"] = steps, "waiting"
    save(app, plan)
    lines = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    inchat.say(
        app,
        plan.get("chat"),
        f"The plan for “{plan['task'][:80]}”:\n{lines}\n\nGo runs it step by step; each change can be wound back.",
        [[("Go", f"pln:{plan['id']}:go"), ("Cancel", f"pln:{plan['id']}:no")]],
    )


def _prompt(plan: dict) -> str:
    done = plan.get("done") or {}
    lines = []
    for i, s in enumerate(plan["steps"], 1):
        note = done.get(str(i))
        lines.append(f"{i}. {s}" + (f"  [done: {note}]" if note is not None else ""))
    left = [i for i in range(1, len(plan["steps"]) + 1) if str(i) not in done]
    start_at = left[0] if left else len(plan["steps"])
    return (
        f"{plan.get('seen') or ''}Current request:\n{plan['task']}\n\nWork through this plan in order"
        + (f", from step {start_at} (the ones marked done are done)" if done else "")
        + ". After finishing each step, call plan_step with its number and one line on what you did; if a step turns "
        "out wrong, say why in that line and adapt. At the end, say what was done.\n\n" + "\n".join(lines)
    )


def go(app: App, pid: str) -> str:
    plan = load(app, pid)
    if not plan or not plan.get("steps"):
        return "That plan is gone."
    if plan.get("state") in ("running", "done", "cancelled"):
        return {"running": "It's running.", "done": "That plan is done.", "cancelled": "That plan was cancelled."}[
            plan["state"]
        ]
    jid = inchat.submit(  # its answer is a turn of the chat it was asked in
        app,
        plan.get("chat"),
        _prompt(plan),
        title=f"Plan: {plan['task'][:50]}",
        effort="high",
        lane="you",
        then=THEN + "_end",
        then_payload={"plan": pid},
    )
    plan["jobs"].append(jid)
    plan["state"] = "running"
    save(app, plan)
    return f"Going: {len(plan['steps'])} steps. /rewind {jid} <step> winds back what it changed after a step."


def ended(app: App, job, result, payload: dict) -> None:
    """(then-action THEN_end) Stopped before the last step: Continue is offered."""
    plan = load(app, str(payload.get("plan") or ""))
    if not plan:
        return
    left = len(plan["steps"]) - len(plan.get("done") or {})
    plan["state"] = "done" if left <= 0 else "stopped"
    save(app, plan)
    if plan["state"] == "stopped":
        inchat.say(
            app,
            plan.get("chat"),
            f"The plan for “{plan['task'][:60]}” stopped with {left} step(s) left.",
            [[("Continue", f"pln:{plan['id']}:more")]],
        )


def mark(app: App, jid: str, n, note: str) -> str:
    """The plan_step tool."""
    for f in sorted((app.paths.state / "plans").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]:
        plan = jload(f, {}) or {}
        if jid in (plan.get("jobs") or []):
            try:
                k = int(str(n))
            except ValueError:
                return "The step is its number."
            if not 1 <= k <= len(plan["steps"]):
                return f"The plan has steps 1 to {len(plan['steps'])}."
            plan.setdefault("done", {})[str(k)] = " ".join(str(note or "done").split())[:300]
            save(app, plan)
            app.events.emit("plan_step", n=k)
            left = len(plan["steps"]) - len(plan["done"])
            return f"Step {k} ticked off; {left} left." if left else "All steps done: say what was done."
    return "This request has no plan."


def register(app: App) -> None:
    """The then-actions, on the queue (App.start)."""
    app.jobs.then_actions[THEN] = lambda j, r, p: planned(app, j, r, p)
    app.jobs.then_actions[THEN + "_end"] = lambda j, r, p: ended(app, j, r, p)


def job_tools(app: App, jid: str) -> list[Tool]:
    """plan_step, only in a plan's own requests."""
    if not jid or not on(app):
        return []
    d = app.paths.state / "plans"
    if not d.is_dir() or not any(jid in (jload(f, {}) or {}).get("jobs", []) for f in d.glob("*.json")):
        return []
    return [
        Tool(
            "plan_step",
            "Tick off a step of the plan you're working through, with one line on what you did (or why it changed).",
            lambda a: mark(app, jid, a.get("n"), str(a.get("note") or "")),
            {"n": arg("the step's number"), "note": arg("one line on what you did")},
            ("n",),
            writes=False,
        )
    ]


def button(app: App, ref: str, act: str) -> str:
    plan = load(app, ref)
    if not plan:
        return "That plan is gone."
    if act == "go":
        return go(app, ref)
    if act == "no":
        plan["state"] = "cancelled"
        save(app, plan)
        return "Cancelled: nothing was done."
    if act == "more":
        plan["state"] = "waiting"
        save(app, plan)
        return go(app, ref)
    return "That button is out of date."
