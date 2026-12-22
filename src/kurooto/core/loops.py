"""Keep going until it's done (0.10.4, jobs.loop): /loop <goal> asks a planner for a short plan, shows it with Go, Edit
and Cancel, and only on Go works in rounds, each one an ordinary request you can stop, with a check after it:

    1. planning   one quiet, text-only request by the planner role: at most STEPS_MAX numbered steps
    2. you        the plan: Go / Edit (/loop edit <id> 1. ... 2. ...) / Cancel; nothing runs before Go
    3. a round    the driver role works at the goal (the first round with the plan; later ones with what the check
                  said is missing): a normal request with its checkpoints (/rewind <job>) and permissions
    4. the check  one quiet, text-only request by the checker role, never the driver's own opinion of itself by
                  default: {"done": true|false, "missing": [...], "next": "..."}; not JSON: asked once more, then stops
    5. done -> a report; not done and the budget left (jobs.loop_rounds, jobs.loop_minutes) -> round n+1; budget used,
       a failure, a plan limit (stops at once) or your Stop -> a report of what was done and what's left, with Continue

Roles are jobs.loop_planner / loop_driver / loop_checker: "<AI>[:<model>][@<effort>]", e.g. claude:opus@medium,
claude:sonnet@high, agy; an AI that isn't set up is replaced by your main one. Claude Code's own subagents
(brain.claude.subagents) stay out of a loop's rounds unless jobs.loop_subagents. Kept in <state>/loops/<id>.json: the
goal, the steps, the rounds with what each answered and what the check said. Off: /loop says so."""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto.core import inchat
from kurooto.core.state import jload, jsave
from kurooto.providers.base import DEEP, EFFORTS

if TYPE_CHECKING:
    from kurooto.app import App

STEPS_MAX = 8
ANSWER_MAX = 6000  # how much of a round's answer the checker reads
THEN = "jobs.loop"
STEP = re.compile(r"^\s*(\d{1,2})[.)]\s+(.+)$")


def on(app: App) -> bool:
    return bool(app.settings.get("jobs.loop"))


def _dir(app: App):
    return app.paths.state / "loops"


def load(app: App, lid: str) -> dict:
    return jload(_dir(app) / f"{re.sub(r'[^a-z0-9]', '', str(lid))}.json", {}) or {}


def save(app: App, loop: dict) -> None:
    jsave(_dir(app) / f"{loop['id']}.json", loop)


def steps_of(text: str) -> list[str]:
    out = []
    for ln in str(text or "").splitlines():
        m = STEP.match(ln)
        if m:
            out.append(re.sub(r"\*\*|__", "", m[2]).strip()[:300])
    return out[:STEPS_MAX]


def role(app: App, name: str) -> dict:
    return seat(app, str(app.settings.get(f"jobs.loop_{name}") or ""))


def seat(app: App, text: str) -> dict:
    """ "<AI>[:<model>][@<effort>]" as submit takes it: {"brain": "", "model": "", "effort": "auto"}; an AI that isn't
    set up here is "" (your main AI). Also Competition's and Ring mode's seats (kurooto/arena)."""
    from kurooto import providers

    spec, _, effort = text.partition("@")
    spec, effort = spec.strip(), effort.strip().lower()
    choices = providers.choices(app)
    brain = model = ""
    if spec in choices:
        brain = spec
    elif ":" in spec:
        left, _, right = spec.rpartition(":")
        if left in choices and right:
            brain, model = left, right
    if brain:
        try:
            b = providers.build(app, brain)
            ok = b is not None and b.available()[0]
        except Exception:
            ok = False
        if not ok:
            brain = model = ""
    legal = (*EFFORTS, *(DEEP if brain.split(":")[0] == "claude" else ()))
    return {"brain": brain, "model": model, "effort": effort if effort in legal else "auto"}


def _submit(app: App, prompt: str, title: str, name: str, chat: dict | None = None, **kw) -> str:
    r = role(app, name)
    return inchat.submit(
        app,
        chat,
        prompt,
        turn=False,
        title=title,
        effort=r["effort"],
        lane="you",
        quiet=True,
        **({"brain": r["brain"]} if r["brain"] else {}),
        **({"model": r["model"]} if r["model"] else {}),
        **kw,
    )


def in_round(app: App, jid: str) -> bool:
    """Is this request one of a running loop's rounds? (brain.claude.subagents stays out of them.)"""
    d = _dir(app)
    if not jid or not d.is_dir():
        return False
    for f in sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
        loop = jload(f, {}) or {}
        if loop.get("state") == "running" and jid in (loop.get("rounds_jobs") or []):
            return True
    return False


def start(app: App, goal: str, chat: dict | None = None) -> str:
    """/loop <goal>: the planning request."""
    goal = goal.strip()
    if not on(app):
        return "Loops are off (Settings: jobs.loop)."
    if len(goal) < 8:
        return (
            "What's the goal? /loop <what to get done>, e.g. /loop get the L96 notes to compile with no LaTeX errors. "
            "/loop edit <id> <numbered steps> changes a plan; /loop status shows the last ones."
        )
    if inchat.fresh(app, chat):
        return inchat.FRESH
    lid = uuid.uuid4().hex[:8]
    seen = inchat.context(app, chat)  # (0.12.1) it's asked in a chat: what was said there goes with it
    save(
        app,
        {
            "chat": chat, "seen": seen, "id": lid, "goal": goal[:4000], "steps": [], "rounds": [],
            "rounds_jobs": [], "round": 0, "cap": 0, "deadline": 0, "made": time.time(),
            "state": "planning", "missing": [],
        },
    )  # fmt: skip
    prompt = (
        f"{seen}Make a short plan to reach this goal, to be done by an AI with tools on their computer (their notes "
        f"and files), in rounds that are each checked afterwards. At most {STEPS_MAX} numbered steps, one line each, "
        f"concrete and checkable, in the order to do them; no preamble.\n\nThe goal: {goal}"
    )
    _submit(
        app,
        prompt,
        f"A plan for: {goal[:50]}",
        "planner",
        text_only=True,
        then=THEN + "_plan",
        then_payload={"loop": lid},
    )
    return "Making a plan first; you'll see it with Go, Edit and Cancel before anything is done."


def _show(app: App, loop: dict) -> None:
    lines = "\n".join(f"{i}. {s}" for i, s in enumerate(loop["steps"], 1))
    inchat.say(
        app,
        loop.get("chat"),
        f"The plan for “{loop['goal'][:80]}” ({role(app, 'driver')['brain'] or 'your main AI'} works, up to "
        f"{app.settings.get('jobs.loop_rounds')} rounds, each checked):\n{lines}\n\nGo starts it. "
        f"Change it with /loop edit {loop['id']} 1. ... 2. ...",
        [[("Go", f"lop:{loop['id']}:go"), ("Edit", f"lop:{loop['id']}:edit"), ("Cancel", f"lop:{loop['id']}:no")]],
    )


def planned(app: App, job, result, payload: dict) -> None:
    """(then-action THEN_plan) The plan to you."""
    loop = load(app, str(payload.get("loop") or ""))
    if not loop:
        return
    steps = steps_of(getattr(result, "text", "")) if getattr(result, "ok", False) else []
    if not steps:
        loop["state"] = "failed"
        save(app, loop)
        inchat.say(app, loop.get("chat"), "I couldn't make a plan for that; try /loop again in other words.")
        return
    loop["steps"], loop["state"] = steps, "waiting"
    save(app, loop)
    _show(app, loop)


def edit(app: App, lid: str, text: str) -> str:
    """/loop edit <id> <numbered steps>: the plan, replaced before Go."""
    loop = load(app, lid)
    if not loop:
        return "That loop is gone."
    if loop.get("state") != "waiting":
        return "Only a plan that's waiting for Go can be edited."
    steps = steps_of(text)
    if not steps:
        return f"Write the steps as numbered lines: /loop edit {lid} 1. first thing 2. second thing"
    loop["steps"] = steps
    save(app, loop)
    _show(app, loop)
    return f"The plan now has {len(steps)} steps."


def _driver_prompt(loop: dict) -> str:
    plan = "\n".join(f"{i}. {s}" for i, s in enumerate(loop["steps"], 1))
    head = f"{loop.get('seen') or ''}The goal: {loop['goal']}\n\nThe plan:\n{plan}\n\n"
    if loop.get("missing"):
        head += (
            "A check of the work so far says this is still missing or wrong:\n"
            + "\n".join(f"- {m}" for m in loop["missing"])
            + (f"\nSuggested next: {loop['next']}" if loop.get("next") else "")
            + "\n\nDo that, then say what you did.\n"
        )
    else:
        head += "Work through the plan in order, then say what you did.\n"
    return head


def _round(app: App, loop: dict) -> None:
    loop["round"] = int(loop.get("round") or 0) + 1
    jid = _submit(
        app,
        _driver_prompt(loop),
        f"Loop round {loop['round']}: {loop['goal'][:40]}",
        "driver",
        loop.get("chat"),
        then=THEN + "_do",
        then_payload={"loop": loop["id"]},
    )
    loop.setdefault("rounds_jobs", []).append(jid)
    loop.setdefault("rounds", []).append({"n": loop["round"], "job": jid, "answer": "", "check": None})
    loop["state"] = "running"
    save(app, loop)


def go(app: App, lid: str) -> str:
    loop = load(app, lid)
    if not loop or not loop.get("steps"):
        return "That loop is gone."
    if loop.get("state") in ("running", "done", "cancelled"):
        return {"running": "It's running.", "done": "That loop is done.", "cancelled": "That loop was cancelled."}[
            loop["state"]
        ]
    if not on(app):
        return "Loops are off (Settings: jobs.loop)."
    _budget(app, loop, fresh=True)
    _round(app, loop)
    return (
        f"Going: up to {loop['cap']} rounds or {app.settings.get('jobs.loop_minutes')} minutes, whichever is first. "
        f"Each round is a request: /jobs shows it, /rewind {loop['rounds_jobs'][-1]} winds its file changes back."
    )


def _budget(app: App, loop: dict, fresh: bool = False) -> None:
    """A budget for the rounds from now: more rounds and a new deadline (at Go, and at Continue)."""
    rounds = max(1, int(app.settings.get("jobs.loop_rounds") or 4))
    loop["cap"] = (0 if fresh else int(loop.get("round") or 0)) + rounds
    loop["deadline"] = time.time() + 60 * max(1, int(app.settings.get("jobs.loop_minutes") or 30))


def _stop(app: App, loop: dict, why: str, more: bool = True) -> None:
    loop["state"] = "stopped"
    save(app, loop)
    last = next((r for r in reversed(loop["rounds"]) if r.get("answer")), None)
    missing = (loop["rounds"][-1].get("check") or {}).get("missing") if loop["rounds"] else None
    text = (
        f"The loop for “{loop['goal'][:60]}” stopped after {loop.get('round', 0)} round(s): {why}"
        + (f"\n\nLast answer:\n{last['answer'][-900:]}" if last else "")
        + ("\n\nStill missing:\n" + "\n".join(f"- {m}" for m in missing) if missing else "")
    )
    inchat.say(app, loop.get("chat"), text, [[("Continue", f"lop:{loop['id']}:more")]] if more else None)
    inchat.keep(app, loop.get("chat"), loop["goal"], text)


def did(app: App, job, result, payload: dict) -> None:
    """(then-action THEN_do) A round ended: failed or stopped, or on to the check."""
    loop = load(app, str(payload.get("loop") or ""))
    if not loop or loop.get("state") != "running":
        return
    rnd = loop["rounds"][-1]
    rnd["answer"] = str(getattr(result, "text", "") or "")[-ANSWER_MAX:]
    save(app, loop)
    if not getattr(result, "ok", False):
        verdict = getattr(getattr(result, "verdict", None), "value", "") or "failed"
        why = {
            "rate_limited": "a plan limit was reached",
            "cancelled": "you stopped it",
            "timeout": "the round ran out of time",
        }.get(verdict, f"the round didn't finish ({verdict})")
        _stop(app, loop, why)
        return
    if not on(app):
        _stop(app, loop, "loops were switched off", more=False)
        return
    prompt = (
        "You check whether work reached its goal. You do not do the work and you do not change anything.\n\n"
        f"The goal: {loop['goal']}\n\nThe plan:\n"
        + "\n".join(f"{i}. {s}" for i, s in enumerate(loop["steps"], 1))
        + f"\n\nWhat the worker said it did in round {loop['round']}:\n{rnd['answer'] or '(nothing)'}\n\n"
        'Reply with JSON only: {"done": true or false, "missing": ["what is still missing or wrong", ...], '
        '"next": "the one thing to do next, or empty"}. Say done only if the goal is reached.'
    )
    _submit(
        app, prompt, f"Loop check {loop['round']}: {loop['goal'][:40]}", "checker", text_only=True,
        then=THEN + "_check", then_payload={"loop": loop["id"], "try": 0},
    )  # fmt: skip


def verdict_of(text: str) -> dict | None:
    """The checker's JSON from its answer (in a fence or a sentence too): done, missing, next; None if there's none."""
    for m in re.finditer(r"\{.*\}", str(text or ""), re.S):
        try:
            d = json.loads(m[0])
        except ValueError:
            continue
        if isinstance(d, dict) and isinstance(d.get("done"), bool):
            miss = d.get("missing")
            return {
                "done": d["done"],
                "missing": [str(x)[:300] for x in miss][:8] if isinstance(miss, list) else [],
                "next": str(d.get("next") or "")[:300],
            }
    return None


def checked(app: App, job, result, payload: dict) -> None:
    """(then-action THEN_check) Done, another round, or a stop."""
    loop = load(app, str(payload.get("loop") or ""))
    if not loop or loop.get("state") != "running":
        return
    if not getattr(result, "ok", False):
        _stop(app, loop, "the check couldn't run")
        return
    got = verdict_of(getattr(result, "text", ""))
    if got is None:
        if int(payload.get("try") or 0) == 0:  # once more, told what went wrong
            _submit(
                app,
                "Reply with JSON only, nothing else: "
                '{"done": true or false, "missing": [...], "next": "..."}.\n\nYour answer was:\n'
                + str(getattr(result, "text", ""))[-1500:],
                f"Loop check {loop['round']} again",
                "checker",
                text_only=True,
                then=THEN + "_check",
                then_payload={"loop": loop["id"], "try": 1},
            )
            return
        _stop(app, loop, "I couldn't read the check's answer")
        return
    loop["rounds"][-1]["check"] = got
    if got["done"]:
        loop["state"] = "done"
        save(app, loop)
        last = loop["rounds"][-1]["answer"]
        inchat.say(
            app,
            loop.get("chat"),
            f"The loop for “{loop['goal'][:60]}” is done after {loop['round']} round(s) and a check.\n\n"
            f"{last[-1800:]}\n\n"
            f"/rewind {loop['rounds_jobs'][-1]} winds back the last round's file changes.",
        )
        inchat.keep(app, loop.get("chat"), loop["goal"], last)
        return
    loop["missing"], loop["next"] = got["missing"], got["next"]
    save(app, loop)
    if loop["round"] >= int(loop.get("cap") or 0):
        _stop(app, loop, "the rounds are used up")
    elif time.time() > float(loop.get("deadline") or 0):
        _stop(app, loop, "the time is used up")
    else:
        _round(app, loop)


def status(app: App) -> str:
    d = _dir(app)
    rows = sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:5] if d.is_dir() else []
    if not rows:
        return "No loops yet: /loop <goal>."
    out = []
    for f in rows:
        lp = jload(f, {}) or {}
        out.append(f"{lp.get('id')}  {lp.get('state')}  round {lp.get('round', 0)}  {str(lp.get('goal'))[:50]}")
    return "Your last loops:\n" + "\n".join(out)


def command(app: App, arg: str, chat: dict | None = None) -> str:
    """/loop <goal> | /loop edit <id> <steps> | /loop status"""
    arg = arg.strip()
    word, _, rest = arg.partition(" ")
    if word.lower() == "status":
        return status(app)
    if word.lower() == "edit":
        lid, _, steps = rest.strip().partition(" ")
        return edit(app, lid, re.sub(r"\s+(?=\d{1,2}[.)]\s)", "\n", steps.strip()))  # one line of numbered steps too
    return start(app, arg, chat)


def register(app: App) -> None:
    """The then-actions, on the queue (App.start)."""
    app.jobs.then_actions[THEN + "_plan"] = lambda j, r, p: planned(app, j, r, p)
    app.jobs.then_actions[THEN + "_do"] = lambda j, r, p: did(app, j, r, p)
    app.jobs.then_actions[THEN + "_check"] = lambda j, r, p: checked(app, j, r, p)


def button(app: App, ref: str, act: str) -> str:
    loop = load(app, ref)
    if not loop:
        return "That loop is gone."
    if act == "go":
        return go(app, ref)
    if act == "no":
        loop["state"] = "cancelled"  # a round in flight ends, and nothing follows it
        save(app, loop)
        return "Cancelled: nothing more will run."
    if act == "edit":
        return f"Send /loop edit {ref} 1. first step 2. second step (the steps, numbered); then press Go."
    if act == "more":
        if loop.get("state") != "stopped":
            return "That loop isn't stopped."
        if not on(app):
            return "Loops are off (Settings: jobs.loop)."
        _budget(app, loop)
        _round(app, loop)
        return f"Going on: up to {app.settings.get('jobs.loop_rounds')} more round(s)."
    return "That button is out of date."
