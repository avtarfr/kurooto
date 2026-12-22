"""Sub-agents (0.12.1, jobs.agents): one task split among several AI requests that work at the same time.

    /agents <task>
    1. a planner splits it into at most jobs.agents_max parts that don't step on each other, saying which wait for which
    2. you see the parts and what they cost, with Go and Cancel (jobs.agents_ask)
    3. each part is an ordinary request with your AI's usual tools and approvals, told the whole task, its own part and
       what the parts it waited for came to; the line in the chat says who is at work
    4. one last request puts the results together, as the answer in the chat it was asked in

It works with any AI: each part is Kurooto's own request. brain.claude.subagents is something else: Claude Code
splitting one request by itself. /agents stop ends it. Kept in <state>/agents.json."""

from __future__ import annotations

import json
import re
import uuid
from typing import TYPE_CHECKING

from kurooto import arena
from kurooto.core import inchat, loops

if TYPE_CHECKING:
    from kurooto.app import App

PLANNED, DID, MERGED = "agents.planned", "agents.did", "agents.merged"
STORE = arena.Store("agents.json")
MOST = 8
RESULT_MAX = 6000
WORD = {"wait": "waits", "work": "at work", "done": "done", "failed": "couldn't do it"}


def on(app: App) -> bool:
    return app.settings.get("jobs.agents") is not False


def _max(app: App) -> int:
    try:
        return max(2, min(MOST, int(app.settings.get("jobs.agents_max") or 4)))
    except (TypeError, ValueError):
        return 4


def _who(app: App) -> dict:
    return loops.seat(app, str(app.settings.get("jobs.agents_who") or ""))


def _pin(s: dict) -> dict:
    return {k: s[k] for k in ("brain", "model") if s[k]}


def command(app: App, arg: str, chat: dict | None = None) -> str:
    task = arg.strip()
    if not on(app):
        return "Sub-agents are off (Settings: jobs.agents)."
    if task.lower() == "stop":
        return stop(app)
    if task.lower() == "status":
        rec = running(app)
        return board(rec) if rec else "No sub-agents are at work."
    if len(task) < 8:
        return "What should they do? /agents <task>. /agents status shows who is at work, /agents stop ends it."
    if inchat.fresh(app, chat):
        return inchat.FRESH
    if running(app):
        return "Sub-agents are at work already: /agents status, /agents stop."
    rec = {"id": "s" + uuid.uuid4().hex[:8], "q": task[:6000], "at": arena.now(), "chat": chat, "parts": [],
           "state": "planning", "jobs": [], "ref": None, "seen": inchat.context(app, chat)}  # fmt: skip
    STORE.save(app, rec)
    n = _max(app)
    prompt = (
        f"{rec['seen']}Split this task among at most {n} AIs that work at the same time, each with tools on the "
        "person's computer (their notes and files). Give each a part that stands alone and touches files no other part "
        "touches. A part may wait for others, but split so that few do. Use fewer parts when more don't help; one is "
        "fine.\nReply with JSON only: "
        '{"parts": [{"name": "two to four words", "task": "what to do and what to hand back", "after": [numbers of the '
        "parts it waits for, from 1]}]}\n\n"
        f"The task: {task}"
    )
    loops._submit(app, prompt, f"Splitting up: {task[:50]}", "planner", text_only=True, then=PLANNED,
                  then_payload={"id": rec["id"]})  # fmt: skip
    return "Splitting it into parts first."


def running(app: App) -> dict | None:
    return next((r for r in STORE.all(app).values() if r["state"] in ("running", "merging")), None)


def parts_of(text: str, most: int) -> list[dict]:
    """The planner's parts; a wait for a later part or for itself is dropped, so the order always ends."""
    m = re.search(r"\{.*\}", str(text or ""), re.S)
    try:
        rows = json.loads(m[0])["parts"] if m else []
    except (ValueError, KeyError, TypeError):
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not str(r.get("task") or "").strip() or len(out) >= most:
            continue
        i = len(out)
        after = r.get("after") if isinstance(r.get("after"), list) else []
        out.append({"name": " ".join(str(r.get("name") or f"Part {i + 1}").split())[:50], "task": str(r["task"])[:3000],
                    "after": sorted({int(x) - 1 for x in after if str(x).isdigit() and 0 < int(x) <= i}),
                    "state": "wait", "job": "", "result": ""})  # fmt: skip
    return out


def board(rec: dict) -> str:
    done = sum(p["state"] in ("done", "failed") for p in rec["parts"])
    head = "Putting their results together" if rec["state"] == "merging" else f"{done} of {len(rec['parts'])} done"
    return f"Sub-agents on “{rec['q'][:80]}”: {head}\n" + "\n".join(
        f"{i}. {p['name']}: {WORD[p['state']]}" for i, p in enumerate(rec["parts"], 1)
    )


def planned(app: App, job, result, payload: dict) -> None:
    rec = STORE.get(app, payload.get("id", ""))
    if rec is None or rec["state"] != "planning":
        return
    rec["parts"] = parts_of(result.text if result.ok else "", _max(app))
    if not rec["parts"]:
        STORE.save(app, {**rec, "state": "failed"})
        inchat.say(app, rec["chat"], "I couldn't split that up. Ask it directly, or say it in other words.")
        return
    rec["state"] = "card"
    STORE.save(app, rec)
    if app.settings.get("jobs.agents_ask") is False:
        go(app, rec["id"])
        return
    n = len(rec["parts"])
    lines = [f"{i}. {p['name']}: {p['task'][:220]}"
             + (f" (after {', '.join(str(a + 1) for a in p['after'])})" if p["after"] else "")
             for i, p in enumerate(rec["parts"], 1)]  # fmt: skip
    who = arena.label(app, str(app.settings.get("jobs.agents_who") or ""))
    inchat.say(app, rec["chat"], f"{n} sub-agent{'s' if n > 1 else ''} ({who}) for “{rec['q'][:80]}”:\n"
               + "\n".join(lines) + f"\n\nIt takes {f'{n + 1} requests' if n > 1 else '1 request'}.",
               [[("Go", f"sub:{rec['id']}:go"), ("Cancel", f"sub:{rec['id']}:no")]])  # fmt: skip


def go(app: App, rid: str) -> str:
    with arena.LOCK:
        rec = STORE.get(app, rid)
        if rec is None or rec["state"] != "card":
            return "Those aren't waiting to start."
        if running(app):
            return "Sub-agents are at work already: /agents stop ends them."
        rec["state"] = "running"
        _next(app, rec)
        rec["ref"] = inchat.say(app, rec["chat"], board(rec), [[("Stop", f"sub:{rid}:stop")]])
        STORE.save(app, rec)
    return ""


def _next(app: App, rec: dict) -> None:
    """Start every part whose waits are over (under arena.LOCK)."""
    who = _who(app)
    for i, p in enumerate(rec["parts"]):
        over = all(rec["parts"][a]["state"] in ("done", "failed") for a in p["after"])
        if p["state"] != "wait" or not over:
            continue
        others = "\n".join(f"- {o['name']}: {o['task'][:300]}" for o in rec["parts"] if o is not p)
        first = [rec["parts"][a] for a in p["after"]]
        before = "\n\n".join(f"### {x['name']}\n{x['result'] or 'It could not do its part.'}" for x in first)
        prompt = (
            f"{rec['seen']}You are one of {len(rec['parts'])} AIs working on parts of one task at the same time.\n\n"
            f"The whole task: {rec['q']}\n\n"
            + (f"The others' parts, not yours to do:\n{others}\n\n" if others else "")
            + (f"What the parts before yours came to:\n{before}\n\n" if before else "")
            + f"Your part: {p['task']}\n\nDo only your part and change only what it needs. At the end hand back your "
            "result in full, since only what you write is passed on, and say what you couldn't do."
        )
        p["job"] = inchat.submit(app, rec["chat"], prompt, turn=False, title=f"Sub-agent: {p['name']}",
                                 effort=who["effort"], lane="arena", quiet=True, then=DID,
                                 then_payload={"id": rec["id"], "part": i}, **_pin(who))  # fmt: skip
        p["state"] = "work"


def did(app: App, job, result, payload: dict) -> None:
    with arena.LOCK:
        rec = STORE.get(app, payload.get("id", ""))
        if rec is None or rec["state"] != "running":
            return
        p = rec["parts"][int(payload["part"])]
        text = str(result.text or "").strip() if result.ok else ""
        p["state"], p["result"] = ("done" if text else "failed"), text[:RESULT_MAX]
        _next(app, rec)
        over = all(x["state"] in ("done", "failed") for x in rec["parts"])
        if over:
            rec["state"] = "merging" if any(x["result"] for x in rec["parts"]) else "failed"
        STORE.save(app, rec)
    if not over:
        _line(app, rec)
        return
    good = [x for x in rec["parts"] if x["result"]]
    if not good:
        _line(app, rec)
        inchat.say(app, rec["chat"], "None of the sub-agents could do its part. Their AI may be at its limit.")
        return
    if len(rec["parts"]) == 1:
        _answer(app, rec, good[0]["result"])
        return
    _line(app, rec)
    found = "\n\n".join(f"### {x['name']}\n{x['result'] or 'It could not do its part.'}" for x in rec["parts"])
    prompt = (
        f"{rec['seen']}Several AIs each did a part of this task. Write the one answer to it for the person who asked: "
        "what was done and found, in one piece, with anything that contradicts or is missing said plainly. Add nothing "
        f"they didn't hand in.\n\nThe task: {rec['q']}\n\n{found}"
    )
    jid = loops._submit(app, prompt, f"Putting it together: {rec['q'][:40]}", "planner", text_only=True, then=MERGED,
                        then_payload={"id": rec["id"]})  # fmt: skip
    with arena.LOCK:
        STORE.save(app, {**(STORE.get(app, rec["id"]) or rec), "jobs": [jid]})


def merged(app: App, job, result, payload: dict) -> None:
    rec = STORE.get(app, payload.get("id", ""))
    if rec is None or rec["state"] != "merging":
        return
    text = str(result.text or "").strip() if result.ok else ""
    _answer(app, rec, text or "\n\n".join(f"{x['name']}\n{x['result']}" for x in rec["parts"] if x["result"]))


def _answer(app: App, rec: dict, text: str) -> None:
    rec["state"] = "done"
    STORE.save(app, rec)
    _line(app, rec)
    changed = [p["job"] for p in rec["parts"] if p["job"]]
    tail = "\n\n/rewind lists what they changed, to wind it back." if _changed(app, changed) else ""
    inchat.say(app, rec["chat"], text + tail)
    inchat.keep(app, rec["chat"], rec["q"], text)


def _changed(app: App, jobs: list[str]) -> bool:
    from kurooto.core import checkpoints

    said = checkpoints.command(app, "")
    return any(j in said for j in jobs)


def _line(app: App, rec: dict) -> None:
    live = rec["state"] in ("running", "merging")
    inchat.show(app, rec["chat"], rec.get("ref"), board(rec), [[("Stop", f"sub:{rec['id']}:stop")]] if live else None)


def stop(app: App) -> str:
    with arena.LOCK:
        rec = running(app)
        if rec is None:
            return "No sub-agents are at work."
        rec["state"] = "stopped"
        STORE.save(app, rec)
    arena.stop_jobs(app, [p["job"] for p in rec["parts"] if p["state"] == "work"] + rec["jobs"])
    got = [f"{p['name']}\n{p['result']}" for p in rec["parts"] if p["result"]]
    return "Stopped the sub-agents." + (" What was done by then:\n\n" + "\n\n".join(got) if got else "")


def button(app: App, rid: str, act: str) -> str:
    if act == "go":
        return go(app, rid) or "ok"  # the line with who is at work says the rest
    if act == "stop":
        return stop(app)
    with arena.LOCK:
        rec = STORE.get(app, rid)
        if rec is not None and rec["state"] == "card":
            STORE.save(app, {**rec, "state": "cancelled"})
    return "Cancelled: nothing was done."


def resume(app: App) -> None:
    """After a restart: ones whose requests are gone are stopped, not left "at work" for ever."""
    rec = running(app)
    ids = [p["job"] for p in rec["parts"] if p["state"] == "work"] + rec["jobs"] if rec else []
    if rec and not any((j := app.jobs.get(x)) and j.status in ("queued", "running") for x in ids):
        STORE.save(app, {**rec, "state": "stopped"})


def register(app: App) -> None:
    """The then-actions, on the queue (App.start)."""
    app.jobs.then_actions[PLANNED] = lambda j, r, p: planned(app, j, r, p)
    app.jobs.then_actions[DID] = lambda j, r, p: did(app, j, r, p)
    app.jobs.then_actions[MERGED] = lambda j, r, p: merged(app, j, r, p)
    resume(app)
