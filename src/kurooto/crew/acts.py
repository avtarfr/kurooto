"""What you can do to threads outside a chat (0.13.0): one door for the dashboard (web/projects_api.py) and the phone
app (the sealed op "project.threads", modules/calls/chat.py). Both send {act, project, ...} and get {ok, note, page,
session?}."""

from __future__ import annotations

from typing import TYPE_CHECKING

from kurooto import crew
from kurooto.crew import ALL, convert, threads, view

if TYPE_CHECKING:
    from kurooto.app import App

ON_THREAD = {
    "stop": lambda app, slug, sid, a: threads.stop(app, slug, sid),
    "done": lambda app, slug, sid, a: threads.done(app, slug, sid),
    "open": lambda app, slug, sid, a: threads.done(app, slug, sid, False),
    "tell": lambda app, slug, sid, a: threads.tell(app, slug, sid, str(a.get("text") or ""), "From you"),
}


def act(app: App, a: dict) -> dict:
    """act: page | preview | start | stop | done | open | tell | every | unschedule | set | convert | back |
    convert_all | bring_in | main. project: its slug or name, "" for the Agent chat's; all: answer with the
    Agent chat's overview."""
    from kurooto.core import projectspace

    what, name = str(a.get("act") or "page"), str(a.get("project") or "")
    if not crew.on(app):
        return {"ok": False, "off": True, "note": convert.NEEDS}
    if what == "convert_all":
        return {"ok": True, "note": convert.every(app)}
    rec = projectspace.find(app, name) if name else None
    if name and rec is None:
        return {"ok": False, "note": f"There's no project {name}."}
    slug = rec["slug"] if rec else ALL
    out: dict = {"ok": True, "note": ""}
    if what == "preview":
        return {**out, "preview": convert.preview(app, slug), "note": convert.text(app, slug)}
    if what in ("convert", "back"):
        out["note"] = convert.do(app, slug) if what == "convert" else convert.back(app, slug)
        out["ok"] = crew.active(app, slug) == (what == "convert")
    elif not crew.active(app, slug):
        if what != "page":
            return {"ok": False, "note": f"{crew.title(app, slug)} has no threads yet: convert it first."}
    elif what == "start":
        sid, out["note"] = threads.start(app, slug, str(a.get("text") or ""), str(a.get("title") or ""),
                                         bool(a.get("files")))  # fmt: skip
        out.update(ok=bool(sid), session=sid)
    elif what in ON_THREAD:
        sid = str(a.get("thread") or "")
        if sid not in crew.sessions(app, slug):
            return {"ok": False, "note": "There's no such thread."}
        out["note"] = ON_THREAD[what](app, slug, sid, a)
    elif what == "every":
        try:
            out["note"] = threads.every(app, slug, str(a.get("text") or ""))
        except ValueError as e:
            out.update(ok=False, note=str(e).replace("/every ", ""))
    elif what == "unschedule":
        out["note"] = threads.unschedule(app, slug, str(a.get("id") or ""))
    elif what == "set":
        out["note"] = switch(app, slug, str(a.get("key") or ""), bool(a.get("on")))
    elif what == "bring_in":
        sid, out["note"] = threads.bring_in(app, slug, str(a.get("session") or ""))
        out.update(ok=bool(sid), session=sid)
    elif what == "main":
        out["session"] = threads.main(app, slug)
        out["ok"] = bool(out["session"])
    elif what != "page":
        return {"ok": False, "note": "That isn't something threads do."}
    return {**out, "page": view.page(app, ALL if a.get("all") else slug)}  # all: seen from the Agent chat


def switch(app: App, slug: str, key: str, yes: bool) -> str:
    """One of a project's own switches."""
    if key not in crew.OWN:
        return "There's no such switch: " + ", ".join(crew.OWN) + "."
    crew.change(app, slug, lambda d: d["own"].__setitem__(key, yes))
    word = crew.WORDS[key]
    if yes and not crew.opt(app, slug, key):
        return f"On for {crew.title(app, slug)}, but {word} is off for every project (Settings: threads.{key})."
    return f"{crew.title(app, slug)}: {word} {'on' if yes else 'off'}."


def command(app: App, rec: dict, tail: str) -> str:
    """/project threads <name> [<switch> on|off], /project agent <name> on|off."""
    slug, words = rec["slug"], tail.split()
    if words and words[-1].lower() in ("on", "off"):
        key = "_".join(words[:-1]).lower() or "agent"
        return switch(app, slug, key, words[-1].lower() == "on")
    if not crew.active(app, slug):
        return f"{rec['title']} has no threads yet: /project convert {rec['title']} shows what that does."
    rows = "\n".join(f"- {k}: {'on' if crew.opt(app, slug, k) else 'off'} ({w})" for k, w in crew.WORDS.items())
    return f"{rec['title']}:\n{rows}\n\n/project threads {rec['title']} <switch> on|off changes one."
