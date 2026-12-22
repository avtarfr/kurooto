"""Threads: starting, steering, stopping, and what they came to (0.13.0; see the package's docstring).

The main chat decides with tools (tools()): it answers itself, passes a message to a thread (tell_thread), or starts one
or several (start_threads). With "propose first" on, or for more than run at once, starting makes a card with Start. A
thread ends its work with a line "In short: ..." or, when it needs you, "Need: ..."; that line goes to the main chat.

What Kurooto writes to a thread never goes through the commands or the plain-English requests (App.handle), so an AI
can't type a command: it is asked of the chat's AI directly (Chat.ask)."""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import crew
from kurooto.core.state import jload, jsave
from kurooto.crew import ALL, clip
from kurooto.modules.calls.tools import Tool, arg

if TYPE_CHECKING:
    from kurooto.app import App

TASK_MAX = 6000
BATCH = 8  # threads proposed at once, at most
CARDS = 60
SHORT = re.compile(r"(?im)^\W*in short\W*:\W*(\S.*)$")
NEED = re.compile(r"(?im)^\W*need\W*:\W*(\S.*)$")
WHEN = re.compile(
    r"(?is)^(?:every )?(?P<days>[a-z][a-z, ]*?),?(?: at)? (?P<h>\d{1,2})(?:[:.](?P<m>\d\d))? ?(?P<half>am|pm)?"
    r"(?:\s*[:,]\s*|\s+)(?P<what>\S.*)$"
)
SAID = re.compile(r"(?i)\bthreads?\b|\bin parallel\b|\bat the same time\b")


def _calls(app: App):
    return app.modules["calls"]


def _prefix() -> str:
    from kurooto.modules.calls.chat import PREFIX

    return PREFIX


# ---------------------------------------------------------------------------------------------------- the main chat
def main(app: App, slug: str) -> str:
    """The project's main chat, made the first time it's needed; "" when it can't be."""
    ss = _calls(app).sessions
    sid = crew.load(app, slug)["main"]
    if sid and (row := ss.get(sid)) is not None:
        if str(row.get("project") or "") == slug:
            return sid
    sid = uuid.uuid4().hex[:16]
    if not ss.new(sid, "Agent" if slug == ALL else crew.title(app, slug), slug)[0]:
        return ""
    crew.change(app, slug, lambda d: d.update(main=sid))
    ss.pin(sid, slug == ALL)
    return sid


# --------------------------------------------------------------------------------------------------------- starting
def items_of(raw) -> list[dict]:
    """What the AI (or a page) asked to start, cleaned: [{title, task, files, project}]."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = [{"task": raw}]
    out = []
    for r in (raw if isinstance(raw, list) else [raw])[:BATCH]:
        r = r if isinstance(r, dict) else {"task": str(r or "")}
        task = str(r.get("task") or "").strip()[:TASK_MAX]
        if len(task) < 4:
            continue
        out.append({"title": clip(r.get("title") or task, 60), "task": task,
                    "files": str(r.get("changes_files") or "").lower() in ("true", "1", "yes"),
                    "project": str(r.get("project") or "").strip()})  # fmt: skip
    return out


def ask(app: App, slug: str, raw, by: str = "main") -> str:
    """The main chat or the agent wants threads: started now, or put on a card. What to tell the AI."""
    items = items_of(raw)
    if not items:
        return "Each thread needs a task."
    if slug == ALL:  # the Agent chat names a project for each, or none
        from kurooto.core import projectspace

        for i in items:
            rec = projectspace.find(app, i["project"]) if i["project"] else None
            if i["project"] and rec is None:
                return f"There's no project called {i['project']}. list_projects has their names."
            i["slug"] = rec["slug"] if rec and crew.active(app, rec["slug"]) else ALL
            if rec and i["slug"] == ALL:
                return f"{rec['title']} has no threads yet: they turn that on with /project convert {rec['title']}."
    lim = crew.used(app, slug)
    if lim["threads"] + len(items) > lim["a_day"]:
        return f"That would be over {lim['a_day']} threads a day here ({lim['threads']} so far). Do it in this chat."
    if not crew.opt(app, slug, "ask_first") and len(items) <= lim["at_once"]:
        got = _start_all(app, slug, items, by)
        return "Started: " + "; ".join(got) + ". Each one's result comes to this chat when it's done."
    card = {"id": "t" + uuid.uuid4().hex[:8], "slug": slug, "items": items, "by": by, "at": time.time()}
    with crew.LOCK:
        f = app.paths.state / "threads" / "cards" / "open.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        jsave(f, dict(list({**(jload(f, {}) or {}), card["id"]: card}.items())[-CARDS:]))
    n = len(items)
    rows = "\n".join(f"{k}. {i['title']}: {clip(i['task'], 200)}" for k, i in enumerate(items, 1))
    over = f" {lim['at_once']} work at a time." if n > lim["at_once"] else ""
    _calls(app).chat.say(
        f"{'A thread' if n == 1 else f'{n} threads'} to start:\n{rows}\n\n"
        f"Each is at least one AI request.{over} {lim['threads']} of {lim['a_day']} started today.",
        [[("Start" if n == 1 else f"Start {n}", f"ptr:{card['id']}:go"), ("Not now", f"ptr:{card['id']}:no")]],
        session=main(app, slug),
        quiet=by != "agent",
    )
    return "Proposed: they start when the person taps Start under the list. Say so in one line; don't do the work here."


def _start_all(app: App, slug: str, items: list[dict], by: str) -> list[str]:
    out = []
    for i in items:
        sid, note = start(app, i.get("slug", slug), i["task"], i["title"], i.get("files", False), by)
        out.append(f"{i['title']} ({sid[:4]})" if sid else f"{i['title']}: {note}")
    return out


def start(app: App, slug: str, task: str, title: str = "", files: bool = False, by: str = "you") -> tuple[str, str]:
    """A new thread, at work on its task: (its chat, what to say); ("", why not)."""
    task = str(task or "").strip()[:TASK_MAX]
    if len(task) < 4:
        return "", "What should the thread do?"
    if not crew.active(app, slug):
        return "", f"{crew.title(app, slug)} has no threads: /project convert {crew.title(app, slug)} turns them on."
    no = crew.spend(app, slug, threads=1)
    if no:
        return "", no
    from kurooto.modules.calls.sessions import first_words

    ss, sid = _calls(app).sessions, uuid.uuid4().hex[:16]
    title = clip(title, 60) or first_words(task)
    ok, why = ss.new(sid, title, slug)
    if not ok:
        return "", why
    boss = ss.get(crew.load(app, slug)["main"]) or {}
    if boss.get("brain") or boss.get("effort"):  # it works with the AI you picked for the main chat
        ss.set_brain(sid, str(boss.get("brain") or ""), str(boss.get("effort") or ""), str(boss.get("model") or ""))
    rec = {"task": task, "by": by, "at": time.time(), "state": "new", "line": "", "files": bool(files), "jobs": []}
    crew.change(app, slug, lambda d: d["threads"].__setitem__(sid, rec))
    app.events.emit("thread_started", by=by, files=bool(files))
    why = run(app, slug, sid, task, "Task")
    return sid, why or f"Started a thread: {title}."


def run(app: App, slug: str, sid: str, text: str, label: str) -> str:
    """Something for a thread's AI to do that you didn't type in it. "" when it's on its way, else why not."""
    from kurooto.modules.base import Incoming

    no = crew.spend(app, slug, ai=1)
    if no:
        return no
    pc, chat = _calls(app).chat, app.modules.get("chat")
    if chat is None:
        return "Pick an AI first (Settings: AI)."
    m = pc.say(f"{label}: {text}", session=sid, quiet=True)
    ref = _prefix() + m["id"]
    d = crew.load(app, slug)
    if d["threads"].get(sid, {}).get("files"):
        jid, no = _in_files(app, slug, sid, text, ref)
        if jid:
            _mine(app, slug, sid, jid)
            pc.status(sid, "working", jid)
            return ""
        if no:
            pc.say(f"{no} So it works without changing the project's files.", session=sid, quiet=True)

    def respond(t, buttons=None):
        return _prefix() + pc.say(str(t), buttons, re_id=m["id"], session=sid)["id"]

    inc = Incoming(text, via="app", message_id=ref, respond=respond, session=sid)
    with app.jobs.turn_options(lane="thread"):
        said = chat.ask(inc)
    if said:
        respond(said)
    jid = str(getattr(inc, "job", "") or "")
    if not jid:
        return ""
    _mine(app, slug, sid, jid)
    pc.working[jid] = (sid, time.time())
    pc.status(sid, "working", jid)
    return ""


def _mine(app: App, slug: str, sid: str, jid: str) -> None:
    """This request is one Kurooto asked for in the thread: what comes of it is told in the main chat."""

    def go(d: dict) -> None:
        t = d["threads"].setdefault(sid, blank())
        t["jobs"] = [*t.get("jobs", []), jid][-20:]

    crew.change(app, slug, go)


def blank() -> dict:
    return {"task": "", "by": "you", "at": time.time(), "state": "idle", "line": "", "files": False, "jobs": []}


# ---------------------------------------------------------------------------------------- in the project's files
def folder(app: App, slug: str) -> tuple[str, object] | None:
    """(name, folder) of the project's own files, when the AI may help with them (/project help on)."""
    mod = app.modules.get("projects")
    if slug == ALL or mod is None or not app.is_on("projects"):
        return None
    hit = mod.find(crew.title(app, slug))
    return hit if hit and mod.helps(hit[0]) and hit[1].is_dir() else None


def _in_files(app: App, slug: str, sid: str, text: str, ref: str) -> tuple[str, str]:
    """The thread's work in its own scratch copy of the project (core/scratch.py): it comes back as a proposal. A
    proposal of the thread that still waits is changed instead, in the same copy."""
    from kurooto.core import proposals, scratch

    hit = folder(app, slug)
    if hit is None:
        name = crew.title(app, slug)
        return "", f"The AI may not work on {name}'s files yet (/project help on {name})."
    name, where = hit
    mod, chat = app.modules["projects"], app.modules["chat"]
    p = next((p for p in proposals.waiting(app) if chat._job_session(str(p.get("job") or "")) == sid), None)
    if p is not None:
        before = {j.id for j in app.jobs.active()}
        said = proposals.change_with(app, p["id"], text, reply_to=ref)
        jid = next((j.id for j in app.jobs.active() if j.id not in before and j.title.startswith("Change:")), "")
        if not jid:
            return "", said
    else:
        try:
            sc = scratch.create(app, where, name, project=name, checks=mod.checks_of(name))
        except Exception as e:
            return "", f"Couldn't make a copy of {name} to work in: {e}"[:300]
        prompt = (
            f'You work on one thread of their project "{name}" (its folder: {where}), in a copy of it.\n'
            f"The thread: {crew.load(app, slug)['threads'].get(sid, {}).get('task') or text}\nNow: {text}"
        )
        jid = proposals.submit(app, sc, prompt, f"{name}: {clip(text, 60)}", reply_to=ref, source="project",
                               request=text, effort=str(mod.setting("effort") or "high"))  # fmt: skip
    chat._job_session(jid, sid)
    return jid, ""


# ---------------------------------------------------------------------------------------------- steering and ending
def find(app: App, slug: str, name: str) -> str:
    """A thread by the start of its id or by its title; "" for none or several."""
    want, rows = str(name or "").strip().strip("\"'").lower(), crew.sessions(app, slug)
    if not want:
        return ""
    hits = [k for k in rows if len(want) >= 4 and k.startswith(want)]
    hits = hits or [k for k, r in rows.items() if str(r.get("title") or "").lower() == want]
    hits = hits or [k for k, r in rows.items() if want in str(r.get("title") or "").lower()]
    return hits[0] if len(hits) == 1 else ""


def busy(app: App) -> dict[str, list[str]]:
    """The chats an AI is at work in now: {chat: its requests}."""
    chat, out = app.modules.get("chat"), {}
    rows = jload(chat._jobs_file(), {}) or {} if chat is not None else {}
    for j in app.jobs.active():
        if rows.get(j.id):
            out.setdefault(rows[j.id], []).append(j.id)
    return out


def tell(app: App, slug: str, sid: str, text: str, label: str = "From the main chat") -> str:
    text = str(text or "").strip()[:TASK_MAX]
    if len(text) < 2:
        return "What should it do?"
    for jid in busy(app).get(sid, []):
        ok, note = app.jobs.nudge(jid, text)
        if ok:
            return "It's at work, and gets this with its next step."
    crew.change(app, slug, lambda d: d["threads"].setdefault(sid, blank()).update(state="new"))
    return run(app, slug, sid, text, label) or "Passed on: it's at work on it."


def stop(app: App, slug: str, sid: str) -> str:
    from kurooto import arena

    ids = busy(app).get(sid, [])
    arena.stop_jobs(app, ids)
    _set(app, slug, sid, "stopped", "Stopped before it was done.")
    return "Stopped." if ids else "It wasn't working on anything."


def done(app: App, slug: str, sid: str, yes: bool = True) -> str:
    if yes and busy(app).get(sid):
        return "It's still at work. Stop it first."
    _set(app, slug, sid, "done" if yes else "idle")
    if yes and app.settings.get("dashboard.chat_archive") is not False:
        _calls(app).sessions.archive(sid, True)
    elif not yes:
        _calls(app).sessions.archive(sid, False)
    return "Marked done." if yes else "Open again."


def _set(app: App, slug: str, sid: str, state: str, line: str | None = None) -> None:
    def go(d: dict) -> None:
        t = d["threads"].setdefault(sid, blank())
        t.update(state=state, at=time.time(), **({} if line is None else {"line": line}))

    crew.change(app, slug, go)
    _calls(app).chat.live("threads")


# ----------------------------------------------------------------------------------------------------- what it came to
def gist(text: str) -> tuple[str, str]:
    """(state, the line for the main chat) of a thread's answer."""
    need, short = NEED.findall(text or ""), SHORT.findall(text or "")
    if need:
        return "waiting", clip(need[-1], 300)
    if short:
        return "ready", clip(short[-1], 300)
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    if lines and lines[-1].endswith("?"):
        return "waiting", clip(lines[-1], 300)
    return "ready", clip(" ".join(lines), 220)


def finished(app: App, job, result, info: dict) -> None:
    """Every finished request (app.jobs.watchers): the ones made in a thread."""
    got = crew.of_job(app, job.id)
    if got is None or got[1] != "thread":
        return
    slug, _, sid = got
    p = _proposal(app, job.id) if result.ok else None
    if p:  # view.rows has it waiting for as long as the change does
        state, line = "ready", clip(p.get("title") or "A change to its files", 200)
    elif result.ok:
        state, line = gist(result.text)
    else:
        state, line = "failed", "It couldn't finish: " + clip(result.detail or "its AI gave no answer", 160)
    asked = job.id in crew.load(app, slug)["threads"].get(sid, {}).get("jobs", [])
    _set(app, slug, sid, state, line)
    if not asked:  # you're in that chat yourself
        return
    boss = crew.load(app, slug)["main"]
    if boss and _calls(app).sessions.get(boss):
        name = (_calls(app).sessions.get(sid) or {}).get("title") or "A thread"
        word = {"waiting": " needs you", "failed": " stopped"}.get(state, " is done")
        if p:
            word, line = " needs you", f"a change to look at: {line}"
        _calls(app).chat.say(f"{name}{word}: {line}", session=boss, quiet=True)


def _proposal(app: App, jid: str) -> dict | None:
    from kurooto.core import proposals

    return next((p for p in proposals.waiting(app) if p.get("job") == jid), None)


# ----------------------------------------------------------------------------------------------- what the AI gets
def for_request(app: App, job) -> str:
    """What a request made in a main chat or a thread is told about it; "" for any other."""
    got = crew.of_job(app, job.id)
    if got is None:
        return ""
    slug, role, sid = got
    if role == "thread":
        t = crew.load(app, slug)["threads"].get(sid) or blank()
        name = (_calls(app).sessions.get(sid) or {}).get("title") or ""
        return (
            f'This chat is one thread of their work, "{name}"'
            + (f", started for this: {t['task']}" if t["task"] else "")
            + ". Stay on it; other threads do the rest. When what you were asked is done, end with one line that "
            'starts with "In short:" and gives the result itself (the finding, the number, the names), since they '
            "may read only that line: never \"it's above\" or how you did it. If you can't go on without something "
            'from them, end instead with one line that starts with "Need:" and says what.'
        )
    from kurooto.crew import view

    what = "the Agent chat, which works across all their projects" if slug == ALL else "the project's main chat"
    how = "wait for their tap on Start" if crew.opt(app, slug, "ask_first") else "start right away"
    out = [f"This is {what}. Threads are separate chats that each work on one thing, several at the same time."]
    if crew.opt(app, slug, "start") and may_start(app, slug, job):
        out.append(
            "For each message decide: answer it here; pass it to the thread it belongs to (tell_thread); or start one "
            "or several threads (start_threads) for work that takes a while or splits into parts that stand alone. "
            f"Answer short things yourself. Say in one line which you did. Threads you start {how}."
        )
    else:
        out.append("Answer here, or pass a message to the thread it belongs to (tell_thread). Don't start threads.")
    if slug == ALL:
        out.append("How everything stands now; answer from this, without looking for files:\n\n" + view.everything(app))
    else:
        out.append("The threads now:\n" + (view.lines(app, slug) or "none"))
    return "\n".join(out)


def may_start(app: App, slug: str, job) -> bool:
    if crew.opt(app, slug, "suggest"):
        return True
    asked = str(getattr(job, "prompt", "") or "").split("Current request:\n", 1)[-1]
    return bool(SAID.search(asked))


def tools(app: App, jid: str) -> list[Tool]:
    """The tools a request made in a main chat has (core/tools.py), and a thread's for the project's files."""
    got = crew.of_job(app, jid) if jid else None
    if got is None:
        return []
    slug, role, sid = got
    if role == "thread":
        if folder(app, slug) is None:
            return []
        return [
            Tool(
                "work_on_project_files",
                "Change files of this project: say what to change. It's done in a copy and comes to the person as a "
                "proposal to apply; nothing changes before that. Use it only when files must change.",
                lambda a: _files_tool(app, slug, sid, str(a.get("what") or "")),
                {"what": arg("what to change, in full, since only this text is passed on")},
                ("what",),
                writes=False,
            )
        ]
    at = {"thread": arg("its id or title, as listed")}
    if slug == ALL:
        at["project"] = arg("the project it's in, by name; empty for a thread in none")

    def on_thread(fn):
        def go(a: dict) -> str:
            where = _slug(app, slug, a.get("project"))
            one = find(app, where, a.get("thread")) if where is not None else ""
            return fn(where, one, a) if one else "There's no such thread; use an id from the list."

        return go

    out = [
        Tool("tell_thread", "Pass a message to a thread: a change, an answer it waits for, more to do.",
             on_thread(lambda w, t, a: tell(app, w, t, str(a.get("text") or ""))),
             {**at, "text": arg("what to tell it, in full")}, ("thread", "text"), writes=False),
        Tool("read_thread", "Read what a thread said last.", on_thread(lambda w, t, a: last(app, t)), at, ("thread",),
             writes=False),
        Tool("finish_thread", "Mark a thread done when the person says it is.",
             on_thread(lambda w, t, a: done(app, w, t)), at, ("thread",), writes=False),
    ]  # fmt: skip
    job = app.jobs.get(jid)
    if crew.opt(app, slug, "start") and may_start(app, slug, job):
        one = {
            "title": arg("two to five words"),
            "task": arg("the whole task: a thread sees nothing else of this chat"),
            "changes_files": {"type": "boolean", "description": "true when files of the project must change"},
        }
        if slug == ALL:
            one["project"] = arg("the project it belongs to, by name; empty for none")
        out.append(
            Tool("start_threads", "Start threads, each a separate chat that works on one task at the same time.",
                 lambda a: ask(app, slug, a.get("threads")),
                 {"threads": {"type": "array", "items": {"type": "object", "properties": one, "required": ["title",
                  "task"]}}}, ("threads",), writes=False)
        )  # fmt: skip
    if slug == ALL:
        from kurooto.crew import view

        out.append(Tool("list_projects", "Their projects with each one's threads.", lambda a: view.everything(app),
                        {}, (), writes=False))  # fmt: skip
    return out


def _slug(app: App, slug: str, name) -> str | None:
    if slug != ALL or not str(name or "").strip():
        return slug
    from kurooto.core import projectspace

    rec = projectspace.find(app, str(name))
    return rec["slug"] if rec and crew.active(app, rec["slug"]) else None


def _files_tool(app: App, slug: str, sid: str, what: str) -> str:
    if len(what.strip()) < 4:
        return "Say what to change."
    no = crew.spend(app, slug, ai=1)
    if no:
        return no
    m = _calls(app).chat.say(f"In the files: {what.strip()}", session=sid, quiet=True)
    jid, no = _in_files(app, slug, sid, what.strip(), _prefix() + m["id"])
    if not jid:
        return no
    _mine(app, slug, sid, jid)
    return "It's being done in a copy; the proposal comes to this chat. Say so in one line."


def last(app: App, sid: str) -> str:
    turns = jload(app.modules["chat"].session_file(sid), []) or []
    return "\n\n".join(f"Asked: {t.get('user', '')[:1500]}\nAnswer: {t.get('assistant', '')}" for t in turns[-2:]) or (
        "Nothing yet."
    )


# ------------------------------------------------------------------------------------------------------- on a schedule
def every(app: App, slug: str, text: str) -> str:
    """ "monday 9:00 read what's new on glaciers": one thread that runs again each time, so it knows the last one."""
    from kurooto.modules.skills import parse_every

    if not crew.opt(app, slug, "scheduled"):
        return "Scheduled threads are off (Settings: threads.scheduled, or this project's own switch)."
    m = WHEN.match(text.strip())  # "weekdays at 9: ..." as /every's "weekdays 9:00 ..."
    if m and int(m["h"]) < 24:
        h = int(m["h"]) % 12 + 12 * (m["half"].lower() == "pm") if m["half"] else int(m["h"])
        text = f"{m['days'].replace(' and ', ',')} {h}:{m['m'] or '00'} {m['what']}"
    try:
        r = parse_every(text)
    except ValueError:
        raise ValueError("When, then what it does: weekdays at 9: look for new papers. (daily, weekdays, weekends, or "
                         "days like mon,thu; then a time.)") from None  # fmt: skip
    if r["what"].startswith("/"):
        return "A scheduled thread is a request in your own words. /every runs a command on a schedule."
    r = {"id": uuid.uuid4().hex[:6], **r, "sid": ""}
    if len(crew.load(app, slug)["every"]) >= 20:
        return "That's 20 scheduled threads already; take one off first."
    crew.change(app, slug, lambda d: d["every"].append(r))
    _schedule(app, slug, r)
    return f"{r['label']}: {clip(r['what'], 120)}. It runs as a thread of {crew.title(app, slug)}; /thread lists it."


def _schedule(app: App, slug: str, r: dict) -> None:
    app.scheduler.every(f"threads:every:{r['id']}", r["spec"], "threads.every", {"slug": slug, "id": r["id"]},
                        module="threads")  # fmt: skip


def unschedule(app: App, slug: str, rid: str) -> str:
    def go(d: dict) -> bool:
        had = len(d["every"])
        d["every"] = [r for r in d["every"] if r["id"] != rid]
        return len(d["every"]) < had

    app.scheduler.cancel(f"threads:every:{rid}")
    return "Off the schedule. Its thread stays." if crew.change(app, slug, go) else "That isn't on the schedule."


def scheduled(app: App, p: dict) -> str:
    from kurooto.core.clock import now

    slug = str(p.get("slug") or "")
    r = next((r for r in crew.load(app, slug)["every"] if r["id"] == p.get("id")), None)
    if r is None:
        app.scheduler.cancel(f"threads:every:{p.get('id')}")
        return "gone"
    if r.get("only") and now().weekday() not in r["only"]:
        return "not today"
    if not crew.active(app, slug) or not crew.opt(app, slug, "scheduled"):
        return "off"
    if r["sid"] in crew.sessions(app, slug):
        if busy(app).get(r["sid"]):
            return "still at work"
        return run(app, slug, r["sid"], r["what"], r["label"]) or "ran"
    sid, note = start(app, slug, r["what"], by="schedule")

    def keep(d: dict) -> None:
        for x in d["every"]:
            if x["id"] == r["id"]:
                x["sid"] = sid

    crew.change(app, slug, keep)
    return "ran" if sid else note


# ----------------------------------------------------------------------------------------------- the buttons
def button(app: App, ref: str, act: str) -> str:
    with crew.LOCK:
        f = app.paths.state / "threads" / "cards" / "open.json"
        cards = jload(f, {}) or {}
        card = cards.pop(ref, None)
        if card is None:
            return "Those were started or put aside already."
        jsave(f, cards)
    if act != "go":
        return "Not started."
    return "Started: " + "; ".join(_start_all(app, card["slug"], card["items"], card["by"])) + "."


def bring_in(app: App, slug: str, sid: str) -> tuple[str, str]:
    """An existing chat as a thread: a copy of it, with its context; the chat itself stays. (the thread, what to say)"""
    calls = _calls(app)
    row = calls.sessions.get(sid)
    if row is None or sid == "main" and not calls.chat.thread(sid):
        return "", "There's no such chat."
    if row.get("fresh"):
        return "", "A fresh chat has no notes or memory, so it can't be a thread."
    if not crew.active(app, slug):
        return "", f"{crew.title(app, slug)} has no threads yet: convert it first."
    msgs = [m for m in calls.chat._load() if (m.get("session") or "main") == sid and not m.get("deleted")]
    if not msgs:
        return "", "That chat has nothing in it yet."
    new = uuid.uuid4().hex[:16]
    code, out = calls.chat.branch(msgs[-1]["id"], new)
    if code != 200:
        return "", str(out.get("note") or "That chat couldn't be copied.")
    calls.sessions.rename(new, str(row.get("title") or "Chat"))
    calls.sessions.set_project(new, slug)
    crew.change(app, slug, lambda d: d["threads"].__setitem__(new, {**blank(), "by": "moved"}))
    return (
        new,
        f"“{row.get('title') or 'That chat'}” is a thread of {crew.title(app, slug)} now; the chat itself stays.",
    )
