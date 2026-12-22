"""The overview of a project's threads (0.13.0): the same for the dashboard, the phone and /thread.

A thread's state: "waiting" (it needs you), "working", "ready" (there's something you haven't read), "idle", "done"."""

from __future__ import annotations

from typing import TYPE_CHECKING

from kurooto import crew
from kurooto.crew import ALL

if TYPE_CHECKING:
    from kurooto.app import App

GROUPS = (
    ("waiting", "Waiting on you"),
    ("working", "Working"),
    ("ready", "Ready to look at"),
    ("idle", "Idle"),
    ("done", "Done"),
)


def rows(app: App, slug: str, busy: dict | None = None, unread: dict | None = None) -> list[dict]:
    """The project's threads, the latest first."""
    from kurooto.core import proposals
    from kurooto.crew import threads

    busy = threads.busy(app) if busy is None else busy
    unread = _unread(app) if unread is None else unread
    chat, recs, out = app.modules.get("chat"), crew.load(app, slug)["threads"], []
    asks = {chat._job_session(str(p.get("job") or "")): p for p in proposals.waiting(app)} if chat is not None else {}
    for sid, r in crew.sessions(app, slug).items():
        t = {**threads.blank(), **recs.get(sid, {})}
        state, line = t["state"], t["line"]
        if sid in busy:
            state = "working"
        elif state == "done":
            pass
        elif sid in asks:
            state, line = "waiting", f"A change to look at: {asks[sid].get('title') or ''}"
        elif state != "waiting":
            state = "ready" if unread.get(sid) else "idle"
        out.append({"id": sid, "title": r.get("title") or "Chat", "state": state, "line": line or r.get("last") or "",
                    "updated": int(r.get("updated") or 0), "by": t["by"], "slug": slug})  # fmt: skip
    return sorted(out, key=lambda x: -x["updated"])


def _unread(app: App) -> dict[str, int]:
    """How many answers of each chat you haven't read (what's said without a notification doesn't count)."""
    calls, out = app.modules["calls"], {}
    reads = {k: str(r.get("read") or "") for k, r in calls.sessions._load()["sessions"].items()}
    for m in calls.chat._load():
        sid = m.get("session") or "main"
        if m.get("id") == reads.get(sid):
            out[sid] = 0
        elif m.get("from") != "you" and not m.get("deleted") and not m.get("quiet"):
            out[sid] = out.get(sid, 0) + 1
    return out


def page(app: App, slug: str) -> dict:
    """The overview beside a project's chats: the groups, files, the schedule, limits and the project's switches."""
    from kurooto.core import projectspace
    from kurooto.crew import threads

    d, th = crew.load(app, slug), rows(app, slug)
    if slug == ALL:  # the Agent chat's covers every project
        busy, unread = threads.busy(app), _unread(app)
        th += [{**r, "project": crew.title(app, s)} for s in crew.spaces(app) for r in rows(app, s, busy, unread)]
        th.sort(key=lambda x: -x["updated"])
    files = [] if slug == ALL else projectspace.read(app, slug)["files"]
    return {
        "slug": slug,
        "title": crew.title(app, slug),
        "on": crew.active(app, slug),
        "main": d["main"],
        "groups": [{"id": k, "title": t, "threads": [r for r in th if r["state"] == k]} for k, t in GROUPS],
        "files": [{"name": f["name"], "at": f.get("added") or ""} for f in files[-5:][::-1]],
        "every": [{"id": r["id"], "label": r["label"], "what": r["what"], "sid": r["sid"]} for r in d["every"]],
        "limits": crew.used(app, slug),
        "settings": [{"key": k, "title": w[0].upper() + w[1:], "on": crew.opt(app, slug, k),
                      "can": k == "ask_first" or app.settings.get(f"threads.{k}") is not False}
                     for k, w in crew.WORDS.items() if slug != ALL or k in ("ask_first", "suggest", "scheduled")],
        "overview": crew.opt(app, slug, "overview"),
    }  # fmt: skip


def lines(app: App, slug: str, most: int = 20) -> str:
    """For the AI in the main chat: one line a thread, with the id it passes to the tools."""
    names = dict(GROUPS)
    out = [f"- {r['id'][:4]} {r['title']}: {names[r['state']].lower()}" + (f"; {r['line'][:160]}" if r["line"] else "")
           for r in rows(app, slug)[:most]]  # fmt: skip
    return "\n".join(out)


def everything(app: App) -> str:
    """Every project and its threads, for the Agent chat and on a call."""
    from kurooto.core import projectspace

    on = crew.spaces(app)
    out = [f"{crew.title(app, slug)}\n{lines(app, slug, 10) or 'no threads'}" for slug in on]
    if own := lines(app, ALL, 10):
        out.append(f"In no project\n{own}")
    if rest := [r["title"] for k, r in projectspace.projects(app).items() if k not in on]:
        out.append("Projects without threads: " + ", ".join(rest[:20]))
    return "\n\n".join(out)[:6000] or "There are no projects yet."


def text(app: App, slug: str) -> tuple[str, list]:
    """/thread: the overview as a message."""
    p, out = page(app, slug), []
    for g in p["groups"]:
        if g["threads"] and g["id"] != "done":
            out.append(f"{g['title']}\n" + "\n".join(
                f"- {t['title']}" + (f": {t['line'][:140]}" if t["line"] else "")
                for t in g["threads"][:8]))  # fmt: skip
    done = len(p["groups"][-1]["threads"])
    if done:
        out.append(f"{done} done")
    if p["every"]:
        out.append("On a schedule\n" + "\n".join(f"- {r['label']}: {r['what'][:100]}" for r in p["every"]))
    lim = p["limits"]
    out.append(
        f"Today: {lim['threads']} of {lim['a_day']} threads started, {lim['ai']} of {lim['ai_a_day']} AI requests."
    )
    head = "Threads" if slug == ALL else f"Threads in {p['title']}"
    buttons = [[(f"Take off: {r['label']}"[:40], f"pte:{r['id']}:x")] for r in p["every"][:6]]
    return head + (":\n" if len(out) > 1 else ": none yet.\n") + "\n\n".join(out), buttons


def roles(app: App) -> dict[str, dict]:
    """What the list of chats says about each: {chat: {role, state}} (calls/sessions.py listing)."""
    from kurooto.crew import threads

    if not crew.on(app):
        return {}
    busy, unread, out = threads.busy(app), _unread(app), {}
    for slug in [*crew.spaces(app), *([ALL] if crew.active(app, ALL) else [])]:
        boss = crew.load(app, slug)["main"]
        if boss:
            out[boss] = {"role": "agent" if slug == ALL else "main", "state": "working" if boss in busy else ""}
        for r in rows(app, slug, busy, unread):
            out[r["id"]] = {"role": "thread", "state": r["state"]}
    return out
